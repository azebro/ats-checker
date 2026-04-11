from __future__ import annotations

import re
from collections import Counter

from ats_checker.core.models import LayoutRisk, SeverityLevel

STOPWORDS = {
    "and",
    "the",
    "for",
    "with",
    "from",
    "that",
    "this",
    "have",
    "will",
    "your",
    "their",
    "into",
    "about",
}


class HiddenTextDetector:
    """Heuristic detector for hidden or keyword-stuffed text in extracted CV content."""

    def detect(self, text: str) -> list[LayoutRisk]:
        if not text.strip():
            return []

        risks: list[LayoutRisk] = []
        if self._has_keyword_stuffing(text):
            risks.append(
                LayoutRisk(
                    risk_type="keyword_stuffing",
                    severity=SeverityLevel.CRITICAL,
                    description=(
                        "Suspicious keyword stuffing detected; dense lists or unnatural "
                        "token strings may indicate hidden ATS-targeted text."
                    ),
                    penalty_points=-15,
                )
            )
        if self._has_excessive_repetition(text):
            risks.append(
                LayoutRisk(
                    risk_type="excessive_repetition",
                    severity=SeverityLevel.WARNING,
                    description="The same terms repeat unusually often in a short span of text.",
                    penalty_points=-4,
                )
            )
        return risks

    def _has_keyword_stuffing(self, text: str) -> bool:
        long_token_pattern = re.compile(r"\b[A-Za-z0-9+#/.\-]{35,}\b")
        if long_token_pattern.search(text):
            return True

        for line in text.splitlines():
            stripped = line.strip()
            if not stripped:
                continue
            items = [item.strip() for item in re.split(r"[,;|]", stripped) if item.strip()]
            if len(items) < 10:
                continue
            avg_words = sum(len(item.split()) for item in items) / len(items)
            has_sentence_cues = any(
                cue in stripped.lower()
                for cue in (" developed ", " delivered ", " managed ", " built ", " improved ")
            )
            if avg_words <= 3 and not has_sentence_cues:
                return True
        return False

    def _has_excessive_repetition(self, text: str) -> bool:
        tokens = [
            token
            for token in re.findall(r"[A-Za-z][A-Za-z0-9+#/.\-]{2,}", text.lower())
            if token not in STOPWORDS
        ]
        if not tokens:
            return False

        window_size = 40
        step = 10
        for start in range(0, len(tokens), step):
            window = tokens[start : start + window_size]
            if not window:
                continue
            counts = Counter(window)
            if any(count >= 6 for term, count in counts.items() if len(term) > 3):
                return True
        return False
