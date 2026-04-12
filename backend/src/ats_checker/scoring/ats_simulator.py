from __future__ import annotations

from dataclasses import dataclass
from typing import Any

from ats_checker.core.models import ScoringInput, ScoringMode
from ats_checker.scoring.ats_profiles import ATSProfile, ATSProfileRegistry
from ats_checker.scoring.engine import ScoringEngine
from ats_checker.scoring.report import interpret_score


@dataclass
class ATSVendorResult:
    vendor_id: str
    vendor_name: str
    adjusted_score: int
    interpretation: str
    key_issues: list[str]
    recommendations: list[str]


@dataclass
class ATSSimulationReport:
    vendor_results: list[ATSVendorResult]
    best_score: ATSVendorResult
    worst_score: ATSVendorResult
    average_score: float
    universal_issues: list[str]
    summary: str


class ATSSimulator:
    def __init__(self, scoring_engine: ScoringEngine, registry: ATSProfileRegistry) -> None:
        self.scoring_engine = scoring_engine
        self.registry = registry

    def simulate(
        self, scoring_input: ScoringInput, vendor_ids: list[str] | None = None
    ) -> ATSSimulationReport:
        if vendor_ids is None or len(vendor_ids) == 0:
            profiles = self.registry.list_profiles()
        else:
            profiles = []
            for v_id in vendor_ids:
                profile = self.registry.get(v_id)
                if profile:
                    profiles.append(profile)

        if not profiles:
            return ATSSimulationReport(
                vendor_results=[],
                best_score=None,  # type: ignore
                worst_score=None,  # type: ignore
                average_score=0.0,
                universal_issues=[],
                summary="No ATS profiles found for simulation.",
            )

        results = [self.simulate_single(scoring_input, p) for p in profiles]
        
        # Calculate best, worst, average
        best_result = max(results, key=lambda r: r.adjusted_score)
        worst_result = min(results, key=lambda r: r.adjusted_score)
        average_score = sum(r.adjusted_score for r in results) / len(results)

        # Find universal issues
        if results:
            issue_sets = [set(r.key_issues) for r in results if r.key_issues]
            if issue_sets:
                universal = set.intersection(*issue_sets)
                universal_issues = list(universal)
            else:
                universal_issues = []
        else:
            universal_issues = []

        summary = f"ATSSimulation across {len(results)} vendors shows scores ranging from {worst_result.adjusted_score} to {best_result.adjusted_score}."

        return ATSSimulationReport(
            vendor_results=results,
            best_score=best_result,
            worst_score=worst_result,
            average_score=average_score,
            universal_issues=universal_issues,
            summary=summary,
        )

    def simulate_single(
        self, scoring_input: ScoringInput, profile: ATSProfile
    ) -> ATSVendorResult:
        base_report = self.scoring_engine.score(scoring_input)

        # Start calculating adjusted dimension scores
        dims = base_report.dimensions
        
        parseability_adj = dims.parseability.score * profile.parseability_weight
        section_adj = dims.section_completeness.score * profile.section_weight
        consistency_adj = dims.consistency.score * profile.consistency_weight
        
        # Keyword match adjustments
        keyword_adj = dims.keyword_alignment.score * profile.keyword_weight
        if profile.exact_match_only:
            # Reduce keyword score if exact match only (penalty to simulate lower fuzzy match scores)
            # In a real scenario we'd re-run the matcher, but for simulation we apply a penalty factor
            keyword_adj *= 0.7 
            
        mode = base_report.mode
        if mode is ScoringMode.FULL_SCORE:
            total_raw_max = (
                40 * profile.parseability_weight
                + 25 * profile.section_weight
                + 10 * profile.consistency_weight
                + 25 * profile.keyword_weight
            )
            total_adjusted_dim = parseability_adj + section_adj + consistency_adj + keyword_adj
            normalized_dim_score = (
                (total_adjusted_dim / total_raw_max) * 100 if total_raw_max else 0
            )
        else:
            total_raw_max = (
                40 * profile.parseability_weight
                + 25 * profile.section_weight
                + 10 * profile.consistency_weight
            )
            total_adjusted_dim = parseability_adj + section_adj + consistency_adj
            normalized_dim_score = (
                (total_adjusted_dim / total_raw_max) * 100 if total_raw_max else 0
            )

        # Adjust penalties
        penalty_points = 0
        issues = []
        recommendations = []
        
        # Evaluate layout penalties against profile sensitivities
        if scoring_input.layout_report.multi_column:
            points = -5 * profile.multi_column_penalty
            if not profile.handles_columns:
                points -= 10
            penalty_points += points
            if points < -5:
                issues.append(f"Multi-column layout is severely penalized by {profile.vendor_name}")
                recommendations.append("Convert to a single-column layout for this ATS.")

        if scoring_input.layout_report.has_tables:
            points = -5 * profile.table_penalty
            if not profile.handles_tables:
                points -= 10
            penalty_points += points
            if points < -5:
                issues.append(f"Tables are not well supported by {profile.vendor_name}")
                recommendations.append("Remove tables and use standard tabs/spaces for layout.")
                
        if scoring_input.layout_report.has_headers_footers:
            points = -5 * profile.header_footer_penalty
            if not profile.handles_headers:
                points -= 5
            penalty_points += points
            if points < -5:
                issues.append("Headers/footers might not be parsed")
                recommendations.append("Move header/footer content into the main body.")

        # Apply base penalties with no specific multipliers
        for p in base_report.penalties:
            if p.name == "complex_layout" and scoring_input.layout_report.has_tables:
                continue  # Already handled above
            if p.name == "complex_layout" and scoring_input.layout_report.multi_column:
                continue  # Already handled above
            if p.name == "headers_footers" and scoring_input.layout_report.has_headers_footers:
                continue  # Already handled above
            # Other penalties like hidden text, graphics, creative headings
            if "Creative" in p.name:
                points = p.points * profile.creative_heading_penalty
                penalty_points += points
            else:
                penalty_points += p.points

        if profile.exact_match_only and mode is ScoringMode.FULL_SCORE:
            issues.append(f"{profile.vendor_name} relies on exact keyword matches")
            recommendations.append("Ensure you use the exact wording and acronyms from the Job Description.")

        final_score = int(max(0, min(100, normalized_dim_score + penalty_points)))
        
        # Make sure we pull any big issues from the base report if we don't have many
        if len(issues) < 3:
            for p in base_report.penalties:
                if len(issues) >= 3:
                    break
                if p.reason not in issues:
                    issues.append(p.reason)
                    
        # Add basic recommendations
        for rec in base_report.recommendations:
            if len(recommendations) >= 3:
                break
            if rec.fix_suggestion not in recommendations:
                recommendations.append(rec.fix_suggestion)

        return ATSVendorResult(
            vendor_id=profile.vendor_id,
            vendor_name=profile.vendor_name,
            adjusted_score=final_score,
            interpretation=interpret_score(final_score),
            key_issues=issues[:3],
            recommendations=recommendations[:3],
        )
