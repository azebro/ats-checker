from __future__ import annotations

import re

from pydantic import Field

from ats_checker.core.models import ModelBase


class RedactionReport(ModelBase):
    """Tracks what was redacted (type counts, not values) for audit logging."""

    total_redactions: int = 0
    redaction_types: dict[str, int] = Field(default_factory=dict)
    redacted_text: str = ""


_PATTERN_REPLACEMENTS: tuple[tuple[re.Pattern[str], str, str], ...] = (
    # Date of birth
    (
        re.compile(
            r"(?im)^.*\b(?:date\s+of\s+birth|dob|born)\s*[:\-]?\s*"
            r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
            r"\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}).*$"
        ),
        "[REDACTED_DOB]",
        "dob",
    ),
    # Nationality / citizenship
    (
        re.compile(
            r"(?im)^.*\b(?:nationality|citizenship|national\s+status)"
            r"\s*[:\-]?\s*[A-Za-z ,/&-]{1,40}(?=\s*$)"
        ),
        "[REDACTED_NATIONALITY]",
        "nationality",
    ),
    # Marital status
    (
        re.compile(
            r"(?im)^(?:marital\s+status\s*[:\-]?\s*.*"
            r"|single|married|divorced|widowed|civil\s+partnership)\s*$"
        ),
        "[REDACTED_MARITAL_STATUS]",
        "marital_status",
    ),
    # Photo references
    (
        re.compile(
            r"(?im)^.*\b(?:photo(?:graph)?|headshot|portrait"
            r"|profile image|image attached)\b.*$"
            r"|\[(?:photo|image|headshot|portrait)[^\]]*\]"
        ),
        "[REDACTED_PHOTO_REFERENCE]",
        "photo_reference",
    ),
    # National Insurance Number (UK format: AA 12 34 56 A)
    (
        re.compile(
            r"(?i)\b[A-CEGHJ-PR-TW-Z][A-CEGHJ-NPR-TW-Z]"
            r"\s?\d{2}\s?\d{2}\s?\d{2}\s?[A-D]\b"
        ),
        "[REDACTED_NI_NUMBER]",
        "ni_number",
    ),
    # Passport number (after label)
    (
        re.compile(
            r"(?im)^.*\b(?:passport\s*(?:no|number)?)\s*[:\-]?\s*[A-Z0-9]{6,12}.*$"
        ),
        "[REDACTED_PASSPORT]",
        "passport",
    ),
    # Driving licence number (after label)
    (
        re.compile(
            r"(?im)^.*\b(?:driving\s+licen[cs]e\s*(?:no|number)?|dvla)"
            r"\s*[:\-]?\s*[A-Z0-9 -]{5,20}.*$"
        ),
        "[REDACTED_DRIVING_LICENCE]",
        "driving_licence",
    ),
    # Age
    (
        re.compile(r"(?im)^.*\bage\s*[:\-]?\s*\d{1,3}\b.*$"),
        "[REDACTED_AGE]",
        "age",
    ),
    # Gender / sex
    (
        re.compile(
            r"(?im)^.*\b(?:gender|sex)\s*[:\-]?\s*"
            r"(?:male|female|non[- ]?binary|prefer\s+not\s+to\s+say|other)"
            r"[A-Za-z ]*$"
        ),
        "[REDACTED_GENDER]",
        "gender",
    ),
    # Religion / faith
    (
        re.compile(r"(?im)^.*\b(?:religion|faith)\s*[:\-]?\s*[A-Za-z ]{1,30}.*$"),
        "[REDACTED_RELIGION]",
        "religion",
    ),
    # Disability
    (
        re.compile(
            r"(?im)^.*\b(?:disabilit(?:y|ies))\s*[:\-]?\s*[A-Za-z ,]{1,60}.*$"
        ),
        "[REDACTED_DISABILITY]",
        "disability",
    ),
    # Sexual orientation
    (
        re.compile(
            r"(?im)^.*\bsexual\s+orientation\s*[:\-]?\s*[A-Za-z ]{1,30}.*$"
        ),
        "[REDACTED_SEXUAL_ORIENTATION]",
        "sexual_orientation",
    ),
    # Generic ID numbers (e.g. "ID:", "ID Number:")
    (
        re.compile(
            r"(?im)^.*\bid\s*(?:number|no)?\s*[:\-]\s*[A-Z0-9 -]{4,20}.*$"
        ),
        "[REDACTED_ID_NUMBER]",
        "id_number",
    ),
)


def redact_for_llm(text: str) -> str:
    """Mask sensitive personal attributes before sending content to a cloud LLM."""
    redacted = text
    for pattern, replacement, _category in _PATTERN_REPLACEMENTS:
        redacted = pattern.sub(replacement, redacted)
    return re.sub(r"\n{3,}", "\n\n", redacted).strip()


def redact_for_llm_with_report(text: str) -> RedactionReport:
    """Redact sensitive data and return a report tracking what was removed."""
    redacted = text
    redaction_types: dict[str, int] = {}
    total = 0

    for pattern, replacement, category in _PATTERN_REPLACEMENTS:
        matches = pattern.findall(redacted)
        count = len(matches)
        if count > 0:
            redacted = pattern.sub(replacement, redacted)
            redaction_types[category] = redaction_types.get(category, 0) + count
            total += count

    redacted = re.sub(r"\n{3,}", "\n\n", redacted).strip()
    return RedactionReport(
        total_redactions=total,
        redaction_types=redaction_types,
        redacted_text=redacted,
    )
