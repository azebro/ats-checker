from __future__ import annotations

from ats_checker.core.models import Skill
from ats_checker.taxonomy.esco_index import ESCOIndex


class SkillNormalizer:
    """Normalize raw skill strings to simple canonical forms."""

    def __init__(self, esco_index: ESCOIndex | None = None) -> None:
        self.esco_index = esco_index or ESCOIndex()

    def normalize(self, skill_name: str) -> Skill:
        matches = self.esco_index.search(skill_name)
        canonical = matches[0] if matches else skill_name.strip().lower()
        return Skill(name=skill_name.strip(), canonical_name=canonical)
