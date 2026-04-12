from __future__ import annotations

import pytest

from ats_checker.core.models import (
    CandidateRecord,
    ContactInfo,
    ParsedJD,
    Preferences,
    Requirements,
    Skill,
    WorkEntry,
)
from ats_checker.scoring.cover_letter import CoverLetterCheck, CoverLetterScore, CoverLetterValidator

pytestmark = pytest.mark.unit


def _good_cover_letter() -> str:
    return (
        "Dear Hiring Manager,\n\n"
        "I am writing to express my interest in the Senior Software Engineer position "
        "at Acme Corp. With over five years of experience in Python, Django, and cloud "
        "infrastructure, I believe I am well suited for this role.\n\n"
        "In my current position at Example Ltd, I have led the development of RESTful "
        "APIs serving millions of requests daily. I have extensive experience with AWS, "
        "Docker, and CI/CD pipelines. My work on distributed systems has improved service "
        "reliability by 40 per cent.\n\n"
        "I am particularly drawn to Acme Corp's commitment to open-source software and "
        "would welcome the opportunity to contribute to your engineering team.\n\n"
        "Kind regards,\n"
        "Jane Doe"
    )


def _short_cover_letter() -> str:
    return "Dear Sir, I want this job. Thanks, Bob Smith"


def _no_greeting_no_closing() -> str:
    return (
        "I have been working as a developer for years. "
        "I know Python and SQL and many other things. " * 20
    )


def _casual_cover_letter() -> str:
    return (
        "Hey dude,\n\n"
        "Gonna apply for this gig lol. I'm pretty good at coding tbh. "
        "Been doing it for ages innit.\n\n"
        "Cheers mate,\n"
        "Bob Smith"
    )


def _make_candidate(
    name: str = "Jane Doe",
    email: str = "jane@example.com",
    skills: list[str] | None = None,
) -> CandidateRecord:
    skill_list = skills or ["Python", "Django", "AWS"]
    return CandidateRecord(
        contact=ContactInfo(name=name, email=email, phone="+44 7700 900123"),
        experience=[
            WorkEntry(title="Engineer", company="Example Ltd", start="2020", end="2024"),
        ],
        skills=[Skill(name=s) for s in skill_list],
    )


def _make_jd(
    title: str = "Senior Software Engineer",
    required_skills: list[str] | None = None,
    responsibilities: list[str] | None = None,
) -> ParsedJD:
    return ParsedJD(
        title=title,
        required=Requirements(skills=required_skills or ["Python", "Django", "AWS", "Docker"]),
        responsibilities=responsibilities or ["develop APIs", "maintain infrastructure"],
    )


class TestParseability:
    def test_good_text_scores_high(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        assert result.parseability >= 7.0

    def test_empty_text_scores_zero(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate("")
        assert result.parseability == 0.0

    def test_very_short_text_partial_credit(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_short_cover_letter())
        # Too short for full credit but text is extractable
        assert 0 < result.parseability < 10.0

    def test_hidden_text_penalised(self) -> None:
        validator = CoverLetterValidator()
        stuffed = "A" * 50 + " " + _good_cover_letter()
        result = validator.validate(stuffed)
        clean_result = validator.validate(_good_cover_letter())
        assert result.parseability <= clean_result.parseability


class TestContentRelevance:
    def test_high_overlap_scores_well(self) -> None:
        validator = CoverLetterValidator()
        jd = _make_jd(required_skills=["Python", "Django", "AWS", "Docker"])
        result = validator.validate(_good_cover_letter(), parsed_jd=jd)
        assert result.content_relevance >= 3.0

    def test_no_overlap_scores_low(self) -> None:
        validator = CoverLetterValidator()
        jd = _make_jd(
            required_skills=["Haskell", "Erlang", "OCaml", "Rust"],
            responsibilities=[],
        )
        result = validator.validate(_good_cover_letter(), parsed_jd=jd)
        # Title match alone gives 2-3 points; no keyword matches keeps score low
        assert result.content_relevance <= 3.0

    def test_no_jd_means_zero(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        assert result.content_relevance == 0.0

    def test_job_title_match_boosts_score(self) -> None:
        validator = CoverLetterValidator()
        jd = _make_jd(title="Senior Software Engineer")
        result = validator.validate(_good_cover_letter(), parsed_jd=jd)
        assert result.content_relevance > 0


class TestStructure:
    def test_good_structure(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        assert result.structure >= 3.0

    def test_no_greeting_or_closing(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_no_greeting_no_closing())
        assert result.structure < 3.0

    def test_casual_tone_penalised(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_casual_cover_letter())
        # professional_tone check should fail
        tone_checks = [
            c for c in result.binary_checks if c.name == "professional_tone"
        ]
        assert tone_checks
        assert not tone_checks[0].passed


class TestConsistency:
    def test_name_and_skills_match(self) -> None:
        validator = CoverLetterValidator()
        candidate = _make_candidate(name="Jane Doe", skills=["Python", "Django", "AWS"])
        result = validator.validate(_good_cover_letter(), candidate=candidate)
        assert result.consistency >= 2.0

    def test_no_candidate_means_zero(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        assert result.consistency == 0.0

    def test_mismatched_name_lower_score(self) -> None:
        validator = CoverLetterValidator()
        candidate = _make_candidate(name="Bob Smith", skills=["Java", "C++"])
        result = validator.validate(_good_cover_letter(), candidate=candidate)
        same_name_candidate = _make_candidate(
            name="Jane Doe", skills=["Python", "Django"]
        )
        result_matched = validator.validate(
            _good_cover_letter(), candidate=same_name_candidate
        )
        assert result.consistency < result_matched.consistency


class TestBinaryChecks:
    def test_all_eight_checks_on_full_validation(self) -> None:
        validator = CoverLetterValidator()
        jd = _make_jd()
        result = validator.validate(_good_cover_letter(), parsed_jd=jd)
        names = {c.name for c in result.binary_checks}
        expected = {
            "text_extractable",
            "reasonable_length",
            "no_hidden_text",
            "keyword_overlap",
            "has_greeting",
            "has_closing",
            "professional_tone",
            "name_present",
        }
        assert expected == names

    def test_text_extractable_passes_on_good_text(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        check = next(c for c in result.binary_checks if c.name == "text_extractable")
        assert check.passed is True

    def test_text_extractable_fails_on_empty(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate("")
        check = next(c for c in result.binary_checks if c.name == "text_extractable")
        assert check.passed is False

    def test_has_greeting_passes(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        check = next(c for c in result.binary_checks if c.name == "has_greeting")
        assert check.passed is True

    def test_has_closing_passes(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        check = next(c for c in result.binary_checks if c.name == "has_closing")
        assert check.passed is True

    def test_reasonable_length_fails_on_short(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate("Hello there.")
        check = next(c for c in result.binary_checks if c.name == "reasonable_length")
        assert check.passed is False

    def test_keyword_overlap_passes_with_jd(self) -> None:
        validator = CoverLetterValidator()
        jd = _make_jd(required_skills=["Python", "Django", "AWS", "Docker"])
        result = validator.validate(_good_cover_letter(), parsed_jd=jd)
        check = next(c for c in result.binary_checks if c.name == "keyword_overlap")
        assert check.passed is True

    def test_no_hidden_text_passes_clean(self) -> None:
        validator = CoverLetterValidator()
        result = validator.validate(_good_cover_letter())
        check = next(c for c in result.binary_checks if c.name == "no_hidden_text")
        assert check.passed is True


class TestWordCountBoundaries:
    def test_exactly_200_words(self) -> None:
        validator = CoverLetterValidator()
        text = "word " * 200
        result = validator.validate(text)
        check = next(c for c in result.binary_checks if c.name == "reasonable_length")
        assert check.passed is True

    def test_exactly_800_words(self) -> None:
        validator = CoverLetterValidator()
        text = "word " * 800
        result = validator.validate(text)
        check = next(c for c in result.binary_checks if c.name == "reasonable_length")
        assert check.passed is True

    def test_199_words_fails(self) -> None:
        validator = CoverLetterValidator()
        text = "word " * 199
        result = validator.validate(text)
        check = next(c for c in result.binary_checks if c.name == "reasonable_length")
        assert check.passed is False

    def test_801_words_fails(self) -> None:
        validator = CoverLetterValidator()
        text = "word " * 801
        result = validator.validate(text)
        check = next(c for c in result.binary_checks if c.name == "reasonable_length")
        assert check.passed is False


class TestTotalScore:
    def test_total_is_sum_of_dimensions(self) -> None:
        validator = CoverLetterValidator()
        jd = _make_jd()
        candidate = _make_candidate()
        result = validator.validate(_good_cover_letter(), candidate=candidate, parsed_jd=jd)
        expected = (
            result.parseability
            + result.content_relevance
            + result.structure
            + result.consistency
        )
        assert result.total == round(expected, 1)
