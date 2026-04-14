from __future__ import annotations

import pytest

from ats_checker.core.models import (
    CandidateRecord,
    ContactInfo,
    EducationEntry,
    ExperienceSummary,
    FileFormat,
    LayoutReport,
    MatchResult,
    ParseResult,
    ScoringInput,
    Section,
    Skill,
    WorkEntry,
)
from ats_checker.scoring.ats_profiles import ATSProfile, ATSProfileRegistry
from ats_checker.scoring.ats_simulator import ATSSimulator, ATSVendorResult
from ats_checker.scoring.engine import ScoringEngine

pytestmark = pytest.mark.unit


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------


def _make_candidate() -> CandidateRecord:
    return CandidateRecord(
        contact=ContactInfo(name="Jane Doe", email="j@example.com", phone="+44 7700 900123"),
        summary="Engineer with Python experience.",
        experience=[
            WorkEntry(
                title="Engineer",
                company="Co",
                start="Jan 2020",
                end="Dec 2023",
                description="Built things.",
                skills=["Python"],
            )
        ],
        education=[
            EducationEntry(
                degree_type="BSc",
                field="CS",
                institution="Uni",
                graduation_date="2019",
            )
        ],
        skills=[Skill(name="Python"), Skill(name="SQL")],
        total_experience=ExperienceSummary(years=4, months=0),
    )


def _make_layout_report(
    *,
    multi_column: bool = False,
    has_tables: bool = False,
    has_headers_footers: bool = False,
) -> LayoutReport:
    text = "\n".join(
        [
            "Jane Doe",
            "London, UK",
            "j@example.com | +44 7700 900123",
            "",
            "Personal Statement",
            "Engineer with Python experience.",
            "",
            "Work Experience",
            "Engineer, Co, Jan 2020 - Dec 2023",
            "Built things with Python, SQL, Azure " * 5,
            "",
            "Education",
            "BSc CS, Uni, 2019",
            "",
            "Key Skills",
            "Python, SQL, Azure",
        ]
    )
    return LayoutReport(
        parse_result=ParseResult(
            raw_text=text,
            reading_order_text=text,
            format=FileFormat.DOCX,
            metadata={"size_bytes": 120_000},
        ),
        multi_column=multi_column,
        has_tables=has_tables,
        has_headers_footers=has_headers_footers,
        sections=[
            Section(heading="Personal Statement", canonical_name="summary", text="Summary"),
            Section(heading="Work Experience", canonical_name="experience", text="Experience"),
            Section(heading="Education", canonical_name="education", text="Education"),
            Section(heading="Key Skills", canonical_name="skills", text="Skills"),
        ],
        risks=[],
    )


def _make_scoring_input(
    *,
    multi_column: bool = False,
    has_tables: bool = False,
    has_headers_footers: bool = False,
    match_result: MatchResult | None = None,
) -> ScoringInput:
    return ScoringInput(
        layout_report=_make_layout_report(
            multi_column=multi_column,
            has_tables=has_tables,
            has_headers_footers=has_headers_footers,
        ),
        candidate=_make_candidate(),
        match_result=match_result,
    )


def _make_profile(
    *,
    vendor_id: str = "test_ats",
    vendor_name: str = "Test ATS",
    exact_match_only: bool = False,
    handles_columns: bool = True,
    handles_tables: bool = True,
    handles_headers: bool = True,
    multi_column_penalty: float = 1.0,
    table_penalty: float = 1.0,
    header_footer_penalty: float = 1.0,
    creative_heading_penalty: float = 1.0,
) -> ATSProfile:
    return ATSProfile(
        vendor_id=vendor_id,
        vendor_name=vendor_name,
        description="Test profile",
        exact_match_only=exact_match_only,
        handles_columns=handles_columns,
        handles_tables=handles_tables,
        handles_headers=handles_headers,
        multi_column_penalty=multi_column_penalty,
        table_penalty=table_penalty,
        header_footer_penalty=header_footer_penalty,
        creative_heading_penalty=creative_heading_penalty,
    )


# ---------------------------------------------------------------------------
# ATSSimulator.simulate_single
# ---------------------------------------------------------------------------


class TestSimulateSingle:
    def test_basic_standalone(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()
        profile = _make_profile()

        result = simulator.simulate_single(si, profile)

        assert isinstance(result, ATSVendorResult)
        assert result.vendor_id == "test_ats"
        assert 0 <= result.adjusted_score <= 100
        assert result.interpretation in {"Strong", "Usable", "Moderate risk", "Likely issues"}

    def test_multi_column_penalty_without_column_support(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input(multi_column=True)
        profile = _make_profile(handles_columns=False, multi_column_penalty=2.0)

        result = simulator.simulate_single(si, profile)

        assert "Multi-column" in " ".join(result.key_issues)

    def test_table_penalty_without_table_support(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input(has_tables=True)
        profile = _make_profile(handles_tables=False, table_penalty=2.0)

        result = simulator.simulate_single(si, profile)

        assert any("table" in iss.lower() or "Table" in iss for iss in result.key_issues)

    def test_header_footer_penalty_without_header_support(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input(has_headers_footers=True)
        profile = _make_profile(handles_headers=False, header_footer_penalty=2.0)

        result = simulator.simulate_single(si, profile)

        assert any("header" in iss.lower() or "Header" in iss for iss in result.key_issues)

    def test_exact_match_only_with_jd_match(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        match_result = MatchResult(
            overall_match_pct=70.0,
            skill_matches=[],
            missing_required=[],
            missing_preferred=[],
            experience_match_score=1.0,
            education_match_score=1.0,
        )
        si = _make_scoring_input(match_result=match_result)
        profile = _make_profile(exact_match_only=True)

        result = simulator.simulate_single(si, profile)

        assert any("exact" in iss.lower() for iss in result.key_issues)


# ---------------------------------------------------------------------------
# ATSSimulator.simulate (multi-vendor)
# ---------------------------------------------------------------------------


class TestSimulate:
    def test_no_profiles_returns_empty_report(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        # Clear all default profiles
        registry._profiles.clear()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()

        report = simulator.simulate(si)

        assert report.vendor_results == []
        assert report.average_score == 0.0
        assert "No ATS profiles" in report.summary

    def test_simulate_all_defaults(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()

        report = simulator.simulate(si)

        assert len(report.vendor_results) == len(registry._profiles)
        assert report.best_score.adjusted_score >= report.worst_score.adjusted_score
        assert report.average_score > 0

    def test_simulate_specific_vendor_ids(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()

        report = simulator.simulate(si, vendor_ids=["workday", "greenhouse"])

        assert len(report.vendor_results) == 2
        vendor_ids = {r.vendor_id for r in report.vendor_results}
        assert vendor_ids == {"workday", "greenhouse"}

    def test_simulate_unknown_vendor_ids_skipped(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()

        report = simulator.simulate(si, vendor_ids=["nonexistent"])

        assert report.vendor_results == []
        assert "No ATS profiles" in report.summary

    def test_simulate_empty_vendor_ids_uses_all(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()

        report = simulator.simulate(si, vendor_ids=[])

        assert len(report.vendor_results) == len(registry._profiles)

    def test_universal_issues_found(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        # Use multi-column to trigger issues across strict vendors
        si = _make_scoring_input(multi_column=True)

        report = simulator.simulate(si, vendor_ids=["workday", "taleo"])

        assert isinstance(report.universal_issues, list)

    def test_summary_contains_score_range(self) -> None:
        engine = ScoringEngine()
        registry = ATSProfileRegistry()
        simulator = ATSSimulator(engine, registry)
        si = _make_scoring_input()

        report = simulator.simulate(si, vendor_ids=["workday", "greenhouse"])

        assert "ATSSimulation" in report.summary
