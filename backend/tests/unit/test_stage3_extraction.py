from __future__ import annotations

import json
from datetime import date
from types import SimpleNamespace

import pytest

from ats_checker.core.errors import ProviderError
from ats_checker.core.models import (
    CandidateRecord,
    ContactInfo,
    ExtractionMetadata,
    LayoutReport,
    ParseResult,
    Section,
)
from ats_checker.core.privacy import redact_for_llm
from ats_checker.extractors.contact_extractor import ContactExtractor
from ats_checker.extractors.date_extractor import DateExtractor
from ats_checker.extractors.education_extractor import EducationExtractor
from ats_checker.llm.azure_foundry import AzureFoundryExtractor
from ats_checker.llm.extraction_result import ExtractionResult
from ats_checker.pipeline.stage3_extraction import EntityExtractor

pytestmark = pytest.mark.unit


def build_layout_report() -> LayoutReport:
    text = "\n".join(
        [
            "John Smith",
            "London",
            (
                "john.smith@example.com | +44 7700 900123 | "
                "linkedin.com/in/john-smith | github.com/johnsmith"
            ),
            "",
            "Personal Statement",
            "Senior software engineer with UK market experience.",
            "",
            "Experience",
            "Senior Software Engineer, Example Ltd, Jan 2015 - Dec 2017",
            "Engineering Manager, Example Group, Jun 2017 - Mar 2019",
            "Lead Platform Engineer, Other Co, Jan 2020 - Dec 2022",
            "",
            "Education",
            "BSc (Hons) Computer Science, University of Manchester, 2018",
            "CIPD Level 5",
            "",
            "Key Skills",
            "Python, FastAPI, SQL, Azure",
            "",
            "Right to Work: Eligible to work in the UK",
            "Notice Period: 1 month",
            "Driving Licence: Full clean UK licence",
            "Security Clearance: SC",
        ]
    )
    return LayoutReport(
        parse_result=ParseResult(raw_text=text, reading_order_text=text),
        sections=[
            Section(heading="Contact", canonical_name="contact", text=text[:180]),
            Section(
                heading="Personal Statement",
                canonical_name="summary",
                text="Senior software engineer with UK market experience.",
            ),
            Section(
                heading="Experience",
                canonical_name="experience",
                text=(
                    "Senior Software Engineer, Example Ltd, Jan 2015 - Dec 2017\n"
                    "Engineering Manager, Example Group, Jun 2017 - Mar 2019\n"
                    "Lead Platform Engineer, Other Co, Jan 2020 - Dec 2022"
                ),
            ),
            Section(
                heading="Education",
                canonical_name="education",
                text="BSc (Hons) Computer Science, University of Manchester, 2018\nCIPD Level 5",
            ),
            Section(
                heading="Key Skills",
                canonical_name="skills",
                text="Python, FastAPI, SQL, Azure",
            ),
        ],
    )


@pytest.mark.parametrize(
    ("phone", "expected"),
    [
        ("07700 900123", "07700 900123"),
        ("+44 7700 900123", "+44 7700 900123"),
        ("020 7946 0958", "020 7946 0958"),
        ("+44 20 7946 0958", "+44 20 7946 0958"),
    ],
)
def test_contact_extractor_recognises_uk_phone_variants(phone: str, expected: str) -> None:
    text = f"John Smith\nLondon\njohn.smith@example.com\n{phone}"
    contact = ContactExtractor().extract(text)
    assert contact.name == "John Smith"
    assert contact.email == "john.smith@example.com"
    assert contact.phone == expected


def test_contact_extractor_finds_email_profiles_and_name() -> None:
    text = "\n".join(
        [
            "John Smith",
            "Manchester",
            "j.smith+cv@company.co.uk",
            "linkedin.com/in/john-smith",
            "github.com/johnsmith",
        ]
    )
    contact = ContactExtractor().extract(text)
    assert contact.name == "John Smith"
    assert contact.email == "j.smith+cv@company.co.uk"
    assert contact.linkedin == "https://linkedin.com/in/john-smith"
    assert contact.github == "https://github.com/johnsmith"


@pytest.mark.parametrize(
    "value",
    [
        "January 2020 - Present",
        "Jan 2020 - Dec 2023",
        "2020 - Present",
        "2018 - 2020",
        "01/2020 - 12/2023",
        "15/03/2020 - 15/04/2021",
    ],
)
def test_date_extractor_parses_supported_formats(value: str) -> None:
    ranges = DateExtractor().extract_date_ranges(value)
    assert len(ranges) == 1
    assert ranges[0].start <= ranges[0].end


@pytest.mark.parametrize("synonym", ["Present", "current", "now", "ongoing", "today", "till date"])
def test_date_extractor_understands_present_synonyms(synonym: str) -> None:
    ranges = DateExtractor().extract_date_ranges(f"Jan 2020 - {synonym}")
    assert len(ranges) == 1
    assert ranges[0].is_current is True
    assert ranges[0].end.year >= date.today().year


def test_date_extractor_merges_overlaps_and_detects_gaps() -> None:
    text = "\n".join(
        [
            "Software Engineer, Jan 2015 - Dec 2017",
            "Engineering Manager, Jun 2017 - Mar 2019",
            "Lead Engineer, Jan 2020 - Dec 2022",
        ]
    )
    extractor = DateExtractor()
    ranges = extractor.extract_date_ranges(text)
    summary = extractor.calculate_experience(ranges)
    gaps = extractor.find_gaps(ranges)

    assert (summary.years, summary.months) == (7, 3)
    assert gaps
    assert gaps[0].start.year == 2019


def test_education_extractor_parses_uk_degrees_and_phd() -> None:
    text = "\n".join(
        [
            "BSc (Hons) Computer Science, University of Manchester, 2018",
            "A-Levels: Mathematics (A*), Physics (A), Chemistry (A)",
            "PhD in Molecular Biology, University of Oxford, 2022",
        ]
    )
    entries = EducationExtractor().extract(text)

    assert len(entries) >= 3
    assert any(entry.degree_type == "BSc (Hons)" for entry in entries)
    assert any(entry.field and "Computer Science" in entry.field for entry in entries)
    assert any(entry.institution == "University of Manchester" for entry in entries)
    assert any(entry.degree_type in {"A-Levels", "A-Level"} for entry in entries)
    assert any(
        entry.degree_type == "PhD" and entry.institution == "University of Oxford"
        for entry in entries
    )


def test_education_extractor_extracts_chartered_certifications() -> None:
    certifications = EducationExtractor().extract_certifications(
        "CIPD Level 5\nMRICS Chartered Surveyor"
    )
    names = {cert.name for cert in certifications}
    assert "CIPD Level 5" in names
    assert "MRICS Chartered Surveyor" in names


@pytest.mark.parametrize(
    "source",
    [
        "Date of Birth: 15/03/1990",
        "DOB: 1990-03-15",
        "Born: 15 March 1990",
        "Nationality: British",
        "Citizenship: UK",
        "Marital Status: Single",
        "Married",
        "Photo available on request",
        "[Photo]",
        "Profile image attached",
    ],
)
def test_redaction_pipeline_masks_sensitive_fields(source: str) -> None:
    redacted = redact_for_llm(source)
    assert "[REDACTED_" in redacted


def test_redaction_pipeline_preserves_relevant_cv_content() -> None:
    text = (
        "John Smith\njohn.smith@example.com\n07700 900123\n"
        "Senior Engineer\nSkills: Python, FastAPI\n"
        "BSc (Hons) Computer Science"
    )
    redacted = redact_for_llm(text)
    assert "John Smith" in redacted
    assert "john.smith@example.com" in redacted
    assert "07700 900123" in redacted
    assert "Senior Engineer" in redacted
    assert "Python" in redacted
    assert "BSc (Hons) Computer Science" in redacted


def test_azure_foundry_extractor_requires_endpoint(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.delenv("AZURE_OPENAI_ENDPOINT", raising=False)
    extractor = AzureFoundryExtractor(endpoint=None)
    with pytest.raises(ProviderError, match="AZURE_OPENAI_ENDPOINT"):
        extractor.extract("John Smith", CandidateRecord)


def test_azure_foundry_extractor_parses_mocked_response(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("AZURE_OPENAI_ENDPOINT", "https://example.openai.azure.com")
    extractor = AzureFoundryExtractor(deployment="gpt-4.1-mini")
    payload = {
        "contact": {"name": "Jane Doe", "email": "jane@example.com"},
        "summary": "Test",
        "experience": [],
        "education": [],
        "skills": [],
        "certifications": [],
        "languages": [],
        "total_experience": {"years": 2, "months": 6},
        "uk_fields": {"right_to_work": "UK"},
        "extraction_meta": {
            "provider_id": "stub",
            "model_id": "stub",
            "prompt_hash": "x",
            "confidence": 0.0,
            "fallback_used": False,
            "token_usage": 0,
            "cost_usd": 0.0,
        },
    }

    response = SimpleNamespace(
        choices=[SimpleNamespace(message=SimpleNamespace(content=json.dumps(payload)))],
        usage=SimpleNamespace(prompt_tokens=100, completion_tokens=40, total_tokens=140),
    )

    class FakeClient:
        def __init__(self) -> None:
            self.chat = SimpleNamespace(completions=SimpleNamespace(create=lambda **_: response))

    extractor._client = FakeClient()  # type: ignore[assignment]
    result = extractor.extract("Jane Doe CV", CandidateRecord)

    assert result.validated_output is not None
    assert result.validated_output.contact.email == "jane@example.com"
    assert result.provider_id == "azure-foundry"
    assert result.token_usage == 140
    assert result.cost_usd > 0


def test_entity_extractor_falls_back_to_individual_extractors() -> None:
    class UnavailableLLM:
        def extract(
            self,
            text: str,
            schema: type[CandidateRecord],
        ) -> ExtractionResult[CandidateRecord]:
            raise ProviderError("not configured")

    record = EntityExtractor(llm_extractor=UnavailableLLM()).process(build_layout_report())  # type: ignore[arg-type]

    assert record.contact.email == "john.smith@example.com"
    assert record.contact.phone == "+44 7700 900123"
    assert record.education
    assert record.certifications
    assert {skill.name for skill in record.skills} >= {"Python", "FastAPI", "SQL", "Azure"}
    assert (record.total_experience.years, record.total_experience.months) == (7, 3)
    assert record.extraction_meta.fallback_used is True


def test_entity_extractor_uses_llm_output_and_preserves_metadata() -> None:
    class MockLLM:
        def extract(
            self,
            text: str,
            schema: type[CandidateRecord],
        ) -> ExtractionResult[CandidateRecord]:
            return ExtractionResult[CandidateRecord](
                validated_output=CandidateRecord(
                    contact=ContactInfo(name="Jane Doe", email="jane@example.com"),
                    summary="Structured summary",
                    extraction_meta=ExtractionMetadata(),
                ),
                provider_id="azure-foundry",
                model_id="gpt-4.1-mini",
                prompt_hash="abc123",
                confidence=0.92,
                token_usage=321,
                cost_usd=0.0123,
            )

    record = EntityExtractor(llm_extractor=MockLLM()).process(build_layout_report())  # type: ignore[arg-type]

    assert record.contact.name == "Jane Doe"
    assert record.contact.email == "jane@example.com"
    assert record.contact.phone == "+44 7700 900123"
    assert record.extraction_meta.model_id == "gpt-4.1-mini"
    assert record.extraction_meta.token_usage == 321
    assert record.extraction_meta.fallback_used is False


def test_entity_extractor_finds_contact_in_preamble_above_sections() -> None:
    """Contact info above the first section heading must still be extracted."""
    raw_text = "\n".join(
        [
            "Joshua Zebrowski",
            "Mobile: +44 7534925234, Email: josh@zebrowski.me",
            "LinkedIn: https://www.linkedin.com/in/joshua-zebrowski/",
            "",
            "PROFILE",
            "I am a passionate computer science student pursuing a BSc.",
            "",
            "TECHNICAL SKILLS",
            "Languages: Java, Python, TypeScript",
        ]
    )

    layout = LayoutReport(
        parse_result=ParseResult(raw_text=raw_text, reading_order_text=raw_text),
        sections=[
            Section(
                heading="PROFILE",
                canonical_name="summary",
                text="I am a passionate computer science student pursuing a BSc.",
            ),
            Section(
                heading="TECHNICAL SKILLS",
                canonical_name="skills",
                text="Languages: Java, Python, TypeScript",
            ),
        ],
    )

    class UnavailableLLM:
        def extract(
            self, text: str, schema: type[CandidateRecord]
        ) -> ExtractionResult[CandidateRecord]:
            raise ProviderError("not configured")

    record = EntityExtractor(llm_extractor=UnavailableLLM()).process(layout)  # type: ignore[arg-type]

    assert record.contact.name == "Joshua Zebrowski"
    assert record.contact.email == "josh@zebrowski.me"
    assert record.contact.phone == "+44 7534925234"
