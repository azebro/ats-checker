from __future__ import annotations

import re
from collections import Counter

from ats_checker.core.models import LayoutReport, LayoutRisk, ParseResult, SeverityLevel
from ats_checker.extractors.hidden_text_detector import HiddenTextDetector
from ats_checker.extractors.section_detector import SectionDetector


class LayoutAnalyzer:
    """Stage 2 layout heuristics for ATS risk analysis and section detection."""

    column_gap_pattern = re.compile(r"\S(?:\s{4,}|\t)\S")
    table_border_pattern = re.compile(r"^[\s+|:\-_=]+$")

    def __init__(
        self,
        section_detector: SectionDetector | None = None,
        hidden_text_detector: HiddenTextDetector | None = None,
    ) -> None:
        self.section_detector = section_detector or SectionDetector()
        self.hidden_text_detector = hidden_text_detector or HiddenTextDetector()

    def analyze(self, parse_result: ParseResult) -> LayoutReport:
        text = parse_result.reading_order_text or parse_result.raw_text
        heading_map = parse_result.metadata.get("heading_synonyms")
        section_detector = self.section_detector
        if isinstance(heading_map, dict):
            section_detector = SectionDetector(heading_map=heading_map)

        sections = section_detector.detect_sections(text)

        multi_column = self._detect_multi_column(text, parse_result)
        has_tables = self._detect_tables(text)
        has_headers_footers = self._detect_headers_footers(text, parse_result.page_count)
        has_text_boxes = self._detect_text_boxes(text, parse_result)
        image_only_pages = self._detect_image_only(text, parse_result.page_count)
        hidden_text_risks = self.hidden_text_detector.detect(text)
        hidden_text_detected = bool(hidden_text_risks)

        risks: list[LayoutRisk] = []
        if multi_column:
            risks.append(
                LayoutRisk(
                    risk_type="multi_column",
                    severity=SeverityLevel.WARNING,
                    description=(
                        "Potential multi-column layout detected from alternating indentation and "
                        "column-like spacing patterns."
                    ),
                    penalty_points=-8,
                )
            )
        if has_tables:
            risks.append(
                LayoutRisk(
                    risk_type="table_layout",
                    severity=SeverityLevel.WARNING,
                    description=(
                        "Table-like or grid-aligned text detected; ATS parsers often read tables "
                        "unreliably."
                    ),
                    penalty_points=-8,
                )
            )
        if has_headers_footers:
            risks.append(
                LayoutRisk(
                    risk_type="headers_footers",
                    severity=SeverityLevel.WARNING,
                    description=(
                        "Repeated header/footer text suggests content may sit in "
                        "page margins."
                    ),
                    penalty_points=-10,
                )
            )
        if has_text_boxes:
            risks.append(
                LayoutRisk(
                    risk_type="text_boxes",
                    severity=SeverityLevel.WARNING,
                    description=(
                        "Short floating text fragments appear out of reading order, suggesting "
                        "text-box or sidebar content."
                    ),
                    penalty_points=-8,
                )
            )
        if image_only_pages:
            risks.append(
                LayoutRisk(
                    risk_type="image_only",
                    severity=SeverityLevel.CRITICAL,
                    description="Very little extractable text was found for the number of pages.",
                    penalty_points=-15,
                )
            )

        risks.extend(section_detector.last_risks)
        risks.extend(hidden_text_risks)

        return LayoutReport(
            parse_result=parse_result,
            multi_column=multi_column,
            has_tables=has_tables,
            has_headers_footers=has_headers_footers,
            has_text_boxes=has_text_boxes,
            image_only_pages=image_only_pages,
            hidden_text_detected=hidden_text_detected,
            sections=sections,
            risks=risks,
        )

    @classmethod
    def _detect_multi_column(cls, text: str, parse_result: ParseResult) -> bool:
        metadata_columns = parse_result.metadata.get("column_count")
        if isinstance(metadata_columns, int) and metadata_columns > 1:
            return True

        lines = cls._non_empty_lines(text)
        if len(lines) < 4:
            return False

        gap_lines = sum(bool(cls.column_gap_pattern.search(line)) for line in lines)
        indentations = [len(line) - len(line.lstrip()) for line in lines]
        indent_jumps = sum(
            abs(current - previous) >= 8
            for previous, current in zip(indentations, indentations[1:], strict=False)
        )
        short_ratio = sum(len(line.strip()) <= 35 for line in lines) / len(lines)
        long_ratio = sum(len(line.strip()) >= 60 for line in lines) / len(lines)
        distinct_indent_bands = len({indent // 4 for indent in indentations if indent >= 4})

        return gap_lines >= 3 or (
            short_ratio >= 0.30
            and long_ratio >= 0.15
            and (indent_jumps >= 3 or distinct_indent_bands >= 2)
        )

    @classmethod
    def _detect_tables(cls, text: str) -> bool:
        lines = cls._non_empty_lines(text)
        if not lines:
            return False

        if any("|" in line or "\t" in line for line in lines):
            return True
        if sum(bool(cls.table_border_pattern.fullmatch(line.strip())) for line in lines) >= 2:
            return True

        split_counts: Counter[int] = Counter()
        for line in lines:
            cells = [
                cell.strip()
                for cell in re.split(r"\s{2,}|\t|\|", line.strip())
                if cell.strip()
            ]
            if len(cells) >= 3:
                split_counts[len(cells)] += 1
        return any(count >= 3 for count in split_counts.values())

    @classmethod
    def _detect_headers_footers(cls, text: str, page_count: int) -> bool:
        pages = cls._split_pages(text, page_count)
        if len(pages) < 2:
            return False

        first_lines: Counter[str] = Counter()
        last_lines: Counter[str] = Counter()
        for page in pages:
            page_lines = cls._non_empty_lines(page)
            if not page_lines:
                continue
            first = cls._normalise_margin_line(page_lines[0])
            last = cls._normalise_margin_line(page_lines[-1])
            if len(first) >= 4:
                first_lines[first] += 1
            if len(last) >= 4:
                last_lines[last] += 1

        return any(count >= 2 for count in first_lines.values()) or any(
            count >= 2 for count in last_lines.values()
        )

    @staticmethod
    def _detect_text_boxes(text: str, parse_result: ParseResult) -> bool:
        if any(
            bool(parse_result.metadata.get(flag))
            for flag in ("text_boxes", "floating_text", "out_of_order_blocks")
        ):
            return True

        lines = [line for line in text.splitlines() if line.strip()]
        if len(lines) < 5:
            return False

        indented_fragments = [
            line
            for line in lines
            if len(line) - len(line.lstrip()) >= 10 and len(line.strip()) <= 30
        ]
        isolated_fragments = [
            line
            for line in lines
            if 2 <= len(line.strip()) <= 20 and not line.strip().endswith(":")
        ]
        return len(indented_fragments) >= 3 or (
            len(isolated_fragments) >= max(4, len(lines) // 3)
            and any(len(line.strip()) >= 60 for line in lines)
        )

    @staticmethod
    def _detect_image_only(text: str, page_count: int) -> bool:
        pages = max(page_count, 1)
        characters_per_page = len(re.sub(r"\s+", "", text)) / pages
        return characters_per_page < 50

    @staticmethod
    def _non_empty_lines(text: str) -> list[str]:
        return [line for line in text.splitlines() if line.strip()]

    @classmethod
    def _split_pages(cls, text: str, page_count: int) -> list[str]:
        if "\f" in text:
            pages = [page for page in text.split("\f") if page.strip()]
            if pages:
                return pages

        if page_count <= 1:
            return [text]

        lines = text.splitlines()
        if not lines:
            return [text]

        chunk_size = max(1, len(lines) // page_count)
        pages = [
            "\n".join(lines[index : index + chunk_size])
            for index in range(0, len(lines), chunk_size)
        ]
        return [page for page in pages if page.strip()] or [text]

    @staticmethod
    def _normalise_margin_line(line: str) -> str:
        normalized = re.sub(r"\bpage\b", "page", line.lower())
        normalized = re.sub(r"\d+", "", normalized)
        normalized = re.sub(r"\s+", " ", normalized)
        return normalized.strip(" -|")


class LayoutAnalysisStage:
    """Stage 2 — derive layout metadata, risk flags, and section markers."""

    def __init__(self, analyzer: LayoutAnalyzer | None = None) -> None:
        self.analyzer = analyzer or LayoutAnalyzer()

    def run(self, parse_result: ParseResult) -> LayoutReport:
        return self.analyzer.analyze(parse_result)
