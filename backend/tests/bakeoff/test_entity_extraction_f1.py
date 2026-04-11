from __future__ import annotations

from collections.abc import Callable, Iterable
from dataclasses import dataclass
from datetime import date, datetime
from statistics import mean

import pytest

from ats_checker.core.models import CandidateRecord, EducationEntry
from ats_checker.extractors.contact_extractor import ContactExtractor
from ats_checker.extractors.date_extractor import DateExtractor
from ats_checker.extractors.education_extractor import EducationExtractor
from ats_checker.extractors.section_detector import SectionDetector

pytestmark = pytest.mark.bakeoff

EXPECTED_FIXTURES = [
    ("uk_standard_01.txt", "uk_standard_01_expected.json"),
    ("uk_graduate_01.txt", "uk_graduate_01_expected.json"),
]


@dataclass(frozen=True)
class Metrics:
    precision: float
    recall: float
    f1: float


def _compute_metrics(extracted: set[str], expected: set[str]) -> Metrics:
    true_positives = len(extracted & expected)
    precision = true_positives / len(extracted) if extracted else (1.0 if not expected else 0.0)
    recall = true_positives / len(expected) if expected else 1.0
    f1 = 0.0 if precision + recall == 0 else 2 * precision * recall / (precision + recall)
    return Metrics(precision=precision, recall=recall, f1=f1)


def _normalise_text(value: str | None) -> str | None:
    if value is None:
        return None
    return " ".join(value.lower().split())


def _normalise_date(value: date | str | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, date):
        return value.strftime("%Y-%m")

    cleaned = value.strip()
    if not cleaned:
        return None
    if cleaned.lower() == "present":
        return "present"
    try:
        return datetime.fromisoformat(cleaned).strftime("%Y-%m")
    except ValueError:
        if len(cleaned) == 4 and cleaned.isdigit():
            return f"{cleaned}-01"
        return cleaned.lower()


def _contact_tokens(record: CandidateRecord) -> set[str]:
    contact = record.contact
    tokens: set[str] = set()
    for field in ("name", "email", "phone", "location", "linkedin", "github"):
        value = getattr(contact, field)
        normalised = _normalise_text(value)
        if normalised:
            tokens.add(f"{field}:{normalised}")
    return tokens


def _education_tokens(entries: Iterable[EducationEntry]) -> set[str]:
    tokens: set[str] = set()
    for entry in entries:
        for label, value in (
            ("degree", entry.degree_type),
            ("institution", entry.institution),
            ("graduation_date", _normalise_date(entry.graduation_date)),
        ):
            normalised = _normalise_text(value)
            if normalised:
                tokens.add(f"{label}:{normalised}")
    return tokens


def _date_tokens(record: CandidateRecord) -> set[str]:
    tokens: set[str] = set()
    for entry in record.experience:
        start = _normalise_date(entry.start)
        end = _normalise_date(entry.end)
        if start and end:
            tokens.add(f"{start}->{end}")
    return tokens


def _build_expected_record(payload: dict[str, object]) -> CandidateRecord:
    return CandidateRecord.model_validate(payload)


def _build_extracted_record(text: str) -> CandidateRecord:
    detector = SectionDetector()
    sections = detector.detect_sections(text)

    experience_text = "\n\n".join(
        section.text for section in sections if section.canonical_name == "experience"
    )
    education_text = "\n\n".join(
        section.text
        for section in sections
        if section.canonical_name in {"education", "certifications"}
    )

    contact = ContactExtractor().extract(text)
    date_ranges = DateExtractor().extract_date_ranges(experience_text or text)
    education = EducationExtractor().extract(education_text or text)

    return CandidateRecord(
        contact=contact,
        experience=[
            {
                "start": range_.start,
                "end": range_.end,
            }
            for range_ in date_ranges
        ],
        education=education,
    )


@pytest.mark.parametrize(("fixture_name", "expected_name"), EXPECTED_FIXTURES)
def test_entity_extraction_field_f1(
    fixture_name: str,
    expected_name: str,
    load_fixture: Callable[[str], str],
    load_expected: Callable[[str], dict[str, object]],
) -> None:
    text = load_fixture(f"cvs/{fixture_name}")
    extracted_record = _build_extracted_record(text)
    expected_record = _build_expected_record(load_expected(expected_name))

    contact_metrics = _compute_metrics(
        _contact_tokens(extracted_record),
        _contact_tokens(expected_record),
    )
    date_metrics = _compute_metrics(
        _date_tokens(extracted_record),
        _date_tokens(expected_record),
    )
    education_metrics = _compute_metrics(
        _education_tokens(extracted_record.education),
        _education_tokens(expected_record.education),
    )
    overall_f1 = mean([contact_metrics.f1, date_metrics.f1, education_metrics.f1])

    assert contact_metrics.f1 >= 0.85, f"{fixture_name} contact F1={contact_metrics.f1:.2f}"
    assert date_metrics.f1 >= 0.85, f"{fixture_name} date F1={date_metrics.f1:.2f}"
    assert education_metrics.f1 >= 0.85, f"{fixture_name} education F1={education_metrics.f1:.2f}"
    assert overall_f1 >= 0.85, f"{fixture_name} overall F1={overall_f1:.2f}"
