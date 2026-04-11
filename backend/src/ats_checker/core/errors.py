from __future__ import annotations

from typing import Any


class ATSCheckerError(Exception):
    """Base application error for ATS Checker."""

    def __init__(self, message: str, *, details: dict[str, Any] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details or {}


class FileValidationError(ATSCheckerError):
    """Raised when an uploaded file fails validation."""


class ParsingError(ATSCheckerError):
    """Raised when document parsing fails."""


class ExtractionError(ATSCheckerError):
    """Raised when structured extraction fails."""


class ScoringError(ATSCheckerError):
    """Raised when scoring cannot be completed."""


class ProviderError(ATSCheckerError):
    """Raised when an upstream provider fails."""


class FallbackExhaustedError(ATSCheckerError):
    """Raised when all fallback providers have been exhausted."""


class JobNotFoundError(ATSCheckerError):
    """Raised when a requested job is missing."""


class JobExpiredError(ATSCheckerError):
    """Raised when a job has exceeded its retention period."""
