from __future__ import annotations

import re
from typing import Any

_EUROPASS_SECTION_PATTERNS = [
    "PERSONAL INFORMATION",
    "WORK EXPERIENCE",
    "EDUCATION AND TRAINING",
    "PERSONAL SKILLS",
    "MOTHER TONGUE",
    "OTHER LANGUAGE(S)",
    "Communication skills",
    "Organisational / managerial skills",
    "Job-related skills",
    "Digital competence",
]

_LANGUAGE_TABLE_MARKERS = ["Understanding", "Speaking", "Writing"]


class EuropassDetector:
    """Heuristics for identifying Europass CVs from extracted text and metadata."""

    def is_europass(self, text: str, metadata: dict[str, Any]) -> bool:
        normalized_text = text.lower()
        metadata_blob = " ".join(str(value) for value in metadata.values()).lower()

        if "europass" in normalized_text or "europass" in metadata_blob:
            return True

        detected_sections = self.detect_europass_sections(text)
        if len(detected_sections) >= 3:
            return True

        return all(marker.lower() in normalized_text for marker in _LANGUAGE_TABLE_MARKERS)

    def detect_europass_sections(self, text: str) -> list[str]:
        detected: list[str] = []
        for section_name in _EUROPASS_SECTION_PATTERNS:
            pattern = re.compile(rf"(?mi)^\s*{re.escape(section_name)}\s*$")
            if pattern.search(text):
                detected.append(section_name)
        return detected
