from __future__ import annotations

from rapidfuzz import fuzz

from ats_checker.core.models import Skill
from ats_checker.taxonomy.esco_index import ESCOIndex


class SkillNormalizer:
    """Normalize raw skill strings to ESCO-mapped canonical forms.

    Match priority: exact → synonym → fuzzy (scored by rapidfuzz).
    """

    def __init__(self, esco_index: ESCOIndex) -> None:
        self._index = esco_index

    def normalize(self, raw_skill: str) -> Skill:
        cleaned = raw_skill.strip()
        if not cleaned:
            return Skill(name=raw_skill, canonical_name=raw_skill)

        key = cleaned.lower()

        # 1. Exact preferred-label match
        skill = self._index.get_by_label(key)
        if skill is not None:
            return Skill(
                name=cleaned,
                canonical_name=skill.preferred_label,
                esco_uri=skill.uri,
                category=skill.category,
            )

        # 2. Synonym (alt-label) match
        skill = self._index.get_by_alt(key)
        if skill is not None:
            return Skill(
                name=cleaned,
                canonical_name=skill.preferred_label,
                esco_uri=skill.uri,
                category=skill.category,
            )

        # 3. Fuzzy match
        results = self._index.search(cleaned, limit=1)
        if results:
            best = results[0]
            confidence = self.get_match_confidence(cleaned, best.preferred_label)
            # Also check against alt labels for higher potential match
            best_conf = confidence
            for alt in best.alt_labels:
                alt_conf = self.get_match_confidence(cleaned, alt)
                if alt_conf > best_conf:
                    best_conf = alt_conf
            if best_conf >= 0.75:
                return Skill(
                    name=cleaned,
                    canonical_name=best.preferred_label,
                    esco_uri=best.uri,
                    category=best.category,
                )

        # No match — return with lowercased canonical name, no ESCO mapping
        return Skill(name=cleaned, canonical_name=key)

    def normalize_batch(self, skills: list[str]) -> list[Skill]:
        return [self.normalize(s) for s in skills]

    @staticmethod
    def get_match_confidence(raw: str, canonical: str) -> float:
        """Return match confidence between raw input and canonical label.

        Uses rapidfuzz WRatio scaled to 0.0–1.0.
        """
        raw_lower = raw.strip().lower()
        canonical_lower = canonical.strip().lower()
        if raw_lower == canonical_lower:
            return 1.0
        if min(len(raw_lower), len(canonical_lower)) * 2 < max(
            len(raw_lower), len(canonical_lower)
        ):
            return fuzz.ratio(raw_lower, canonical_lower) / 100.0
        return fuzz.WRatio(raw_lower, canonical_lower) / 100.0
