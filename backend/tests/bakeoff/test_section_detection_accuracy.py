from __future__ import annotations

from collections.abc import Callable
from statistics import mean

import pytest

from ats_checker.extractors.section_detector import SectionDetector

pytestmark = pytest.mark.bakeoff

SECTION_CASES: dict[str, dict[str, object]] = {
    "uk_standard_01.txt": {
        "expected": {
            "summary",
            "skills",
            "experience",
            "education",
            "certifications",
            "references",
        },
        "creative_heading": False,
    },
    "uk_standard_02.txt": {
        "expected": {"summary", "skills", "experience", "education", "certifications"},
        "creative_heading": False,
    },
    "uk_graduate_01.txt": {
        "expected": {"summary", "education", "experience", "skills"},
        "creative_heading": False,
    },
    "uk_tech_01.txt": {
        "expected": {"summary", "skills", "experience", "education", "certifications"},
        "creative_heading": False,
    },
    "europass_01.txt": {
        "expected": {"contact", "summary", "experience", "education", "skills", "languages"},
        "creative_heading": False,
    },
    "edge_creative_headings.txt": {
        "expected": set(),
        "creative_heading": True,
    },
}


def _section_accuracy(expected: set[str], detected: set[str]) -> float:
    if not expected:
        return 1.0
    return len(expected & detected) / len(expected)


@pytest.mark.parametrize("fixture_name", SECTION_CASES, ids=list(SECTION_CASES))
def test_section_detector_detects_expected_sections(
    fixture_name: str,
    load_fixture: Callable[[str], str],
) -> None:
    case = SECTION_CASES[fixture_name]
    expected_sections = case["expected"]
    assert isinstance(expected_sections, set)

    detector = SectionDetector()
    text = load_fixture(f"cvs/{fixture_name}")
    sections = detector.detect_sections(text)
    detected_names = {section.canonical_name for section in sections}
    accuracy = _section_accuracy(expected_sections, detected_names)

    if expected_sections:
        missing = expected_sections - detected_names
        assert not missing, (
            f"{fixture_name} missed sections {sorted(missing)}; "
            f"detected={sorted(detected_names)} accuracy={accuracy:.0%}"
        )
        assert accuracy >= 0.9
    else:
        assert case["creative_heading"] is True
        assert any(risk.risk_type == "creative_heading" for risk in detector.last_risks)


def test_section_detection_corpus_accuracy(load_fixture: Callable[[str], str]) -> None:
    detector = SectionDetector()
    per_fixture_accuracies: list[float] = []
    total_expected = 0
    total_hits = 0

    for fixture_name, case in SECTION_CASES.items():
        expected_sections = case["expected"]
        assert isinstance(expected_sections, set)
        text = load_fixture(f"cvs/{fixture_name}")
        detected_names = {section.canonical_name for section in detector.detect_sections(text)}

        per_fixture_accuracies.append(_section_accuracy(expected_sections, detected_names))
        total_expected += len(expected_sections)
        total_hits += len(expected_sections & detected_names)

    corpus_accuracy = total_hits / total_expected if total_expected else 1.0
    mean_fixture_accuracy = mean(per_fixture_accuracies)

    assert corpus_accuracy >= 0.9, (
        f"Section detection corpus accuracy was {corpus_accuracy:.1%}; "
        f"mean fixture accuracy was {mean_fixture_accuracy:.1%}"
    )
