from __future__ import annotations

import re

from ats_checker.core.models import DEFAULT_UK_HEADING_SYNONYMS, LayoutRisk, Section, SeverityLevel

SECTION_HEADERS: dict[str, list[str]] = {
    "experience": [
        "experience",
        "work experience",
        "employment history",
        "professional experience",
        "work history",
        "career history",
    ],
    "education": [
        "education",
        "academic background",
        "qualifications",
        "academic qualifications",
        "educational background",
    ],
    "skills": [
        "skills",
        "technical skills",
        "core competencies",
        "competencies",
        "areas of expertise",
        "proficiencies",
        "key skills",
        "core skills",
    ],
    "summary": [
        "summary",
        "professional summary",
        "objective",
        "career objective",
        "profile",
        "about me",
        "about",
        "personal statement",
        "personal profile",
    ],
    "certifications": [
        "certifications",
        "certificates",
        "licenses",
        "professional certifications",
        "credentials",
        "professional qualifications",
    ],
    "projects": ["projects", "personal projects", "key projects", "notable projects"],
    "languages": ["languages", "language skills"],
    "publications": ["publications", "papers", "research"],
    "references": ["references"],
    "contact": ["contact", "contact information", "personal information"],
}


class SectionDetector:
    """Rule-based UK/EU section detector for common ATS-friendly CV headings."""

    separator_pattern = re.compile(r"^\s*[=\-_]{3,}\s*$")

    def __init__(self, heading_map: dict[str, list[str]] | None = None) -> None:
        self.heading_map = self._merge_heading_maps(heading_map)
        self.normalized_map = {
            self._normalize_heading(synonym): canonical
            for canonical, synonyms in self.heading_map.items()
            for synonym in [canonical, *synonyms]
        }
        self.last_risks: list[LayoutRisk] = []

    def detect(self, text: str) -> list[Section]:
        return self.detect_sections(text)

    def detect_sections(self, text: str) -> list[Section]:
        self.last_risks = []
        if not text.strip():
            return []

        lines = text.splitlines(keepends=True)
        line_starts = self._line_starts(lines)
        boundaries: list[tuple[str, str, int, int]] = []
        creative_seen: set[tuple[int, str]] = set()

        for index, raw_line in enumerate(lines):
            stripped = raw_line.strip()
            if not stripped or self.separator_pattern.fullmatch(stripped):
                continue

            header = stripped.rstrip(":").strip()
            normalized = self._normalize_heading(header)
            has_adjacent_separator = self._has_adjacent_separator(lines, index)

            if normalized in self.normalized_map and self._looks_like_heading(
                header,
                has_adjacent_separator,
                known_header=True,
            ):
                content_start = line_starts[index] + len(raw_line)
                if index + 1 < len(lines) and self.separator_pattern.fullmatch(
                    lines[index + 1].strip()
                ):
                    content_start = line_starts[index + 1] + len(lines[index + 1])
                boundaries.append(
                    (header, self.normalized_map[normalized], line_starts[index], content_start)
                )
                continue

            if self._should_flag_creative_heading(header, has_adjacent_separator, index):
                key = (index, normalized)
                if key not in creative_seen:
                    creative_seen.add(key)
                    self.last_risks.append(
                        LayoutRisk(
                            risk_type="creative_heading",
                            severity=SeverityLevel.WARNING,
                            description=(
                                f"Unrecognised section heading '{header}' may confuse ATS parsers."
                            ),
                            penalty_points=-4,
                        )
                    )

        sections: list[Section] = []
        for boundary_index, (
            heading,
            canonical_name,
            start_pos,
            content_start,
        ) in enumerate(boundaries):
            end_pos = (
                boundaries[boundary_index + 1][2]
                if boundary_index + 1 < len(boundaries)
                else len(text)
            )
            sections.append(
                Section(
                    heading=heading,
                    canonical_name=canonical_name,
                    start_pos=start_pos,
                    end_pos=end_pos,
                    text=text[content_start:end_pos].strip(),
                )
            )
        return sections

    @classmethod
    def _merge_heading_maps(cls, heading_map: dict[str, list[str]] | None) -> dict[str, list[str]]:
        if heading_map is not None:
            return heading_map

        merged = {canonical: list(synonyms) for canonical, synonyms in SECTION_HEADERS.items()}
        for canonical, synonyms in DEFAULT_UK_HEADING_SYNONYMS.items():
            bucket = merged.setdefault(canonical, [])
            for synonym in synonyms:
                if synonym not in bucket:
                    bucket.append(synonym)
        return merged

    @staticmethod
    def _line_starts(lines: list[str]) -> list[int]:
        starts: list[int] = []
        cursor = 0
        for line in lines:
            starts.append(cursor)
            cursor += len(line)
        return starts

    @classmethod
    def _has_adjacent_separator(cls, lines: list[str], index: int) -> bool:
        prev_is_separator = (
            index > 0
            and cls.separator_pattern.fullmatch(lines[index - 1].strip()) is not None
        )
        next_is_separator = (
            index + 1 < len(lines)
            and cls.separator_pattern.fullmatch(lines[index + 1].strip()) is not None
        )
        return prev_is_separator or next_is_separator

    @classmethod
    def _looks_like_heading(
        cls,
        header: str,
        has_adjacent_separator: bool,
        *,
        known_header: bool = False,
    ) -> bool:
        if not cls._matches_heading_pattern(header):
            return False
        words = header.split()
        if len(words) > 5 or len(header) > 40:
            return False
        if known_header or has_adjacent_separator:
            return True
        return header.isupper() or header.istitle() or header.lower() != header

    def _should_flag_creative_heading(
        self, header: str, has_adjacent_separator: bool, index: int
    ) -> bool:
        if not self._looks_like_heading(header, has_adjacent_separator):
            return False
        normalized = self._normalize_heading(header)
        if normalized in self.normalized_map:
            return False
        if index <= 1 and header.istitle() and len(header.split()) <= 2:
            return False
        return has_adjacent_separator or header.isupper() or header.endswith(":") or index > 2

    @staticmethod
    def _normalize_heading(value: str) -> str:
        normalized = re.sub(r"[^a-z/&\s]", "", value.lower())
        return re.sub(r"\s+", " ", normalized).strip()

    @staticmethod
    def _matches_heading_pattern(header: str) -> bool:
        stripped = header.strip()
        if not stripped or not stripped[0].isalpha():
            return False
        return all(
            char.isalpha() or char.isspace() or char in {"/", "&", "-", "'"}
            for char in stripped
        )
