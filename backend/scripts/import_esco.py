"""Rebuild the bundled English ESCO skills snapshot from the European Commission API."""

from __future__ import annotations

import argparse
import csv
import json
import time
from concurrent.futures import ThreadPoolExecutor
from itertools import chain
from pathlib import Path
from urllib.error import HTTPError
from urllib.parse import urlencode
from urllib.request import urlopen
from uuid import UUID

VERSION = "v1.2.1"
SCHEME = "http://data.europa.eu/esco/concept-scheme/skills"
URI_PREFIX = "http://data.europa.eu/esco/skill/"
ENDPOINT = "https://ec.europa.eu/esco/api/resource/skill"
SEARCH_ENDPOINT = "https://ec.europa.eu/esco/api/search"
PAGE_SIZE = 1000
BACKEND = Path(__file__).resolve().parents[1]
OUTPUTS = [
    BACKEND / "src/ats_checker/taxonomy/esco_skills.csv",
    BACKEND / "data/taxonomy/esco_skills.csv",
]


def fetch_page(offset: int, cache_dir: Path | None = None, page_size: int = PAGE_SIZE) -> dict:
    suffix = f"-{page_size}" if page_size != PAGE_SIZE else ""
    cache_path = cache_dir / f"esco-{VERSION}-{offset}{suffix}.json" if cache_dir else None
    if cache_path is not None and cache_path.exists():
        with cache_path.open(encoding="utf-8") as handle:
            return json.load(handle)
    params = urlencode(
        {
            "isInScheme": SCHEME,
            "language": "en",
            "limit": page_size,
            "offset": offset,
            "selectedVersion": VERSION,
            "viewObsolete": "false",
        }
    )
    for attempt in range(3):
        try:
            with urlopen(f"{ENDPOINT}?{params}", timeout=120) as response:
                page = json.load(response)
            if cache_path is not None:
                cache_path.parent.mkdir(parents=True, exist_ok=True)
                with cache_path.open("w", encoding="utf-8") as handle:
                    json.dump(page, handle, ensure_ascii=False)
            return page
        except HTTPError as exc:
            if exc.code == 500 and page_size > 1 and page_size % 2 == 0:
                smaller_size = page_size // 2
                first = fetch_page(offset * 2, cache_dir, smaller_size)
                second = fetch_page(offset * 2 + 1, cache_dir, smaller_size)
                embedded = first["_embedded"] | second["_embedded"]
                if (
                    first["total"] != second["total"]
                    or len(embedded) != first["count"] + second["count"]
                ):
                    raise ValueError("ESCO API returned inconsistent split pages") from exc
                return {"total": first["total"], "count": len(embedded), "_embedded": embedded}
            if attempt == 2:
                raise
            time.sleep(2**attempt)
        except (OSError, TimeoutError):
            if attempt == 2:
                raise
            time.sleep(2**attempt)
    raise RuntimeError("ESCO request failed")


def convert_record(record: dict) -> dict[str, str]:
    uri = record["uri"]
    if not uri.startswith(URI_PREFIX):
        raise ValueError(f"Unexpected ESCO URI: {uri}")
    UUID(uri.removeprefix(URI_PREFIX))
    label = " ".join(record.get("preferredLabel", {}).get("en", "").split())
    if not label or record.get("status") != "released" or record.get("className") != "Skill":
        raise ValueError(f"Missing English label or unexpected status for {uri}")
    alternatives = record.get("alternativeLabel", {}).get("en", [])
    types = record.get("_links", {}).get("hasSkillType", [])
    return {
        "uri": uri,
        "preferred_label": label,
        "alt_labels": json.dumps(
            [" ".join(label.split()) for label in alternatives if label.strip()], ensure_ascii=False
        ),
        "category": types[0].get("title", "") if types else "",
        "description": " ".join(
            record.get("description", {}).get("en", {}).get("literal", "").split()
        ),
    }


def fetch_search_page(offset: int, cache_dir: Path | None) -> dict:
    cache_path = cache_dir / f"esco-search-{VERSION}-{offset}.json" if cache_dir else None
    if cache_path is not None and cache_path.exists():
        with cache_path.open(encoding="utf-8") as handle:
            return json.load(handle)
    query = urlencode(
        {
            "language": "en",
            "type": "skill",
            "limit": PAGE_SIZE,
            "offset": offset,
            "selectedVersion": VERSION,
            "viewObsolete": "false",
        }
    )
    with urlopen(f"{SEARCH_ENDPOINT}?{query}", timeout=120) as response:
        page = json.load(response)
    if cache_path is not None:
        cache_path.parent.mkdir(parents=True, exist_ok=True)
        with cache_path.open("w", encoding="utf-8") as handle:
            json.dump(page, handle, ensure_ascii=False)
    return page


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--cache-dir", type=Path, help="Reuse previously downloaded API pages")
    cache_dir = parser.parse_args().cache_dir
    first = fetch_page(0, cache_dir)
    total = first["total"]
    first_search = fetch_search_page(0, cache_dir)
    expected_skills = first_search["total"]
    search_offsets = range(1, (expected_skills + PAGE_SIZE - 1) // PAGE_SIZE)
    skill_uris: set[str] = set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        pages = pool.map(lambda offset: fetch_search_page(offset, cache_dir), search_offsets)
        for page in chain([first_search], pages):
            if page["total"] != expected_skills:
                raise ValueError("ESCO search API returned inconsistent totals")
            for record in page["_embedded"]["results"]:
                uri = record["uri"]
                if uri in skill_uris:
                    raise ValueError(f"Duplicate ESCO search result {uri}")
                skill_uris.add(uri)
    if len(skill_uris) != expected_skills:
        raise ValueError(f"Expected {expected_skills} search results, got {len(skill_uris)}")
    offsets = range(1, (total + PAGE_SIZE - 1) // PAGE_SIZE)
    records: dict[str, dict[str, str]] = {}
    seen_concepts: set[str] = set()
    with ThreadPoolExecutor(max_workers=2) as pool:
        for page in chain([first], pool.map(lambda offset: fetch_page(offset, cache_dir), offsets)):
            embedded = page["_embedded"]
            if page["total"] != total or len(embedded) != page["count"]:
                raise ValueError("ESCO API returned an inconsistent page")
            for record in embedded.values():
                uri = record["uri"]
                if uri in seen_concepts:
                    raise ValueError(f"Duplicate ESCO concept URI {uri}")
                seen_concepts.add(uri)
                if uri not in skill_uris:
                    continue
                converted = convert_record(record)
                if converted["uri"] in records:
                    raise ValueError(f"Duplicate ESCO URI {converted['uri']}")
                records[converted["uri"]] = converted
    if len(seen_concepts) != total or set(records) != skill_uris:
        raise ValueError(
            f"Expected {total} concepts including {expected_skills} skills, "
            f"received {len(seen_concepts)} concepts and {len(records)} skills"
        )
    for output in OUTPUTS:
        output.parent.mkdir(parents=True, exist_ok=True)
        with output.open("w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(
                handle,
                fieldnames=["uri", "preferred_label", "alt_labels", "category", "description"],
                lineterminator="\n",
            )
            writer.writeheader()
            writer.writerows(records[uri] for uri in sorted(records))
        print(f"Wrote {len(records)} ESCO {VERSION} skills to {output}")


if __name__ == "__main__":
    main()
