"""Taxonomy lookup, crosswalk, and normalization for ESCO and UK SOC 2020."""

from __future__ import annotations

from ats_checker.taxonomy.crosswalk import CrosswalkMapping
from ats_checker.taxonomy.crosswalk import CrosswalkRepository
from ats_checker.taxonomy.esco_index import ESCOIndex
from ats_checker.taxonomy.esco_index import ESCOSkill
from ats_checker.taxonomy.normalizer import SkillNormalizer
from ats_checker.taxonomy.uk_soc import SOCOccupation
from ats_checker.taxonomy.uk_soc import UKSOCIndex

__all__ = [
    "CrosswalkMapping",
    "CrosswalkRepository",
    "ESCOIndex",
    "ESCOSkill",
    "SOCOccupation",
    "SkillNormalizer",
    "UKSOCIndex",
]
