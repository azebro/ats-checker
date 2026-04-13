from __future__ import annotations

import re

from langdetect import (  # type: ignore[import-untyped]
    DetectorFactory,
    LangDetectException,
    detect_langs,
)

DetectorFactory.seed = 0

_CEFR_PATTERN = re.compile(r"\b([ABC][12])\b", re.IGNORECASE)


class LanguageDetector:
    """Wrapper around langdetect with ATS-specific normalization helpers."""

    def detect(self, text: str) -> str | None:
        language_code, _ = self.detect_with_confidence(text)
        return language_code

    def detect_with_confidence(self, text: str) -> tuple[str | None, float]:
        normalized = self._normalize_text(text)
        if len(normalized) < 20:
            return None, 0.0

        try:
            candidates = detect_langs(normalized)
        except LangDetectException:
            return None, 0.0

        if not candidates:
            return None, 0.0

        top_candidate = candidates[0]
        return top_candidate.lang, float(top_candidate.prob)

    @staticmethod
    def parse_cefr_level(text: str) -> str | None:
        match = _CEFR_PATTERN.search(text.upper())
        if match is None:
            return None
        return match.group(1).upper()

    @staticmethod
    def _normalize_text(text: str) -> str:
        collapsed = re.sub(r"\s+", " ", text).strip()
        return collapsed[:5000]
