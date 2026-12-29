from __future__ import annotations

import csv
import json
from dataclasses import dataclass
from dataclasses import field as dc_field
from pathlib import Path

from rapidfuzz import fuzz
from rapidfuzz import process as rfprocess


@dataclass(frozen=True, slots=True)
class ESCOSkill:
    uri: str
    preferred_label: str
    alt_labels: list[str] = dc_field(default_factory=list)
    category: str = ""
    description: str = ""


def load_esco_skills(path: Path) -> list[ESCOSkill]:
    required = {"uri", "preferred_label", "alt_labels", "category", "description"}
    skills: list[ESCOSkill] = []
    seen_uris: set[str] = set()
    with path.open(encoding="utf-8", newline="") as handle:
        reader = csv.DictReader(handle)
        missing = required - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"Missing columns in {path}: {', '.join(sorted(missing))}")
        for row_num, row in enumerate(reader, start=2):
            uri = (row.get("uri") or "").strip()
            label = (row.get("preferred_label") or "").strip()
            if not uri or not label:
                raise ValueError(f"Missing ESCO URI or preferred label in {path}:{row_num}")
            if uri in seen_uris:
                raise ValueError(f"Duplicate ESCO URI '{uri}' in {path}:{row_num}")
            seen_uris.add(uri)
            raw_alternatives = (row.get("alt_labels") or "").strip()
            if raw_alternatives.startswith("["):
                alternatives = json.loads(raw_alternatives)
                if not isinstance(alternatives, list) or not all(
                    isinstance(item, str) for item in alternatives
                ):
                    raise ValueError(f"Invalid ESCO alternative labels in {path}:{row_num}")
            else:
                alternatives = raw_alternatives.split("|")
            skills.append(
                ESCOSkill(
                    uri=uri,
                    preferred_label=label,
                    alt_labels=[alt.strip() for alt in alternatives if alt.strip()],
                    category=(row.get("category") or "").strip(),
                    description=(row.get("description") or "").strip(),
                )
            )
    return skills


class ESCOIndex:
    """In-memory ESCO skills index with exact, synonym, and fuzzy search."""

    def __init__(self, skills: list[ESCOSkill] | None = None) -> None:
        self._skills: list[ESCOSkill] = []
        self._by_uri: dict[str, ESCOSkill] = {}
        self._by_label: dict[str, ESCOSkill] = {}
        self._by_alt: dict[str, ESCOSkill] = {}
        self._by_category: dict[str, list[ESCOSkill]] = {}
        self._all_labels: list[str] = []
        self._label_skills: list[ESCOSkill] = []
        self._load(skills)

    def _load(self, skills: list[ESCOSkill] | None) -> None:
        source = (
            skills
            if skills is not None
            else load_esco_skills(Path(__file__).with_name("esco_skills.csv"))
        )
        for skill in source:
            self._skills.append(skill)
            self._by_uri[skill.uri] = skill
            key = skill.preferred_label.lower()
            self._by_label[key] = skill
            self._all_labels.append(key)
            self._label_skills.append(skill)
            for alt in skill.alt_labels:
                alt_key = alt.lower()
                self._by_alt[alt_key] = skill
                self._all_labels.append(alt_key)
                self._label_skills.append(skill)
            cat = skill.category.lower()
            if cat:
                self._by_category.setdefault(cat, []).append(skill)

    def search(self, query: str, limit: int = 5) -> list[ESCOSkill]:
        """Search skills by exact match, synonym match, then fuzzy match."""
        cleaned = query.strip().lower()
        if not cleaned:
            return []

        # Exact preferred-label match
        if cleaned in self._by_label:
            return [self._by_label[cleaned]]

        # Exact alt-label match
        if cleaned in self._by_alt:
            return [self._by_alt[cleaned]]

        # Fuzzy search across all labels
        matches = rfprocess.extract(
            cleaned,
            self._all_labels,
            scorer=fuzz.WRatio,
            limit=limit,
        )
        seen: set[str] = set()
        results: list[ESCOSkill] = []
        for _, score, index in matches:
            if score < 50:
                continue
            skill = self._label_skills[index]
            if skill.uri not in seen:
                seen.add(skill.uri)
                results.append(skill)
        return results[:limit]

    def lookup_uri(self, uri: str) -> ESCOSkill | None:
        return self._by_uri.get(uri)

    def get_synonyms(self, skill_name: str) -> list[str]:
        """Return known alt labels for a skill."""
        key = skill_name.strip().lower()
        skill = self._by_label.get(key) or self._by_alt.get(key)
        if not skill:
            return []
        return list(skill.alt_labels)

    def get_related(self, uri: str) -> list[ESCOSkill]:
        """Return skills in the same category as the given URI."""
        skill = self._by_uri.get(uri)
        if not skill:
            return []
        cat = skill.category.lower()
        return [s for s in self._by_category.get(cat, []) if s.uri != uri]

    def get_by_label(self, key: str) -> ESCOSkill | None:
        """Public lookup by preferred label (case-insensitive)."""
        return self._by_label.get(key.lower())

    def get_by_alt(self, key: str) -> ESCOSkill | None:
        """Public lookup by alternative label (case-insensitive)."""
        return self._by_alt.get(key.lower())

    @property
    def skills(self) -> list[ESCOSkill]:
        return list(self._skills)
