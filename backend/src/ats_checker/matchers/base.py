from __future__ import annotations

from abc import ABC, abstractmethod

from ats_checker.core.models import CandidateRecord, MatchResult, ParsedJD


class BaseMatcher(ABC):
    """Abstract matcher interface for Phase 0 matching stubs."""

    @abstractmethod
    def match(self, candidate: CandidateRecord, parsed_jd: ParsedJD) -> MatchResult:
        """Compare candidate data against a parsed job description."""
