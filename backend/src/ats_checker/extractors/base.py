from __future__ import annotations

from abc import ABC, abstractmethod

from ats_checker.core.models import CandidateRecord, LayoutReport


class BaseExtractor(ABC):
    """Abstract base for candidate extraction implementations."""

    @abstractmethod
    def extract(self, layout_report: LayoutReport) -> CandidateRecord:
        """Extract a `CandidateRecord` from a `LayoutReport`."""
