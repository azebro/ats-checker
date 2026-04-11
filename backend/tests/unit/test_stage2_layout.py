from __future__ import annotations

import pytest

from ats_checker.core.models import ParseResult
from ats_checker.extractors.hidden_text_detector import HiddenTextDetector
from ats_checker.extractors.section_detector import SectionDetector
from ats_checker.pipeline.stage2_layout import LayoutAnalysisStage, LayoutAnalyzer

pytestmark = pytest.mark.unit


def make_parse_result(text: str, *, page_count: int = 1, ocr_used: bool = False) -> ParseResult:
    return ParseResult(
        raw_text=text,
        reading_order_text=text,
        page_count=page_count,
        ocr_used=ocr_used,
    )


def test_section_detector_matches_standard_and_uk_headings() -> None:
    detector = SectionDetector()
    text = """
Personal Statement
Experienced software engineer with a UK-focused CV.

Career History
Acme Ltd — Senior Engineer

Education
BSc Computer Science

Key Skills
Python, FastAPI, SQL
""".strip()

    sections = detector.detect_sections(text)

    assert [section.canonical_name for section in sections] == [
        "summary",
        "experience",
        "education",
        "skills",
    ]
    assert sections[0].heading == "Personal Statement"
    assert "Experienced software engineer" in sections[0].text
    assert "Acme Ltd" in sections[1].text


@pytest.mark.parametrize(
    ("heading", "canonical_name"),
    [
        ("WORK EXPERIENCE", "experience"),
        ("Education:", "education"),
        ("eDuCaTiOn", "education"),
    ],
)
def test_section_detector_handles_case_and_colon_variants(
    heading: str, canonical_name: str
) -> None:
    detector = SectionDetector()

    sections = detector.detect_sections(f"{heading}\nContent for the section.")

    assert len(sections) == 1
    assert sections[0].canonical_name == canonical_name
    assert sections[0].text == "Content for the section."


def test_section_detector_supports_separator_lines_and_section_bounds() -> None:
    detector = SectionDetector()
    text = """
Summary
=======
UK engineer with 8 years of experience.

Skills
------
Python
SQL
FastAPI
""".strip()

    sections = detector.detect_sections(text)

    assert [section.canonical_name for section in sections] == ["summary", "skills"]
    assert "UK engineer" in sections[0].text
    assert "FastAPI" in sections[1].text
    assert sections[0].start_pos < sections[0].end_pos <= sections[1].start_pos


def test_section_detector_flags_creative_headings_without_matching_them() -> None:
    detector = SectionDetector()
    text = """
My Journey
Built web platforms for UK clients.

Toolbox
Python, SQL, Docker
""".strip()

    sections = detector.detect_sections(text)

    assert sections == []
    assert {risk.risk_type for risk in detector.last_risks} == {"creative_heading"}
    assert all(risk.penalty_points == -4 for risk in detector.last_risks)


def test_section_detector_returns_empty_list_when_no_headings_exist() -> None:
    detector = SectionDetector()

    sections = detector.detect_sections(
        "Jane Doe is a platform engineer with experience across finance and healthcare."
    )

    assert sections == []
    assert detector.last_risks == []


def test_layout_analyzer_detects_multi_column_and_table_patterns() -> None:
    analyzer = LayoutAnalyzer()
    text = """
Work Experience          Key Skills          Certifications
Senior Engineer          Python              AWS
Platform Lead            FastAPI             Azure
Team Manager             SQL                 Docker
""".strip()

    report = analyzer.analyze(make_parse_result(text))

    assert report.multi_column is True
    assert report.has_tables is True
    assert {"multi_column", "table_layout"} <= {risk.risk_type for risk in report.risks}


def test_layout_analyzer_flags_image_only_when_text_is_sparse() -> None:
    analyzer = LayoutAnalyzer()

    report = analyzer.analyze(make_parse_result("Scan", page_count=2, ocr_used=True))

    assert report.image_only_pages is True
    image_risk = next(risk for risk in report.risks if risk.risk_type == "image_only")
    assert image_risk.penalty_points == -15


def test_layout_analyzer_keeps_normal_single_column_text_clean() -> None:
    analyzer = LayoutAnalyzer()
    text = """
Professional Summary
Software engineer specialising in ATS-safe, single-column CVs for UK employers.

Work Experience
Acme Ltd
- Delivered FastAPI services and improved deployment reliability.

Education
BSc Computer Science
""".strip()

    report = analyzer.analyze(make_parse_result(text))

    assert report.multi_column is False
    assert report.has_tables is False
    assert report.hidden_text_detected is False
    assert report.image_only_pages is False
    assert [section.canonical_name for section in report.sections] == [
        "summary",
        "experience",
        "education",
    ]


def test_hidden_text_detector_finds_keyword_stuffing_and_repetition() -> None:
    detector = HiddenTextDetector()
    text = """
python, sql, aws, docker, kubernetes, terraform, fastapi, django, flask, linux, agile
python python python python python python delivered python services.
pythonsqlawsdockerkubernetesterraformfastapidjangoflasklinuxagileleadershipstakeholdermanagement
""".strip()

    risks = detector.detect(text)

    assert {risk.risk_type for risk in risks} == {"keyword_stuffing", "excessive_repetition"}
    assert any(risk.penalty_points == -15 for risk in risks)
    assert any(risk.penalty_points == -4 for risk in risks)


def test_layout_report_aggregates_risks_sections_and_penalties() -> None:
    stage = LayoutAnalysisStage()
    text = """
Jane Doe CV
Page 1
Work Experience
Lead Engineer at Example Corp
Python, SQL, AWS, Docker, Kubernetes, Terraform, FastAPI, Django, Flask, Linux
\f
Jane Doe CV
Page 2
My Journey
python python python python python python delivered reliable services.
""".strip()

    report = stage.run(make_parse_result(text, page_count=2, ocr_used=True))

    risk_types = {risk.risk_type for risk in report.risks}

    assert report.has_headers_footers is True
    assert report.hidden_text_detected is True
    assert "experience" in [section.canonical_name for section in report.sections]
    assert {
        "headers_footers",
        "creative_heading",
        "keyword_stuffing",
        "excessive_repetition",
    } <= risk_types
    experience_section = next(
        section for section in report.sections if section.canonical_name == "experience"
    )
    assert "Lead Engineer at Example Corp" in experience_section.text
    assert experience_section.start_pos < experience_section.end_pos
