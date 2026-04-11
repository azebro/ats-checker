from __future__ import annotations

from abc import ABC, abstractmethod
from typing import Any


class ExplanationGenerator(ABC):
    """Capability interface for human-readable explanation generation."""

    @abstractmethod
    def explain(self, context: dict[str, Any]) -> str:
        """Generate a concise explanation from scored context."""
