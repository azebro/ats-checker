from __future__ import annotations

import pytest

from ats_checker.core.models import (
    CandidateRecord,
    Certification,
    ContactInfo,
    EducationEntry,
    ExperienceSummary,
    FileFormat,
    GapItem,
    LayoutReport,
    LayoutRisk,
    MatchResult,
    ParseResult,
    ScoringInput,
    ScoringMode,
    Section,
    SeverityLevel,
    Skill,
    SkillMatch,
    WorkEntry,
)
from ats_checker.matchers.jd_parser import BasicJDParser
from ats_checker.matchers.keyword_matcher import KeywordMatcher
from ats_checker.pipeline.stage4_matching import JDMatchingStage
from ats_checker.scoring.dimensions import (
    build_consistency_dimension,
    build_keyword_alignment_dimension,
    build_parseability_dimension,
    build_section_completeness_dimension,
)
from ats_checker.scoring.engine import ScoringEngine
from ats_checker.scoring.penalties import calculate_penalties
from ats_checker.scoring.report import ReportGenerator, build_binary_checks, interpret_score

pytestmark = pytest.mark.unit


def make_candidate(
    *,
    email: str | None = "jane@example.com",
    phone: str | None = "+44 7700 900123",
    location: str | None = "London, UK",
    include_experience: bool = True,
    include_education: bool = True,
    include_skills: bool = True,
    include_certification: bool = True,
) -> CandidateRecord:
    return CandidateRecord(
        contact=ContactInfo(name="Jane Doe", email=email, phone=phone, location=location),
        summary="Platform engineer with strong Python and Azure delivery experience.",
        experience=[
            WorkEntry(
                title="Senior Platform Engineer",
                company="Example Ltd",
                start="Jan 2020",
                end="Mar 2024",
                description="Delivered Python and SQL services on Azure and Docker.",
                skills=["Python", "SQL", "Azure"],
            )
        ]
        if include_experience
        else [],
        education=[
            EducationEntry(
                degree_type="Bachelor's degree",
                field="Computer Science",
                institution="University of Leeds",
                graduation_date="2018",
            )
        ]
        if include_education
        else [],
        skills=[Skill(name="Python"), Skill(name="SQL"), Skill(name="Azure")]
        if include_skills
        else [],
        certifications=[Certification(name="AWS Certified Developer")]
        if include_certification
        else [],
        total_experience=ExperienceSummary(years=6, months=0),
    )


def make_layout_report(
    *,
    file_format: FileFormat = FileFormat.DOCX,
    text: str | None = None,
    raw_text: str | None = None,
    ocr_used: bool = False,
    multi_column: bool = False,
    has_tables: bool = False,
    has_headers_footers: bool = False,
    has_text_boxes: bool = False,
    image_only: bool = False,
    hidden_text: bool = False,
    sections: list[Section] | None = None,
    risks: list[LayoutRisk] | None = None,
    size_bytes: int = 120_000,
) -> LayoutReport:
    experience_details = (
        "Delivered Python, SQL, Azure, and Docker services for finance, health, "
        "and public-sector clients while improving reliability, automation, and "
        "deployment standards across several teams. "
        * 6
    )
    default_text = "\n".join(
        [
            "Jane Doe",
            "London, UK",
            "jane@example.com | +44 7700 900123",
            "",
            "Personal Statement",
            "Platform engineer with 6 years of experience.",
            "",
            "Work Experience",
            "Senior Platform Engineer, Example Ltd, Jan 2020 - Mar 2024",
            experience_details,
            "",
            "Education",
            "Bachelor's degree in Computer Science, 2018",
            "",
            "Key Skills",
            "Python, SQL, Azure, Docker",
            "",
        ]
    )
    body_text = text if text is not None else default_text
    raw = raw_text if raw_text is not None else body_text
    return LayoutReport(
        parse_result=ParseResult(
            raw_text=raw,
            reading_order_text=body_text,
            format=file_format,
            ocr_used=ocr_used,
            metadata={"size_bytes": size_bytes},
        ),
        multi_column=multi_column,
        has_tables=has_tables,
        has_headers_footers=has_headers_footers,
        has_text_boxes=has_text_boxes,
        image_only_pages=image_only,
        hidden_text_detected=hidden_text,
        sections=sections
        if sections is not None
        else [
            Section(heading="Personal Statement", canonical_name="summary", text="Summary"),
            Section(heading="Work Experience", canonical_name="experience", text="Experience"),
            Section(heading="Education", canonical_name="education", text="Education"),
            Section(heading="Key Skills", canonical_name="skills", text="Skills"),
        ],
        risks=risks or [],
    )


def test_basic_jd_parser_parses_required_and_preferred_sections() -> None:
    parser = BasicJDParser()
    jd_text = """
    Senior Platform Engineer
    Required:
    Python, SQL, FastAPI

    Preferred:
    Docker; Kubernetes
    """.strip()

    parsed = parser.parse(jd_text)

    assert parsed.required.skills == ["Python", "SQL", "FastAPI"]
    assert parsed.preferred.skills == ["Docker", "Kubernetes"]


def test_basic_jd_parser_extracts_experience_and_education_requirements() -> None:
    parser = BasicJDParser()
    jd_text = """
    Data Engineer
    Must have: Python, Azure
    Minimum 5 years experience in data engineering.
    Bachelor's degree required.
    Master's preferred.
    """.strip()

    parsed = parser.parse(jd_text)

    assert parsed.required.experience_years == 5
    assert parsed.required.education_level == "Bachelor's degree"
    assert parsed.preferred.education_level == "Master's degree"


def test_basic_jd_parser_handles_jds_without_explicit_sections() -> None:
    parser = BasicJDParser()
    jd_text = """
    Platform Engineer
    We are looking for someone with experience with Python, SQL and Azure.
    Strong communication and mentoring skills are helpful.
    """.strip()

    parsed = parser.parse(jd_text)

    assert {"Python", "SQL", "Azure"} <= set(parsed.required.skills)


def test_keyword_matcher_returns_full_match_for_required_skills() -> None:
    candidate = make_candidate()
    parsed_jd = BasicJDParser().parse("Required: Python, SQL, Azure")

    result = KeywordMatcher().match(candidate, parsed_jd)

    assert result.overall_match_pct == 100.0
    assert result.missing_required == []
    assert {match.skill for match in result.skill_matches} >= {"Python", "SQL", "Azure"}


def test_keyword_matcher_returns_partial_match_when_some_skills_are_missing() -> None:
    candidate = make_candidate(include_skills=False)
    candidate.experience[0].description = "Built Python APIs on Azure."
    candidate.experience[0].skills = []
    parsed_jd = BasicJDParser().parse("Required: Python, SQL, Docker")

    result = KeywordMatcher().match(candidate, parsed_jd)

    assert result.overall_match_pct == pytest.approx(33.33, rel=1e-2)
    assert result.missing_required == ["SQL", "Docker"]


def test_keyword_matcher_returns_zero_when_no_jd_skills_are_found() -> None:
    candidate = make_candidate(include_skills=False, include_certification=False)
    candidate.experience[0].description = "Led stakeholder workshops and delivery planning."
    parsed_jd = BasicJDParser().parse("Required: Terraform, Kubernetes")

    result = KeywordMatcher().match(candidate, parsed_jd)

    assert result.overall_match_pct == 0.0
    assert result.missing_required == ["Terraform", "Kubernetes"]


def test_keyword_matcher_is_case_insensitive_and_matches_experience_descriptions() -> None:
    candidate = make_candidate(include_skills=False)
    candidate.experience[0].description = "Built PYTHON services and SQL pipelines."
    parsed_jd = BasicJDParser().parse("Required: python, sql")

    result = KeywordMatcher().match(candidate, parsed_jd)

    assert result.overall_match_pct == 100.0
    assert any(
        match.cv_location and "experience" in match.cv_location
        for match in result.skill_matches
    )


def test_jd_matching_stage_returns_none_without_jd_and_matches_when_provided() -> None:
    stage = JDMatchingStage()
    candidate = make_candidate()

    assert stage.process(candidate, None) is None

    result = stage.process(candidate, "Required: Python, SQL")

    assert result is not None
    assert result.overall_match_pct == 100.0


@pytest.mark.parametrize(
    ("file_format", "ocr_used", "image_only", "expected"),
    [
        (FileFormat.DOCX, False, False, 15),
        (FileFormat.PDF, False, False, 15),
        (FileFormat.TXT, False, False, 10),
        (FileFormat.PDF, True, False, 5),
        (FileFormat.IMAGE, False, True, 0),
    ],
)
def test_parseability_dimension_scores_file_formats(
    file_format: FileFormat, ocr_used: bool, image_only: bool, expected: int
) -> None:
    report = make_layout_report(file_format=file_format, ocr_used=ocr_used, image_only=image_only)

    dimension = build_parseability_dimension(report)

    file_format_score = next(item for item in dimension.sub_scores if item.name == "file_format")
    assert file_format_score.score == expected


def test_section_completeness_scores_contact_and_experience_requirements() -> None:
    full_dimension = build_section_completeness_dimension(make_candidate(), make_layout_report())
    no_email_dimension = build_section_completeness_dimension(
        make_candidate(email=None), make_layout_report()
    )
    no_experience_dimension = build_section_completeness_dimension(
        make_candidate(include_experience=False), make_layout_report(sections=[])
    )

    full_contact = next(item for item in full_dimension.sub_scores if item.name == "contact_info")
    missing_email = next(
        item for item in no_email_dimension.sub_scores if item.name == "contact_info"
    )
    missing_experience = next(
        item for item in no_experience_dimension.sub_scores if item.name == "experience"
    )

    assert full_contact.score == 8
    assert missing_email.score == 5
    assert missing_experience.score == 0


def test_keyword_alignment_dimension_scores_all_half_and_none() -> None:
    all_match = build_keyword_alignment_dimension(
        MatchResult(
            skill_matches=[
                SkillMatch(skill="Python", match_type="exact", cv_location="skills,experience"),
                SkillMatch(skill="SQL", match_type="exact", cv_location="skills,experience"),
            ],
            missing_required=[],
            overall_match_pct=100.0,
        )
    )
    half_match = build_keyword_alignment_dimension(
        MatchResult(
            skill_matches=[SkillMatch(skill="Python", match_type="exact", cv_location="skills")],
            missing_required=["SQL"],
            overall_match_pct=50.0,
        )
    )
    no_match = build_keyword_alignment_dimension(
        MatchResult(skill_matches=[], missing_required=["Python", "SQL"], overall_match_pct=0.0)
    )

    assert all_match.score == 25
    assert 11 <= half_match.score <= 13
    assert no_match.score == 0


def test_consistency_dimension_scores_consistent_vs_mixed_dates() -> None:
    consistent = build_consistency_dimension(
        make_layout_report(
            text="Jane Doe\nJan 2020 - Mar 2024\nFeb 2018 - Dec 2019",
            raw_text="Jane Doe\nJan 2020 - Mar 2024\nFeb 2018 - Dec 2019",
        ),
        make_candidate(),
    )
    mixed = build_consistency_dimension(
        make_layout_report(
            text="Jane Doe\nJan 2020 - Mar 2024\n01/02/2024 - 05/03/2025",
            raw_text="Jane Doe\nJan 2020 - Mar 2024\n01/02/2024 - 05/03/2025",
        ),
        make_candidate(),
    )

    consistent_dates = next(item for item in consistent.sub_scores if item.name == "date_formats")
    mixed_dates = next(item for item in mixed.sub_scores if item.name == "date_formats")

    assert consistent_dates.score == 4
    assert mixed_dates.score == 2


def test_hidden_text_penalty_is_minus_fifteen() -> None:
    report = make_layout_report(hidden_text=True)

    penalties = calculate_penalties(report)

    hidden = next(penalty for penalty in penalties if penalty.name == "hidden_text")
    assert hidden.points == -15
    assert sum(penalty.points for penalty in penalties) == -15


def test_multiple_penalties_are_capped_at_minus_fifteen() -> None:
    report = make_layout_report(
        hidden_text=True,
        multi_column=True,
        risks=[
            LayoutRisk(
                risk_type="keyword_stuffing",
                severity=SeverityLevel.CRITICAL,
                description="stuffed",
                penalty_points=-15,
            )
        ],
    )

    penalties = calculate_penalties(report)

    assert sum(penalty.points for penalty in penalties) == -15


def test_scoring_engine_floors_negative_totals_at_zero() -> None:
    engine = ScoringEngine()
    candidate = CandidateRecord()
    layout_report = make_layout_report(
        file_format=FileFormat.IMAGE,
        text="Scan",
        raw_text="Scan",
        image_only=True,
        hidden_text=True,
        multi_column=True,
        sections=[],
        size_bytes=6_000_000,
    )

    score_report = engine.score(ScoringInput(layout_report=layout_report, candidate=candidate))

    assert score_report.total_score == 0


def test_scoring_engine_rescales_standalone_mode_to_one_hundred() -> None:
    engine = ScoringEngine()
    score_report = engine.score(
        ScoringInput(layout_report=make_layout_report(), candidate=make_candidate())
    )

    assert score_report.mode is ScoringMode.STANDALONE
    assert score_report.total_score == 100


def test_scoring_engine_uses_full_score_mode_when_jd_match_is_present() -> None:
    engine = ScoringEngine()
    match_result = MatchResult(
        skill_matches=[
            SkillMatch(skill="Python", match_type="exact", cv_location="skills,experience"),
            SkillMatch(skill="SQL", match_type="exact", cv_location="skills,experience"),
        ],
        missing_required=[],
        overall_match_pct=100.0,
    )

    score_report = engine.score(
        ScoringInput(
            layout_report=make_layout_report(),
            candidate=make_candidate(),
            match_result=match_result,
        )
    )

    assert score_report.mode is ScoringMode.FULL_SCORE
    assert score_report.dimensions.keyword_alignment.score == 25
    assert score_report.total_score == 100


@pytest.mark.parametrize(
    ("score", "expected"),
    [
        (90, "Strong"),
        (89, "Usable"),
        (75, "Usable"),
        (74, "Moderate risk"),
        (60, "Moderate risk"),
        (59, "Likely issues"),
    ],
)
def test_score_interpretation_boundaries(score: int, expected: str) -> None:
    assert interpret_score(score) == expected


def test_binary_checks_pass_for_a_complete_ats_friendly_cv() -> None:
    checks = {
        check.name: check
        for check in build_binary_checks(make_layout_report(), make_candidate())
    }

    assert len(checks) == 15
    assert all(check.passed for check in checks.values())


def test_binary_checks_fail_for_an_unsafe_cv() -> None:
    layout_report = make_layout_report(
        file_format=FileFormat.IMAGE,
        text="Scan",
        raw_text="Scan",
        image_only=True,
        hidden_text=True,
        multi_column=True,
        sections=[],
        risks=[
            LayoutRisk(
                risk_type="creative_heading",
                severity=SeverityLevel.WARNING,
                description="creative",
                penalty_points=-4,
            )
        ],
        size_bytes=6_000_000,
    )
    checks = {
        check.name: check for check in build_binary_checks(layout_report, CandidateRecord())
    }

    assert len(checks) == 15
    assert checks["file format"].passed is False
    assert checks["text extractable"].passed is False
    assert checks["name detected"].passed is False
    assert checks["email detected"].passed is False
    assert checks["phone detected"].passed is False
    assert checks["location detected"].passed is False
    assert checks["work experience section"].passed is False
    assert checks["education section"].passed is False
    assert checks["skills section"].passed is False
    assert checks["dates present"].passed is False
    assert checks["no hidden text"].passed is False
    assert checks["no image-only content"].passed is False
    assert checks["single column"].passed is False
    assert checks["standard headings"].passed is False
    assert checks["file size"].passed is False


def test_report_generator_returns_structured_json_and_cv_recommendations() -> None:
    engine = ScoringEngine()
    match_result = MatchResult(
        skill_matches=[SkillMatch(skill="Python", match_type="exact", cv_location="skills")],
        missing_required=["SQL", "Docker"],
        overall_match_pct=33.33,
    )
    score_report = engine.score(
        ScoringInput(
            layout_report=make_layout_report(multi_column=True),
            candidate=make_candidate(email=None, include_skills=False),
            match_result=match_result,
        )
    )

    recommendations = ReportGenerator().generate_recommendations(score_report)
    payload = ReportGenerator().generate(score_report)

    assert recommendations
    assert any(
        "CV" in recommendation.message or "CV" in recommendation.fix_suggestion
        for recommendation in recommendations
    )
    assert "total_score" in payload
    assert "dimensions" in payload
    assert "binary_checks" in payload
    assert "recommendations" in payload


def test_keyword_alignment_contextual_placement_weighting() -> None:
    """Skills in experience sections score higher than skills-only or summary-only."""
    experience_match = build_keyword_alignment_dimension(
        MatchResult(
            skill_matches=[
                SkillMatch(
                    skill="Python", match_type="exact", cv_location="experience"
                ),
            ],
            missing_required=["SQL"],
            overall_match_pct=50.0,
        )
    )
    skills_match = build_keyword_alignment_dimension(
        MatchResult(
            skill_matches=[
                SkillMatch(
                    skill="Python", match_type="exact", cv_location="skills"
                ),
            ],
            missing_required=["SQL"],
            overall_match_pct=50.0,
        )
    )
    summary_match = build_keyword_alignment_dimension(
        MatchResult(
            skill_matches=[
                SkillMatch(
                    skill="Python", match_type="exact", cv_location="summary"
                ),
            ],
            missing_required=["SQL"],
            overall_match_pct=50.0,
        )
    )

    assert experience_match.score > skills_match.score
    assert skills_match.score > summary_match.score


def test_keyword_alignment_match_type_weighting() -> None:
    """Exact matches score highest, then synonym, fuzzy, semantic."""

    def score_with_type(match_type: str) -> int:
        return build_keyword_alignment_dimension(
            MatchResult(
                skill_matches=[
                    SkillMatch(
                        skill="Python",
                        match_type=match_type,
                        cv_location="skills",
                    ),
                ],
                missing_required=[],
                overall_match_pct=100.0,
            )
        ).score

    exact = score_with_type("exact")
    synonym = score_with_type("synonym")
    fuzzy = score_with_type("fuzzy")
    semantic = score_with_type("semantic")

    assert exact > synonym > fuzzy > semantic


def test_gap_analysis_identifies_all_gap_types() -> None:
    match_result = MatchResult(
        skill_matches=[
            SkillMatch(
                skill="Python", match_type="exact", cv_location="skills"
            ),
            SkillMatch(
                skill="FastAPI",
                match_type="fuzzy",
                confidence=0.85,
                cv_location="experience",
            ),
            SkillMatch(
                skill="Cloud Computing",
                match_type="semantic",
                confidence=0.72,
                cv_location="skills",
            ),
        ],
        missing_required=["Docker"],
        missing_preferred=["Kubernetes"],
        overall_match_pct=60.0,
    )
    candidate = make_candidate()

    generator = ReportGenerator()
    gaps = generator.build_gap_analysis(match_result, candidate)

    gap_types = {g.gap_type for g in gaps}
    assert "missing_required" in gap_types
    assert "missing_preferred" in gap_types
    assert "partial_match" in gap_types
    assert "semantic_only" in gap_types

    missing_req = [g for g in gaps if g.gap_type == "missing_required"]
    assert len(missing_req) == 1
    assert missing_req[0].skill == "Docker"

    missing_pref = [g for g in gaps if g.gap_type == "missing_preferred"]
    assert len(missing_pref) == 1
    assert missing_pref[0].skill == "Kubernetes"

    fuzzy_gaps = [g for g in gaps if g.gap_type == "partial_match"]
    assert len(fuzzy_gaps) == 1
    assert fuzzy_gaps[0].skill == "FastAPI"

    semantic_gaps = [g for g in gaps if g.gap_type == "semantic_only"]
    assert len(semantic_gaps) == 1
    assert semantic_gaps[0].skill == "Cloud Computing"


def test_score_comparison_between_standalone_and_full_modes() -> None:
    engine = ScoringEngine()
    match_result = MatchResult(
        skill_matches=[
            SkillMatch(
                skill="Python",
                match_type="exact",
                cv_location="skills,experience",
            ),
        ],
        missing_required=["Docker", "Kubernetes"],
        overall_match_pct=33.33,
    )

    score_report = engine.score(
        ScoringInput(
            layout_report=make_layout_report(),
            candidate=make_candidate(),
            match_result=match_result,
        )
    )

    assert score_report.mode is ScoringMode.FULL_SCORE
    assert score_report.score_comparison
    assert "standalone_total" in score_report.score_comparison
    assert "full_total" in score_report.score_comparison
    assert "score_delta" in score_report.score_comparison
    assert "dimensions" in score_report.score_comparison
    assert (
        score_report.score_comparison["standalone_total"]
        != score_report.score_comparison["full_total"]
    )
    assert score_report.score_comparison["standalone_total"] == 100


def test_gap_suggestions_are_actionable_and_uk_appropriate() -> None:
    match_result = MatchResult(
        skill_matches=[
            SkillMatch(
                skill="Azure DevOps",
                match_type="semantic",
                confidence=0.71,
                cv_location="skills",
            ),
        ],
        missing_required=["Terraform"],
        missing_preferred=[],
        overall_match_pct=50.0,
    )

    generator = ReportGenerator()
    gaps = generator.build_gap_analysis(match_result, make_candidate())

    for gap in gaps:
        assert gap.suggestion
        assert "resume" not in gap.suggestion.lower()

    missing = next(g for g in gaps if g.gap_type == "missing_required")
    assert "skills section" in missing.suggestion.lower()

    semantic = next(g for g in gaps if g.gap_type == "semantic_only")
    assert "exact keyword" in semantic.suggestion.lower()
