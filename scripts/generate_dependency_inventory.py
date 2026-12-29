#!/usr/bin/env python3
"""Generate a CycloneDX inventory from repository lockfiles.

The exact-version public-registry metadata snapshot is consumed offline by
default; registry requests require the explicit --refresh-registry-metadata
option. This is not a container/image inventory or a legal assessment.
"""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tomllib
import urllib.error
import urllib.request
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path, PurePosixPath
from typing import Any
from urllib.parse import quote
from uuid import NAMESPACE_URL, uuid5


ROOT = Path(__file__).resolve().parents[1]
ROOT_REF = "ats-checker-source@0.1.0"
REGISTRY_METADATA_PATH = ROOT / "scripts/dependency-license-metadata.json"
PLACEHOLDER_LICENSES = {"", "unknown", "unknown license", "noassertion", "none"}


def prop(name: str, value: str | bool | int) -> dict[str, str]:
    return {
        "name": f"inventory:{name}",
        "value": str(value).lower() if isinstance(value, bool) else str(value),
    }


def license_entry(value: Any) -> tuple[list[dict[str, Any]], str]:
    if value is None:
        return [], "unknown"
    if isinstance(value, str):
        raw = value.strip()
    else:
        raw = json.dumps(
            value, ensure_ascii=False, sort_keys=True, separators=(",", ":")
        )
    if raw.lower() in PLACEHOLDER_LICENSES:
        return [], "unknown"
    return [{"license": {"name": raw}}], "metadata-declared-unverified"


def registry_metadata_url(ecosystem: str, name: str, version: str) -> str:
    if ecosystem == "npm":
        encoded_name = (
            name.replace("/", "%2f")
            if name.startswith("@")
            else quote(name, safe=".-_~")
        )
        return (
            f"https://registry.npmjs.org/{encoded_name}/{quote(version, safe='.-_~+')}"
        )
    if ecosystem == "python":
        return (
            f"https://pypi.org/pypi/{quote(name, safe='-_.')}/"
            f"{quote(version, safe='.-_~+')}/json"
        )
    raise ValueError(f"Unsupported package ecosystem: {ecosystem}")


def load_registry_metadata(path: Path) -> dict[tuple[str, str, str], dict[str, Any]]:
    if not path.is_file():
        return {}
    data = json.loads(path.read_text())
    if data.get("schema_version") != 1 or not isinstance(data.get("records"), list):
        raise ValueError(f"Unsupported registry metadata snapshot: {path}")

    records: dict[tuple[str, str, str], dict[str, Any]] = {}
    for record in data["records"]:
        ecosystem = record["ecosystem"]
        name = record["name"]
        version = str(record["version"])
        expected_url = registry_metadata_url(ecosystem, name, version)
        if record.get("source_url") != expected_url:
            raise ValueError(
                f"Registry URL does not match exact package/version: {name}@{version}"
            )
        if not isinstance(record.get("declarations"), dict):
            raise ValueError(f"Missing original declarations for {name}@{version}")
        key = (ecosystem, name, version)
        if key in records:
            raise ValueError(f"Duplicate registry metadata for {name}@{version}")
        records[key] = record
    return records


def registry_declared_license(
    ecosystem: str, declarations: dict[str, Any]
) -> tuple[Any, str]:
    declared_license = declarations.get("license")
    if declared_license is not None:
        raw_license = (
            declared_license
            if isinstance(declared_license, str)
            else json.dumps(
                declared_license,
                ensure_ascii=False,
                sort_keys=True,
                separators=(",", ":"),
            )
        )
        if raw_license.strip().lower() not in PLACEHOLDER_LICENSES:
            return declared_license, "license"

    if ecosystem == "python":
        classifiers = declarations.get("license_classifiers", [])
        if classifiers:
            return "; ".join(classifiers), "classifiers"
    return None, "not-available"


def fetch_registry_metadata(ecosystem: str, name: str, version: str) -> dict[str, Any]:
    url = registry_metadata_url(ecosystem, name, version)
    request = urllib.request.Request(
        url,
        headers={
            "Accept": "application/json",
            "User-Agent": "ats-checker-dependency-inventory/1.0",
        },
    )
    try:
        with urllib.request.urlopen(request, timeout=30) as response:
            payload = json.load(response)
    except (urllib.error.URLError, TimeoutError, json.JSONDecodeError) as error:
        raise RuntimeError(
            f"Could not read exact-version metadata at {url}: {error}"
        ) from error

    if ecosystem == "npm":
        response_name = payload.get("name")
        response_version = str(payload.get("version", ""))
        declarations = {"license": payload.get("license")}
    elif ecosystem == "python":
        info = payload.get("info", {})
        response_name = info.get("name")
        response_version = str(info.get("version", ""))
        declarations = {
            "license": info.get("license"),
            "license_classifiers": [
                classifier
                for classifier in info.get("classifiers", [])
                if classifier.startswith("License ::")
            ],
        }
    else:
        raise ValueError(f"Unsupported package ecosystem: {ecosystem}")

    matching_name = (
        normalized_python_name(response_name) == normalized_python_name(name)
        if ecosystem == "python" and response_name
        else response_name == name
    )
    if not matching_name or response_version != version:
        raise RuntimeError(
            f"Registry response identity mismatch for {name}@{version}: "
            f"{response_name}@{response_version}"
        )
    return {
        "ecosystem": ecosystem,
        "name": name,
        "version": version,
        "source_url": url,
        "declarations": declarations,
    }


def refresh_registry_metadata(
    components: list[dict[str, Any]],
    existing: dict[tuple[str, str, str], dict[str, Any]],
    output_path: Path,
) -> dict[tuple[str, str, str], dict[str, Any]]:
    refreshed = dict(existing)
    unknown = {
        (
            property_value(component, "ecosystem"),
            component["name"],
            str(component["version"]),
        )
        for component in components
        if property_value(component, "license-assessment") == "unknown"
    }
    for ecosystem, name, version in sorted(unknown):
        refreshed[(ecosystem, name, version)] = fetch_registry_metadata(
            ecosystem, name, version
        )

    snapshot = {
        "schema_version": 1,
        "retrieved_on": datetime.now(UTC).date().isoformat(),
        "records": [refreshed[key] for key in sorted(refreshed)],
    }
    output_path.parent.mkdir(parents=True, exist_ok=True)
    output_path.write_text(json.dumps(snapshot, indent=2, ensure_ascii=False) + "\n")
    return refreshed


def property_value(component: dict[str, Any], name: str) -> str | None:
    return next(
        (
            item["value"]
            for item in component.get("properties", [])
            if item.get("name") == f"inventory:{name}"
        ),
        None,
    )


def apply_registry_metadata(
    components: list[dict[str, Any]],
    records: dict[tuple[str, str, str], dict[str, Any]],
) -> None:
    for component in components:
        ecosystem = property_value(component, "ecosystem")
        key = (ecosystem or "", component["name"], str(component["version"]))
        record = records.get(key)
        if (
            record is None
            or property_value(component, "license-assessment") != "unknown"
        ):
            continue

        declarations = record["declarations"]
        license_value, license_field = registry_declared_license(
            ecosystem or "", declarations
        )
        properties = component.setdefault("properties", [])
        for name, value in (
            ("license-source", "exact-version-public-registry"),
            ("license-registry-url", record["source_url"]),
            (
                "license-original-declaration",
                json.dumps(
                    declarations,
                    ensure_ascii=False,
                    sort_keys=True,
                    separators=(",", ":"),
                ),
            ),
        ):
            properties[:] = [
                item for item in properties if item.get("name") != f"inventory:{name}"
            ]
            properties.append(prop(name, value))
        properties[:] = [
            item
            for item in properties
            if item.get("name")
            not in {
                "inventory:license-assessment",
                "inventory:license-metadata-field",
            }
        ]
        licenses, assessment = license_entry(license_value)
        if licenses:
            component["licenses"] = licenses
            properties.append(prop("license-metadata-field", license_field))
        else:
            component.pop("licenses", None)
        properties.append(prop("license-assessment", assessment))


def normalized_python_name(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def python_license_metadata(metadata: Any) -> tuple[str | None, str]:
    expression = metadata.get("License-Expression")
    if expression:
        return str(expression), "License-Expression"
    license_field = metadata.get("License")
    if license_field and license_field.strip().lower() not in PLACEHOLDER_LICENSES:
        return str(license_field), "License"
    classifiers = [
        value
        for value in metadata.get_all("Classifier", [])
        if value.startswith("License ::")
    ]
    if classifiers:
        return "; ".join(classifiers), "Classifier"
    return None, "not-available"


def read_python_metadata(venv: Path | None) -> dict[tuple[str, str], dict[str, Any]]:
    if venv is None:
        return {}
    site_packages = sorted((venv / "lib").glob("python*/site-packages"))
    if not site_packages:
        raise SystemExit(f"No Python site-packages found in {venv}")

    import importlib.metadata

    found: dict[tuple[str, str], dict[str, Any]] = {}
    for distribution in importlib.metadata.distributions(
        path=[str(p) for p in site_packages]
    ):
        metadata = distribution.metadata
        name = metadata.get("Name")
        version = distribution.version
        if not name or not version:
            continue
        license_value, license_field = python_license_metadata(metadata)
        found[(normalized_python_name(name), version)] = {
            "license": license_value,
            "license_field": license_field,
        }
    return found


def python_inventory(
    uv_bin: str, python_venv: Path | None
) -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]], str]:
    python_executable = None
    if python_venv:
        candidates = [python_venv / "bin/python", python_venv / "Scripts/python.exe"]
        python_executable = next(
            (str(path) for path in candidates if path.is_file()), None
        )
        if not python_executable:
            raise SystemExit(f"No Python interpreter found in {python_venv}")

    command = [
        uv_bin,
        "export",
        "--project",
        str(ROOT / "backend"),
        "--locked",
        "--format",
        "cyclonedx1.5",
        "--all-groups",
        "--all-extras",
    ]
    if python_executable:
        command.extend(["--python", python_executable])
    else:
        command.append("--no-python-downloads")
    result = subprocess.run(command, check=True, capture_output=True, text=True)
    exported = json.loads(result.stdout)
    installed = read_python_metadata(python_venv)

    components: list[dict[str, Any]] = []
    for original in exported.get("components", []):
        component = dict(original)
        name, version = component["name"], component["version"]
        metadata = installed.get((normalized_python_name(name), version))
        properties = list(component.get("properties", []))
        properties.extend(
            [
                prop("ecosystem", "python"),
                prop("lockfile", "backend/uv.lock"),
                prop("locked", True),
                prop("installed-exact-version", metadata is not None),
                prop(
                    "license-source",
                    "installed-core-metadata"
                    if metadata
                    else "not-available-from-lock",
                ),
            ]
        )
        if metadata:
            licenses, status = license_entry(metadata["license"])
            if licenses:
                component["licenses"] = licenses
            properties.append(prop("license-assessment", status))
            properties.append(
                prop(
                    "license-metadata-field",
                    metadata["license_field"],
                )
            )
        else:
            properties.append(prop("license-assessment", "unknown"))
        component["properties"] = properties
        components.append(component)

    dependencies: list[dict[str, Any]] = []
    root_dependencies: set[str] = set()
    for dependency in exported.get("dependencies", []):
        if dependency["ref"] == exported["metadata"]["component"]["bom-ref"]:
            root_dependencies.update(dependency.get("dependsOn", []))
            continue
        dependencies.append(dependency)

    project_metadata = tomllib.loads((ROOT / "backend/pyproject.toml").read_text())
    build_system = project_metadata.get("build-system", {})
    build_req = next(
        (
            req
            for req in build_system.get("requires", [])
            if req.lower().startswith("uv_build")
        ),
        None,
    )
    if build_req:
        installed_build = next(
            ((key, value) for key, value in installed.items() if key[0] == "uv-build"),
            None,
        )
        build_version = installed_build[0][1] if installed_build else None
        build_metadata = installed_build[1] if installed_build else None
        build_ref = (
            f"pkg:pypi/uv-build@{build_version}"
            if build_version
            else "uv-build-unresolved"
        )
        build_component: dict[str, Any] = {
            "type": "library",
            "bom-ref": build_ref,
            "name": "uv-build",
            "version": build_version or "UNRESOLVED",
            "purl": build_ref if build_version else None,
            "properties": [
                prop("ecosystem", "python"),
                prop("lockfile", "not-resolved-in-backend/uv.lock"),
                prop("locked", False),
                prop("dependency-kind", "configured-build-backend"),
                prop("declared-requirement", build_req),
                prop("installed-exact-version", build_version is not None),
                prop(
                    "license-source",
                    "installed-core-metadata" if build_metadata else "not-available",
                ),
            ],
        }
        if build_metadata:
            licenses, status = license_entry(build_metadata["license"])
            if licenses:
                build_component["licenses"] = licenses
            build_component["properties"].append(prop("license-assessment", status))
        else:
            build_component["properties"].append(prop("license-assessment", "unknown"))
        if not build_version:
            build_component.pop("purl")
        components.append(build_component)
        dependencies.append({"ref": build_ref, "dependsOn": []})
        root_dependencies.add(build_ref)

    return (
        components,
        dependencies,
        [{"ref": ROOT_REF, "dependsOn": sorted(root_dependencies)}],
        result.stderr,
    )


def npm_purl(name: str, version: str) -> str:
    if name.startswith("@"):
        namespace, package = name[1:].split("/", 1)
        encoded_name = (
            f"%40{quote(namespace, safe='.-_~')}/{quote(package, safe='.-_~')}"
        )
    else:
        encoded_name = quote(name, safe=".-_~")
    return f"pkg:npm/{encoded_name}@{quote(version, safe='.-_~+')}"


def npm_name_from_path(path: str) -> str:
    parts = PurePosixPath(path).parts
    node_modules_indexes = [
        index for index, part in enumerate(parts) if part == "node_modules"
    ]
    if not node_modules_indexes:
        raise ValueError(f"Not an npm package path: {path}")
    package_parts = parts[node_modules_indexes[-1] + 1 :]
    if not package_parts or (
        package_parts[0].startswith("@") and len(package_parts) < 2
    ):
        raise ValueError(f"Invalid npm package path: {path}")
    return (
        "/".join(package_parts[:2])
        if package_parts[0].startswith("@")
        else package_parts[0]
    )


def resolve_npm_dependency_links(
    parent_path: str,
    parent_name: str,
    parent_version: str,
    package_record: dict[str, Any],
    refs_by_path: dict[str, str],
) -> tuple[set[str], list[dict[str, Any]]]:
    links: set[str] = set()
    unresolved: list[dict[str, Any]] = []
    optional_dependencies = package_record.get("optionalDependencies", {})
    peer_metadata = package_record.get("peerDependenciesMeta", {})

    for field in (
        "dependencies",
        "devDependencies",
        "optionalDependencies",
        "peerDependencies",
    ):
        for dependency_name, requirement in package_record.get(field, {}).items():
            if field == "dependencies" and dependency_name in optional_dependencies:
                continue
            optional_peer = (
                field == "peerDependencies"
                and peer_metadata.get(dependency_name, {}).get("optional") is True
            )
            required = field != "optionalDependencies" and not optional_peer
            target = resolve_npm_dependency(parent_path, dependency_name, refs_by_path)
            if target:
                links.add(target)
                continue
            unresolved.append(
                {
                    "ecosystem": "npm",
                    "parent": f"{parent_name}@{parent_version}",
                    "parent-lock-path": parent_path
                    or "frontend/package-lock.json (root)",
                    "name": dependency_name,
                    "requirement": str(requirement),
                    "kind": field,
                    "required": required,
                }
            )
    return links, unresolved


def npm_inventory(
    node_modules: Path | None,
) -> tuple[list[dict[str, Any]], dict[str, set[str]], list[dict[str, Any]]]:
    lock_path = ROOT / "frontend/package-lock.json"
    lock = json.loads(lock_path.read_text())
    package_records: dict[str, dict[str, Any]] = {}
    for path, record in lock.get("packages", {}).items():
        if (
            not path
            or not path.startswith("node_modules/")
            or not record.get("version")
        ):
            continue
        package_records[path] = {
            **record,
            "name": record.get("name") or npm_name_from_path(path),
        }

    node_data: dict[str, dict[str, Any]] = {}
    if node_modules:
        for path in package_records:
            package_path = (
                node_modules
                / PurePosixPath(path.removeprefix("node_modules/"))
                / "package.json"
            )
            try:
                resolved = package_path.resolve(strict=True)
                resolved.relative_to(node_modules.resolve())
                data = json.loads(resolved.read_text())
            except (OSError, ValueError, json.JSONDecodeError):
                continue
            if isinstance(data, dict):
                node_data[path] = data

    refs_by_path = {
        path: npm_purl(record["name"], record["version"])
        for path, record in package_records.items()
    }
    component_paths: dict[str, list[str]] = defaultdict(list)
    for path, ref in refs_by_path.items():
        component_paths[ref].append(path)

    components: list[dict[str, Any]] = []
    dependencies: dict[str, set[str]] = defaultdict(set)
    unresolved: list[dict[str, Any]] = []
    for ref, paths in sorted(component_paths.items()):
        record = package_records[paths[0]]
        actual_matches = [
            node_data[path]
            for path in paths
            if path in node_data
            and str(node_data[path].get("version", "")) == str(record["version"])
        ]
        installed_data = actual_matches[0] if actual_matches else None
        lock_license = record.get("license")
        installed_license = installed_data.get("license") if installed_data else None
        chosen_license = (
            installed_license if installed_license is not None else lock_license
        )
        licenses, license_status = license_entry(chosen_license)

        properties = [
            prop("ecosystem", "npm"),
            prop("lockfile", "frontend/package-lock.json"),
            prop("locked", True),
            prop("installed-exact-version", bool(actual_matches)),
            prop(
                "license-source",
                "installed-package.json"
                if installed_license is not None
                else (
                    "package-lock.json" if lock_license is not None else "not-available"
                ),
            ),
            prop("license-assessment", license_status),
        ]
        for key in ("dev", "optional", "devOptional", "inBundle", "hasInstallScript"):
            if key in record:
                properties.append(prop(f"npm-{key}", bool(record[key])))
        if (
            installed_license is not None
            and lock_license is not None
            and installed_license != lock_license
        ):
            properties.append(prop("license-metadata-disagreement", True))
        for path in paths:
            properties.append(prop("package-lock-path", path))

        component: dict[str, Any] = {
            "type": "library",
            "bom-ref": ref,
            "name": record["name"],
            "version": record["version"],
            "purl": ref,
            "properties": properties,
        }
        if licenses:
            component["licenses"] = licenses
        components.append(component)

        dependencies.setdefault(ref, set())
        for path in paths:
            record_for_path = package_records[path]
            links, missing = resolve_npm_dependency_links(
                path,
                record_for_path["name"],
                record_for_path["version"],
                record_for_path,
                refs_by_path,
            )
            dependencies[ref].update(links)
            unresolved.extend(missing)

    root_record = lock.get("packages", {}).get("", {})
    root_ref = ROOT_REF
    root_links, root_missing = resolve_npm_dependency_links(
        "",
        lock.get("name", "frontend"),
        lock.get("version", "unknown"),
        root_record,
        refs_by_path,
    )
    dependencies[root_ref].update(root_links)
    unresolved.extend(root_missing)

    unique_unresolved = {
        json.dumps(item, sort_keys=True, separators=(",", ":")): item
        for item in unresolved
    }
    return (
        components,
        dependencies,
        [unique_unresolved[key] for key in sorted(unique_unresolved)],
    )


def resolve_npm_dependency(
    parent_path: str, dependency_name: str, refs_by_path: dict[str, str]
) -> str | None:
    dependency_parts = PurePosixPath(dependency_name).parts
    if (
        not dependency_parts
        or dependency_parts[0].startswith("@")
        and len(dependency_parts) < 2
    ):
        return None
    current_parts = list(PurePosixPath(parent_path).parts) if parent_path else []
    while current_parts:
        base = PurePosixPath(*current_parts)
        candidate = str(base / "node_modules" / PurePosixPath(*dependency_parts))
        if candidate in refs_by_path:
            return refs_by_path[candidate]
        node_modules_indexes = [
            index for index, part in enumerate(current_parts) if part == "node_modules"
        ]
        if not node_modules_indexes:
            break
        current_parts = current_parts[: node_modules_indexes[-1]]
    root_candidate = str(
        PurePosixPath("node_modules") / PurePosixPath(*dependency_parts)
    )
    return refs_by_path.get(root_candidate)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--output", type=Path, default=ROOT / "DEPENDENCY_INVENTORY.cdx.json"
    )
    parser.add_argument(
        "--uv", default=shutil.which("uv"), help="Path to uv (required if not on PATH)"
    )
    parser.add_argument(
        "--python-venv",
        type=Path,
        help="Python environment whose installed metadata to inspect",
    )
    parser.add_argument(
        "--node-modules",
        type=Path,
        default=ROOT / "frontend/node_modules",
        help="node_modules directory to inspect when present",
    )
    parser.add_argument(
        "--license-metadata",
        type=Path,
        default=REGISTRY_METADATA_PATH,
        help="offline exact-version registry metadata snapshot",
    )
    parser.add_argument(
        "--refresh-registry-metadata",
        action="store_true",
        help="explicitly query registries for exact package/version metadata gaps",
    )
    args = parser.parse_args()
    if not args.uv:
        raise SystemExit("uv was not found; pass --uv PATH")
    if args.node_modules and not args.node_modules.is_dir():
        args.node_modules = None

    python_components, python_dependencies, root_dependencies, uv_stderr = (
        python_inventory(args.uv, args.python_venv)
    )
    npm_components, npm_dependencies, unresolved_npm = npm_inventory(args.node_modules)
    registry_records = load_registry_metadata(args.license_metadata)
    if args.refresh_registry_metadata:
        registry_records = refresh_registry_metadata(
            python_components + npm_components,
            registry_records,
            args.license_metadata,
        )
    apply_registry_metadata(python_components + npm_components, registry_records)
    unresolved_required = [item for item in unresolved_npm if item["required"]]
    unresolved_optional = [item for item in unresolved_npm if not item["required"]]
    root_deps = set(root_dependencies[0]["dependsOn"])
    root_deps.update(npm_dependencies.get(ROOT_REF, set()))

    dependencies = python_dependencies + [
        {"ref": ref, "dependsOn": sorted(targets)}
        for ref, targets in sorted(npm_dependencies.items())
        if ref != ROOT_REF
    ]
    dependencies.append({"ref": ROOT_REF, "dependsOn": sorted(root_deps)})
    components = python_components + npm_components

    for item in dependencies:
        item["dependsOn"] = sorted(set(item.get("dependsOn", [])))
    known_refs = {ROOT_REF} | {component["bom-ref"] for component in components}
    unknown_refs = {
        target
        for item in dependencies
        for target in item.get("dependsOn", [])
        if target not in known_refs
    }
    duplicate_refs = len(known_refs) != len(components) + 1
    if unknown_refs or duplicate_refs:
        raise SystemExit(
            f"Invalid generated dependency graph: unknown refs={len(unknown_refs)}, duplicates={duplicate_refs}"
        )

    lock_metadata = json.loads((ROOT / "frontend/package-lock.json").read_text())
    component_properties = [
        prop(
            "scope",
            "Repository source dependency inventory from backend/uv.lock and frontend/package-lock.json. "
            "Python export includes all dependency groups and extras; frontend includes all locked packages.",
        ),
        prop(
            "limitations",
            "Not an image/container SBOM. Excludes operating-system packages, downloaded model assets, "
            "taxonomy data, and runtime-fetched resources. This is not legal clearance.",
        ),
        prop(
            "license-and-notice-caveat",
            "License declarations are copied verbatim from installed metadata, lockfiles, or the exact-version "
            "public-registry snapshot and remain unverified. An absent/placeholder declaration is flagged unknown. "
            "No SPDX identifiers, legal clearance, artifact-level permissions, or completeness are inferred. "
            "Preserve THIRD_PARTY_NOTICES.md and applicable upstream copyright, license, and NOTICE text.",
        ),
        prop(
            "python-source",
            "backend/uv.lock exported by uv with --all-groups --all-extras; installed metadata is reported "
            "only for exact versions found in the supplied environment.",
        ),
        prop(
            "frontend-source",
            f"frontend/package-lock.json lockfileVersion {lock_metadata.get('lockfileVersion')}; "
            "installed metadata is reported only for exact versions found in node_modules.",
        ),
        prop(
            "registry-license-metadata",
            "Offline snapshot at scripts/dependency-license-metadata.json; refresh requests only exact "
            "package/version metadata after explicit --refresh-registry-metadata.",
        ),
        prop(
            "reproducible-generation",
            "Set SOURCE_DATE_EPOCH for a stable timestamp; serialNumber is deterministic from the component "
            "and dependency graph.",
        ),
        prop(
            "build-backend-caveat",
            "uv-build is not resolved in backend/uv.lock; the inspected installed version, if present, is reported separately.",
        ),
        prop("unresolved-required-dependency-count", len(unresolved_required)),
        prop("unresolved-optional-dependency-count", len(unresolved_optional)),
    ]
    component_properties.extend(
        prop("unresolved-required-dependency", json.dumps(item, sort_keys=True))
        for item in unresolved_required
    )
    component_properties.extend(
        prop("unresolved-optional-dependency", json.dumps(item, sort_keys=True))
        for item in unresolved_optional
    )

    bom: dict[str, Any] = {
        "$schema": "http://cyclonedx.org/schema/bom-1.5.schema.json",
        "bomFormat": "CycloneDX",
        "specVersion": "1.5",
        "version": 1,
        "serialNumber": "",
        "metadata": {
            "timestamp": (
                datetime.fromtimestamp(int(os.environ["SOURCE_DATE_EPOCH"]), UTC)
                if "SOURCE_DATE_EPOCH" in os.environ
                else datetime.now(UTC)
            )
            .isoformat(timespec="seconds")
            .replace("+00:00", "Z"),
            "tools": [
                {
                    "vendor": "Astral Software Inc.",
                    "name": "uv",
                    "version": subprocess.run(
                        [args.uv, "--version"],
                        check=True,
                        capture_output=True,
                        text=True,
                    )
                    .stdout.strip()
                    .removeprefix("uv "),
                },
                {"name": "generate_dependency_inventory.py", "version": "1"},
            ],
            "component": {
                "type": "application",
                "bom-ref": ROOT_REF,
                "name": "ats-checker",
                "version": "0.1.0",
                "licenses": [{"license": {"id": "AGPL-3.0-only"}}],
                "properties": component_properties,
            },
        },
        "components": components,
        "dependencies": dependencies,
    }
    serial_input = json.dumps(
        {"components": components, "dependencies": dependencies},
        sort_keys=True,
        ensure_ascii=False,
        separators=(",", ":"),
    )
    bom["serialNumber"] = f"urn:uuid:{uuid5(NAMESPACE_URL, serial_input)}"

    output = args.output if args.output.is_absolute() else ROOT / args.output
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(bom, indent=2, ensure_ascii=False) + "\n")
    python_locked = sum(
        1
        for component in python_components
        if any(
            item["name"] == "inventory:locked" and item["value"] == "true"
            for item in component.get("properties", [])
        )
    )
    python_unlocked = len(python_components) - python_locked
    print(
        f"Wrote {output.relative_to(ROOT) if output.is_relative_to(ROOT) else output}: "
        f"{python_locked} Python lock components, {python_unlocked} unpinned build components, "
        f"{len(npm_components)} npm components, "
        f"{sum(1 for c in components if any(p['name'] == 'inventory:license-assessment' and p['value'] == 'unknown' for p in c.get('properties', [])))} unknown licenses, "
        f"{len(unresolved_required)} unresolved required npm dependencies."
    )
    for item in unresolved_required:
        print(
            f"UNRESOLVED REQUIRED: {item['parent']} requires {item['name']} {item['requirement']}",
            file=sys.stderr,
        )
    if uv_stderr.strip():
        print(uv_stderr.strip(), file=sys.stderr)
    if unresolved_required:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
