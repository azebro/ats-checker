from __future__ import annotations

from abc import ABC, abstractmethod

from ats_checker.core.models import ParsedJD
from ats_checker.llm.extraction_result import ExtractionResult


class JDParser(ABC):
    """Capability interface for job description parsing."""

    @abstractmethod
    def parse(self, text: str) -> ExtractionResult[ParsedJD]:
        """Parse a job description into the canonical schema."""
