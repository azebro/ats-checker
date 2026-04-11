from __future__ import annotations

import re

_PATTERN_REPLACEMENTS: tuple[tuple[re.Pattern[str], str], ...] = (
    (
        re.compile(
            r"(?im)^.*\b(?:date\s+of\s+birth|dob|born)\s*[:\-]?\s*"
            r"(?:\d{4}-\d{2}-\d{2}|\d{1,2}[/-]\d{1,2}[/-]\d{2,4}|"
            r"\d{1,2}\s+[A-Za-z]{3,9}\s+\d{4}|[A-Za-z]{3,9}\s+\d{1,2},?\s+\d{4}).*$"
        ),
        "[REDACTED_DOB]",
    ),
    (
        re.compile(
            r"(?im)^.*\b(?:nationality|citizenship|national status)\s*[:\-]?\s*[A-Za-z ,/&-]{1,40}(?=\s*$)"
        ),
        "[REDACTED_NATIONALITY]",
    ),
    (
        re.compile(
            r"(?im)^(?:marital\s+status\s*[:\-]?\s*.*|single|married|divorced|widowed|civil\s+partnership)\s*$"
        ),
        "[REDACTED_MARITAL_STATUS]",
    ),
    (
        re.compile(
            r"(?im)^.*\b(?:photo(?:graph)?|headshot|portrait|profile image|image attached)\b.*$|"
            r"\[(?:photo|image|headshot|portrait)[^\]]*\]"
        ),
        "[REDACTED_PHOTO_REFERENCE]",
    ),
)


def redact_for_llm(text: str) -> str:
    """Mask sensitive personal attributes before sending content to a cloud LLM."""
    redacted = text
    for pattern, replacement in _PATTERN_REPLACEMENTS:
        redacted = pattern.sub(replacement, redacted)
    return re.sub(r"\n{3,}", "\n\n", redacted).strip()
