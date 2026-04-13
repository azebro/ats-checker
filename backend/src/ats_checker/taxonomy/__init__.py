"""Taxonomy lookup, crosswalk, and normalization for ESCO and UK SOC 2020."""

from __future__ import annotations

from ats_checker.taxonomy.crosswalk import CrosswalkMapping, CrosswalkRepository
from ats_checker.taxonomy.esco_index import ESCOIndex, ESCOSkill
from ats_checker.taxonomy.loader import TaxonomyLoader
from ats_checker.taxonomy.normalizer import SkillNormalizer
from ats_checker.taxonomy.uk_soc import SOCOccupation, UKSOCIndex

__all__ = [
    "CrosswalkMapping",
    "CrosswalkRepository",
    "ESCOIndex",
    "ESCOSkill",
    "SOCOccupation",
    "SkillNormalizer",
    "TaxonomyLoader",
    "UKSOCIndex",
]
