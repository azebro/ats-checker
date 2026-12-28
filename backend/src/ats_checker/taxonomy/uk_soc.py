from __future__ import annotations

import csv
from dataclasses import dataclass
from pathlib import Path

from rapidfuzz import fuzz
from rapidfuzz import process as rfprocess


@dataclass(frozen=True, slots=True)
class SOCOccupation:
    code: str
    title: str
    group: str
    description: str = ""


def _load_bundled_soc_occupations() -> list[SOCOccupation]:
    path = Path(__file__).with_name("uk_soc_2020.csv")
    required = {"code", "title", "group", "description"}
    occupations: list[SOCOccupation] = []
    seen_codes: set[str] = set()

    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns in bundled UK SOC data {path}: {sorted(missing)}")
        for row_num, row in enumerate(reader, start=2):
            values = {key: (row.get(key) or "").strip() for key in required}
            code = values["code"]
            if len(code) != 4 or not code.isdigit() or values["group"] != code[0]:
                raise ValueError(f"Invalid SOC code or group in bundled data {path}:{row_num}")
            if code in seen_codes:
                raise ValueError(f"Duplicate SOC code '{code}' in bundled data {path}:{row_num}")
            if not values["title"] or not values["description"]:
                raise ValueError(
                    f"Missing SOC title or description in bundled data {path}:{row_num}"
                )
            seen_codes.add(code)
            occupations.append(
                SOCOccupation(
                    code=code,
                    title=values["title"],
                    group=values["group"],
                    description=values["description"],
                )
            )
    return occupations


_SOC_MAJOR_GROUPS: dict[str, str] = {
    "1": "Managers, directors and senior officials",
    "2": "Professional occupations",
    "3": "Associate professional occupations",
    "4": "Administrative and secretarial occupations",
    "5": "Skilled trades occupations",
    "6": "Caring, leisure and other service occupations",
    "7": "Sales and customer service occupations",
    "8": "Process, plant and machine operatives",
    "9": "Elementary occupations",
}


class UKSOCIndex:
    """In-memory UK SOC 2020 occupation index with fuzzy search."""

    def __init__(self, occupations: list[SOCOccupation] | None = None) -> None:
        self._occupations: list[SOCOccupation] = []
        self._by_code: dict[str, SOCOccupation] = {}
        self._by_group: dict[str, list[SOCOccupation]] = {}
        self._titles: list[str] = []
        self._title_to_occ: dict[str, SOCOccupation] = {}
        self._load(occupations)

    def _load(self, occupations: list[SOCOccupation] | None) -> None:
        source = _load_bundled_soc_occupations() if occupations is None else occupations
        for occ in source:
            self._occupations.append(occ)
            self._by_code[occ.code] = occ
            grp = occ.group
            if grp not in self._by_group:
                self._by_group[grp] = []
            self._by_group[grp].append(occ)
            key = occ.title.lower()
            self._titles.append(key)
            self._title_to_occ[key] = occ

    def lookup(self, code: str) -> SOCOccupation | None:
        return self._by_code.get(code.strip())

    def search(self, query: str, limit: int = 5) -> list[SOCOccupation]:
        """Fuzzy search occupations by title."""
        cleaned = query.strip().lower()
        if not cleaned:
            return []

        matches = rfprocess.extract(
            cleaned,
            self._titles,
            scorer=fuzz.WRatio,
            limit=limit,
        )
        results: list[SOCOccupation] = []
        for title, score, _ in matches:
            if score < 50:
                continue
            results.append(self._title_to_occ[title])
        return results[:limit]

    def get_group(self, group_code: str) -> list[SOCOccupation]:
        """Return all occupations in a major/sub-major group."""
        return list(self._by_group.get(group_code.strip(), []))

    @staticmethod
    def major_group_name(group_code: str) -> str | None:
        return _SOC_MAJOR_GROUPS.get(group_code.strip())

    @property
    def occupations(self) -> list[SOCOccupation]:
        return list(self._occupations)
