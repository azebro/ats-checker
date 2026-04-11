from __future__ import annotations

from abc import ABC, abstractmethod
from typing import TypeVar

from pydantic import BaseModel

from ats_checker.llm.extraction_result import ExtractionResult

T = TypeVar("T", bound=BaseModel)


class StructuredExtractor(ABC):
    """Capability interface for providers that can return structured Pydantic objects."""

    @abstractmethod
    def extract(self, text: str, schema: type[T]) -> ExtractionResult[T]:
        """Extract typed data from free text."""
