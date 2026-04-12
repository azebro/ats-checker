from __future__ import annotations

from ats_checker.core.models import (
    DimensionBreakdown,
    DimensionScore,
    ScoreReport,
    ScoringInput,
    ScoringMode,
)
from ats_checker.scoring.dimensions import build_dimension_breakdown
from ats_checker.scoring.penalties import calculate_penalties
from ats_checker.scoring.report import ReportGenerator, build_binary_checks, interpret_score


class ScoringEngine:
    """Phase 1 scoring engine implementing the documented weighted dimensions."""

    def __init__(self) -> None:
        self.report_generator = ReportGenerator()

    def score(self, scoring_input: ScoringInput) -> ScoreReport:
        dimensions = build_dimension_breakdown(
            scoring_input.layout_report,
            scoring_input.candidate,
            scoring_input.match_result,
        )
        penalties = calculate_penalties(scoring_input.layout_report)
        penalty_total = sum(item.points for item in penalties)
        mode = (
            ScoringMode.FULL_SCORE
            if scoring_input.match_result is not None
            else ScoringMode.STANDALONE
        )
        if mode is ScoringMode.FULL_SCORE:
            base_score = (
                dimensions.parseability.score
                + dimensions.section_completeness.score
                + dimensions.keyword_alignment.score
                + dimensions.consistency.score
            )
        else:
            standalone_base = (
                dimensions.parseability.score
                + dimensions.section_completeness.score
                + dimensions.consistency.score
            )
            base_score = round((standalone_base / 75) * 100)
        total_score = max(0, min(100, base_score + penalty_total))
        score_report = ScoreReport(
            total_score=total_score,
            mode=mode,
            dimensions=dimensions,
            penalties=penalties,
            binary_checks=build_binary_checks(scoring_input.layout_report, scoring_input.candidate),
            interpretation_band=interpret_score(total_score),
        )
        score_report.recommendations = self.report_generator.generate_recommendations(score_report)

        if mode is ScoringMode.FULL_SCORE and scoring_input.match_result is not None:
            score_report.gap_analysis = self.report_generator.build_gap_analysis(
                scoring_input.match_result, scoring_input.candidate
            )
            standalone_base = (
                dimensions.parseability.score
                + dimensions.section_completeness.score
                + dimensions.consistency.score
            )
            standalone_total = max(
                0, min(100, round((standalone_base / 75) * 100) + penalty_total)
            )
            standalone_report = ScoreReport(
                total_score=standalone_total,
                mode=ScoringMode.STANDALONE,
                dimensions=DimensionBreakdown(
                    parseability=dimensions.parseability,
                    section_completeness=dimensions.section_completeness,
                    keyword_alignment=DimensionScore.empty("keyword_alignment", 25),
                    consistency=dimensions.consistency,
                ),
                penalties=penalties,
                interpretation_band=interpret_score(standalone_total),
            )
            score_report.score_comparison = (
                self.report_generator.build_score_comparison(
                    standalone_report, score_report
                )
            )

        return score_report


ScoreEngine = ScoringEngine
