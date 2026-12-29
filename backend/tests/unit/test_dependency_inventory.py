from __future__ import annotations

import importlib.util
import json
from email.message import Message
from pathlib import Path

import pytest

pytestmark = pytest.mark.unit

ROOT = Path(__file__).resolve().parents[3]
INVENTORY_SCRIPT = ROOT / "scripts/generate_dependency_inventory.py"
SPEC = importlib.util.spec_from_file_location("dependency_inventory", INVENTORY_SCRIPT)
assert SPEC is not None and SPEC.loader is not None
inventory = importlib.util.module_from_spec(SPEC)
SPEC.loader.exec_module(inventory)


def test_python_license_metadata_uses_classifiers_when_license_is_missing() -> None:
    metadata = Message()
    metadata["Classifier"] = "License :: OSI Approved :: MIT License"
    assert inventory.python_license_metadata(metadata) == (
        "License :: OSI Approved :: MIT License",
        "Classifier",
    )
    metadata["License-Expression"] = "MIT"
    assert inventory.python_license_metadata(metadata) == ("MIT", "License-Expression")


def test_registry_snapshot_applies_original_exact_version_declaration() -> None:
    component = {
        "name": "@img/sharp-wasm32",
        "version": "0.35.6",
        "licenses": [],
        "properties": [
            inventory.prop("ecosystem", "npm"),
            inventory.prop("license-assessment", "unknown"),
        ],
    }
    declarations = {"license": "Apache-2.0 AND LGPL-3.0-or-later AND MIT"}
    record = {
        "ecosystem": "npm",
        "name": component["name"],
        "version": component["version"],
        "source_url": inventory.registry_metadata_url(
            "npm", component["name"], component["version"]
        ),
        "declarations": declarations,
    }

    inventory.apply_registry_metadata(
        [component], {("npm", component["name"], component["version"]): record}
    )

    assert component["licenses"] == [{"license": {"name": declarations["license"]}}]
    assert "id" not in component["licenses"][0]["license"]
    assert inventory.property_value(component, "license-assessment") == (
        "metadata-declared-unverified"
    )
    assert inventory.property_value(component, "license-registry-url") == record["source_url"]
    assert (
        json.loads(inventory.property_value(component, "license-original-declaration"))
        == declarations
    )


def test_registry_python_classifier_is_kept_as_original_text() -> None:
    original = "License :: OSI Approved :: BSD License"

    assert inventory.registry_declared_license(
        "python",
        {"license": "", "license_classifiers": [original]},
    ) == (original, "classifiers")
    assert inventory.license_entry(original)[0] == [{"license": {"name": original}}]


def test_registry_snapshot_keeps_missing_declaration_explicit() -> None:
    component = {
        "name": "unlicensed-example",
        "version": "1.2.3",
        "properties": [
            inventory.prop("ecosystem", "npm"),
            inventory.prop("license-assessment", "unknown"),
        ],
    }
    record = {
        "ecosystem": "npm",
        "name": component["name"],
        "version": component["version"],
        "source_url": inventory.registry_metadata_url(
            "npm", component["name"], component["version"]
        ),
        "declarations": {"license": None},
    }

    inventory.apply_registry_metadata(
        [component], {("npm", component["name"], component["version"]): record}
    )

    assert "licenses" not in component
    assert inventory.property_value(component, "license-assessment") == "unknown"
    assert inventory.property_value(component, "license-registry-url") == record["source_url"]
    assert json.loads(inventory.property_value(component, "license-original-declaration")) == {
        "license": None
    }


def test_registry_snapshot_does_not_match_another_locked_version() -> None:
    component = {
        "name": "sample",
        "version": "2.0.0",
        "properties": [
            inventory.prop("ecosystem", "npm"),
            inventory.prop("license-assessment", "unknown"),
        ],
    }
    record = {
        "ecosystem": "npm",
        "name": "sample",
        "version": "1.0.0",
        "source_url": inventory.registry_metadata_url("npm", "sample", "1.0.0"),
        "declarations": {"license": "MIT"},
    }

    inventory.apply_registry_metadata([component], {("npm", "sample", "1.0.0"): record})

    assert "licenses" not in component
    assert inventory.property_value(component, "license-assessment") == "unknown"


def test_checked_in_registry_snapshot_is_offline_and_auditable(monkeypatch) -> None:
    monkeypatch.setattr(
        inventory,
        "fetch_registry_metadata",
        lambda *_args: pytest.fail("loading the snapshot must not access the network"),
    )

    records = inventory.load_registry_metadata(inventory.REGISTRY_METADATA_PATH)

    assert records
    for (ecosystem, name, version), record in records.items():
        assert record["source_url"] == inventory.registry_metadata_url(ecosystem, name, version)
        assert isinstance(record["declarations"], dict)
    classifier_only = records[("python", "colorama", "0.4.6")]
    assert classifier_only["declarations"]["license_classifiers"] == [
        "License :: OSI Approved :: BSD License"
    ]


def test_registry_refresh_fetches_only_unknown_exact_component_versions(
    monkeypatch,
) -> None:
    component = {
        "name": "@scope/example",
        "version": "1.2.3",
        "properties": [
            inventory.prop("ecosystem", "npm"),
            inventory.prop("license-assessment", "unknown"),
        ],
    }
    calls = []

    def fetch(ecosystem: str, name: str, version: str) -> dict[str, object]:
        calls.append((ecosystem, name, version))
        return {
            "ecosystem": ecosystem,
            "name": name,
            "version": version,
            "source_url": inventory.registry_metadata_url(ecosystem, name, version),
            "declarations": {"license": "MIT"},
        }

    monkeypatch.setattr(inventory, "fetch_registry_metadata", fetch)
    written: dict[Path, str] = {}
    monkeypatch.setattr(Path, "write_text", lambda self, text: written.update({self: text}))
    snapshot_path = ROOT / "scripts/dependency-license-metadata-test.json"

    records = inventory.refresh_registry_metadata([component], {}, snapshot_path)

    assert calls == [("npm", "@scope/example", "1.2.3")]
    assert list(records) == [("npm", "@scope/example", "1.2.3")]
    assert json.loads(written[snapshot_path])["records"] == list(records.values())


@pytest.mark.parametrize(
    ("path", "expected"),
    [
        ("node_modules/react", "react"),
        ("node_modules/@scope/library", "@scope/library"),
        ("node_modules/parent/node_modules/left-pad", "left-pad"),
        ("node_modules/parent/node_modules/@scope/library", "@scope/library"),
    ],
)
def test_npm_name_from_root_and_nested_lock_paths(path: str, expected: str) -> None:
    assert inventory.npm_name_from_path(path) == expected


def test_same_version_packages_keep_distinct_component_refs() -> None:
    first = inventory.npm_purl(inventory.npm_name_from_path("node_modules/first"), "1.2.3")
    second = inventory.npm_purl(inventory.npm_name_from_path("node_modules/second"), "1.2.3")

    assert first != second


def test_npm_dependency_resolution_prefers_package_nested_node_modules() -> None:
    refs = {
        "node_modules/react": "root-react",
        "node_modules/parent/node_modules/react": "parent-react",
        "node_modules/parent/node_modules/@scope/peer": "parent-peer",
        "node_modules/@scope/root-peer": "root-peer",
        "node_modules/parent/node_modules/child/node_modules/react": "child-react",
    }

    assert inventory.resolve_npm_dependency("node_modules/parent", "react", refs) == "parent-react"
    assert (
        inventory.resolve_npm_dependency("node_modules/parent", "@scope/peer", refs)
        == "parent-peer"
    )
    assert (
        inventory.resolve_npm_dependency("node_modules/parent", "@scope/root-peer", refs)
        == "root-peer"
    )
    assert (
        inventory.resolve_npm_dependency("node_modules/parent/node_modules/child", "react", refs)
        == "child-react"
    )


def test_missing_required_npm_dependencies_are_reported() -> None:
    links, unresolved = inventory.resolve_npm_dependency_links(
        "node_modules/parent",
        "parent",
        "1.0.0",
        {
            "dependencies": {"missing-required": "^2.0.0"},
            "optionalDependencies": {"missing-optional": "^3.0.0"},
            "peerDependencies": {"missing-peer": "^4.0.0", "optional-peer": "^5.0.0"},
            "peerDependenciesMeta": {"optional-peer": {"optional": True}},
        },
        {},
    )

    assert links == set()
    assert {(item["name"], item["required"]) for item in unresolved} == {
        ("missing-required", True),
        ("missing-optional", False),
        ("missing-peer", True),
        ("optional-peer", False),
    }


def test_npm_lock_inventory_keeps_representative_packages() -> None:
    components, _, unresolved = inventory.npm_inventory(None)
    identities = {(component["name"], component["version"]) for component in components}
    lock = json.loads((ROOT / "frontend/package-lock.json").read_text())
    paths = [
        path
        for path, record in lock["packages"].items()
        if path.startswith("node_modules/") and record.get("version")
    ]
    represented_paths = [
        prop["value"]
        for component in components
        for prop in component["properties"]
        if prop["name"] == "inventory:package-lock-path"
    ]

    assert ("react", "19.3.1") in identities
    assert ("next", "16.5.3") in identities
    assert len(identities) == len(components)
    assert len(represented_paths) == len(paths)
    assert set(represented_paths) == set(paths)
    assert not [item for item in unresolved if item["required"]]


def test_npm_dependency_links_do_not_drop_unresolved_requirements() -> None:
    links, unresolved = inventory.resolve_npm_dependency_links(
        "",
        "frontend",
        "0.1.0",
        {"dependencies": {"not-in-lock": "1.0.0"}},
        {},
    )

    assert links == set()
    assert unresolved == [
        {
            "ecosystem": "npm",
            "parent": "frontend@0.1.0",
            "parent-lock-path": "frontend/package-lock.json (root)",
            "name": "not-in-lock",
            "requirement": "1.0.0",
            "kind": "dependencies",
            "required": True,
        }
    ]
