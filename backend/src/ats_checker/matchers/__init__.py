"""Job description matching strategies."""

from __future__ import annotations

from ats_checker.matchers.base import BaseMatcher
from ats_checker.matchers.combined_matcher import CombinedMatcher
from ats_checker.matchers.fuzzy_matcher import FuzzyMatcher
from ats_checker.matchers.jd_parser import BasicJDParser
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.matchers.semantic_matcher import SemanticMatcher

__all__ = [
    "BaseMatcher",
    "BasicJDParser",
    "CombinedMatcher",
    "FuzzyMatcher",
    "KeywordMatcher",
    "SemanticMatcher",
]
