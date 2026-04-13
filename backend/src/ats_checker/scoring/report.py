from __future__ import annotations

from collections.abc import Iterable
from typing import Any

from ats_checker.core.models import (
    BinaryCheck,
    CandidateRecord,
    GapItem,
    LayoutReport,
    MatchResult,
    Recommendation,
    ScoreReport,
    SeverityLevel,
)


def interpret_score(score: int) -> str:
    if score >= 90:
        return "Strong"
    if score >= 75:
        return "Usable"
    if score >= 60:
        return "Moderate risk"
    return "Likely issues"


def build_binary_checks(
    layout_report: LayoutReport, candidate: CandidateRecord
) -> list[BinaryCheck]:
    parse_result = layout_report.parse_result
    text = parse_result.reading_order_text or parse_result.raw_text
    top_window = "\n".join(text.splitlines()[:20]).lower()
    section_names = {section.canonical_name for section in layout_report.sections}
    file_size = int(parse_result.metadata.get("size_bytes", 0))
    file_format_pass = (
        parse_result.format.value in {"pdf", "docx", "txt", "rtf"}
        and not layout_report.image_only_pages
    )
    text_extractable = len(text.strip()) > 50
    name_detected = bool(candidate.contact.name) and (
        candidate.contact.name.lower()
        in top_window
        if top_window and candidate.contact.name
        else True
    )
    dates_present = any(entry.start or entry.end for entry in candidate.experience) or any(
        char.isdigit() for char in parse_result.raw_text
    )
    standard_headings = bool(layout_report.sections) and not any(
        risk.risk_type == "creative_heading" for risk in layout_report.risks
    )
    file_size_pass = file_size == 0 or file_size < 5_000_000
    file_size_severity = SeverityLevel.WARNING if file_size <= 5_000_000 else SeverityLevel.CRITICAL

    return [
        BinaryCheck(
            name="file format",
            passed=file_format_pass,
            severity=SeverityLevel.CRITICAL,
            message=(
                "Accepted ATS-friendly file format detected."
                if file_format_pass
                else "Use DOCX or a text-based PDF rather than an image-only file."
            ),
        ),
        BinaryCheck(
            name="text extractable",
            passed=text_extractable,
            severity=SeverityLevel.CRITICAL,
            message=(
                "Text was extracted successfully from the upload."
                if text_extractable
                else "Very little extractable text was found in the CV."
            ),
        ),
        BinaryCheck(
            name="name detected",
            passed=name_detected,
            severity=SeverityLevel.CRITICAL,
            message="Candidate name is clearly visible near the top of the CV."
            if name_detected
            else "Add your full name at the top of the CV.",
        ),
        BinaryCheck(
            name="email detected",
            passed=bool(candidate.contact.email),
            severity=SeverityLevel.CRITICAL,
            message="Email address present."
            if candidate.contact.email
            else "Email address missing.",
        ),
        BinaryCheck(
            name="phone detected",
            passed=bool(candidate.contact.phone),
            severity=SeverityLevel.WARNING,
            message="Phone number present."
            if candidate.contact.phone
            else "Phone number missing.",
        ),
        BinaryCheck(
            name="location detected",
            passed=bool(candidate.contact.location),
            severity=SeverityLevel.INFO,
            message="Location present."
            if candidate.contact.location
            else "Location not detected.",
        ),
        BinaryCheck(
            name="work experience section",
            passed=bool(candidate.experience or "experience" in section_names),
            severity=SeverityLevel.CRITICAL,
            message=(
                "Experience entries detected"
                if candidate.experience or "experience" in section_names
                else "No work experience entries detected"
            ),
        ),
        BinaryCheck(
            name="education section",
            passed=bool(candidate.education or "education" in section_names),
            severity=SeverityLevel.WARNING,
            message="Education entries detected"
            if candidate.education or "education" in section_names
            else "Education entries missing",
        ),
        BinaryCheck(
            name="skills section",
            passed=bool(
                candidate.skills
                or "skills" in section_names
                or any(entry.skills for entry in candidate.experience)
            ),
            severity=SeverityLevel.WARNING,
            message="Skill data detected"
            if (
                candidate.skills
                or "skills" in section_names
                or any(entry.skills for entry in candidate.experience)
            )
            else "No skills found",
        ),
        BinaryCheck(
            name="dates present",
            passed=dates_present,
            severity=SeverityLevel.CRITICAL,
            message="Date-like content detected" if dates_present else "Employment dates missing",
        ),
        BinaryCheck(
            name="no hidden text",
            passed=not layout_report.hidden_text_detected,
            severity=SeverityLevel.CRITICAL,
            message="No hidden text detected"
            if not layout_report.hidden_text_detected
            else "Hidden text or keyword stuffing detected",
        ),
        BinaryCheck(
            name="no image-only content",
            passed=not layout_report.image_only_pages,
            severity=SeverityLevel.CRITICAL,
            message="No image-only pages detected"
            if not layout_report.image_only_pages
            else "Image-only content detected",
        ),
        BinaryCheck(
            name="single column",
            passed=not layout_report.multi_column,
            severity=SeverityLevel.WARNING,
            message=(
                "Single-column layout detected"
                if not layout_report.multi_column
                else "Multi-column layout detected"
            ),
        ),
        BinaryCheck(
            name="standard headings",
            passed=standard_headings,
            severity=SeverityLevel.INFO,
            message="Recognised headings detected"
            if standard_headings
            else "Use standard headings such as Work Experience and Key Skills",
        ),
        BinaryCheck(
            name="file size",
            passed=file_size_pass,
            severity=file_size_severity,
            message=(
                "File within size guidance."
                if file_size_pass
                else "File exceeds the recommended 5 MB limit."
            ),
        ),
    ]


def build_recommendations(
    layout_report: LayoutReport,
    candidate: CandidateRecord,
    match_result: MatchResult | None,
) -> list[Recommendation]:
    from ats_checker.core.models import ScoringMode
    from ats_checker.scoring.dimensions import build_dimension_breakdown

    report = ScoreReport(
        mode=ScoringMode.FULL_SCORE if match_result is not None else ScoringMode.STANDALONE,
        dimensions=build_dimension_breakdown(layout_report, candidate, match_result),
        binary_checks=build_binary_checks(layout_report, candidate),
        recommendations=[],
        penalties=[],
    )
    if match_result and match_result.missing_required:
        report.binary_checks.append(
            BinaryCheck(
                name="keyword alignment",
                passed=False,
                severity=SeverityLevel.WARNING,
                message="Some required JD skills are not evidenced in the CV.",
            )
        )
    return ReportGenerator().generate_recommendations(report)


class ReportGenerator:
    """Create structured JSON reports and actionable CV recommendations."""

    _CHECK_RECOMMENDATIONS: dict[str, tuple[str, str, str]] = {
        "file format": (
            "format",
            "Save the CV as a DOCX or text-based PDF.",
            "Export directly from Word or Google Docs and avoid image-only scans.",
        ),
        "text extractable": (
            "format",
            "Make sure the CV text is selectable and searchable.",
            "Re-export the document or replace scanned pages with real text.",
        ),
        "name detected": (
            "contact",
            "Add your full name prominently at the top of the CV.",
            "Place it above your contact details in a larger, plain font.",
        ),
        "email detected": (
            "contact",
            "Add a professional email address to the CV header.",
            "Keep it near your name and phone number for easy ATS parsing.",
        ),
        "phone detected": (
            "contact",
            "Include a current phone number.",
            "Use a simple UK or international format without images or icons.",
        ),
        "location detected": (
            "contact",
            "Add your town or city and country.",
            "A simple location line is enough; a full postal address is not required.",
        ),
        "work experience section": (
            "experience",
            "Add a clear Work Experience section.",
            "List roles in reverse chronological order with dates and achievements.",
        ),
        "education section": (
            "education",
            "Include an Education or Qualifications section.",
            "List your most relevant qualification first with institution and year.",
        ),
        "skills section": (
            "skills",
            "Add a Key Skills section aligned to the job advert.",
            "Use honest, relevant keywords that also appear in your experience bullets.",
        ),
        "dates present": (
            "consistency",
            "Include dates for each role and qualification.",
            "Use a consistent format such as 'Jan 2022 – Mar 2024'.",
        ),
        "no hidden text": (
            "format",
            "Remove hidden text and keyword stuffing from the CV.",
            "Keep all content visible, natural, and supported by real experience.",
        ),
        "no image-only content": (
            "format",
            "Avoid image-only pages.",
            "Use a text-based PDF or DOCX so ATS software can read the content properly.",
        ),
        "single column": (
            "layout",
            "Switch to a single-column layout.",
            "Avoid sidebars, text boxes, and complex columns where possible.",
        ),
        "standard headings": (
            "layout",
            "Rename sections using standard CV headings.",
            "Use headings such as Personal Statement, Work Experience, Education, and Key Skills.",
        ),
        "file size": (
            "format",
            "Keep the CV file size manageable.",
            "Compress images and export a clean PDF or DOCX under 5 MB.",
        ),
        "keyword alignment": (
            "keyword_alignment",
            "Tailor the CV more closely to the job description.",
            "Reflect missing required skills where they genuinely match your background.",
        ),
    }

    def generate(self, score_report: ScoreReport) -> dict[str, Any]:
        recommendations = self.generate_recommendations(score_report)
        payload = score_report.model_dump(mode="json")
        payload["recommendations"] = [
            recommendation.model_dump(mode="json") for recommendation in recommendations
        ]
        return payload

    def generate_recommendations(self, score_report: ScoreReport) -> list[Recommendation]:
        recommendations: list[Recommendation] = []
        seen: set[tuple[str, str]] = set()

        for check in score_report.binary_checks:
            if check.passed:
                continue
            template = self._CHECK_RECOMMENDATIONS.get(check.name)
            if template is None:
                continue
            category, message, fix = template
            key = (category, message)
            if key in seen:
                continue
            seen.add(key)
            recommendations.append(
                Recommendation(
                    category=category,
                    severity=check.severity,
                    message=message,
                    fix_suggestion=fix,
                )
            )

        for dimension_name, recommendation in self._dimension_recommendations(score_report):
            key = (dimension_name, recommendation.message)
            if key in seen:
                continue
            seen.add(key)
            recommendations.append(recommendation)

        if not recommendations:
            recommendations.append(
                Recommendation(
                    category="general",
                    severity=SeverityLevel.INFO,
                    message="Your CV looks broadly ATS-friendly.",
                    fix_suggestion=(
                        "Keep tailoring it to each role using clear, evidence-based wording."
                    ),
                )
            )

        severity_order = {
            SeverityLevel.CRITICAL: 0,
            SeverityLevel.WARNING: 1,
            SeverityLevel.INFO: 2,
        }
        recommendations.sort(key=lambda item: (severity_order[item.severity], item.category))
        return recommendations

    def _dimension_recommendations(
        self, score_report: ScoreReport
    ) -> Iterable[tuple[str, Recommendation]]:
        dimensions = score_report.dimensions
        if dimensions.parseability.score <= 24:
            yield (
                "parseability",
                Recommendation(
                    category="layout",
                    severity=SeverityLevel.WARNING,
                    message="Simplify the CV layout to improve ATS parsing reliability.",
                    fix_suggestion=(
                        "Avoid tables, heavy graphics, and header/footer contact details."
                    ),
                ),
            )
        if dimensions.section_completeness.score <= 15:
            yield (
                "section_completeness",
                Recommendation(
                    category="content",
                    severity=SeverityLevel.WARNING,
                    message="Add any missing core CV sections.",
                    fix_suggestion=(
                        "Make sure contact details, experience, education, and key skills "
                        "are all clear."
                    ),
                ),
            )
        if (
            score_report.mode.value == "full_score"
            and dimensions.keyword_alignment.score <= 15
        ):
            yield (
                "keyword_alignment",
                Recommendation(
                    category="keyword_alignment",
                    severity=SeverityLevel.WARNING,
                    message="The CV could be better aligned to the job description.",
                    fix_suggestion=(
                        "Use the JD wording where accurate, especially for required skills "
                        "and tools."
                    ),
                ),
            )
        if dimensions.consistency.score <= 5:
            yield (
                "consistency",
                Recommendation(
                    category="consistency",
                    severity=SeverityLevel.INFO,
                    message="Use a more consistent structure across dates and role entries.",
                    fix_suggestion=(
                        "Keep date formats, job titles, employers, and bullet style "
                        "consistent throughout."
                    ),
                ),
            )

    def build_gap_analysis(
        self,
        match_result: MatchResult,
        candidate: CandidateRecord,
    ) -> list[GapItem]:
        gaps: list[GapItem] = []
        for skill in match_result.missing_required:
            gaps.append(
                GapItem(
                    category="required",
                    skill=skill,
                    gap_type="missing_required",
                    suggestion=(
                        f"Add '{skill}' to your skills section "
                        f"if you have this experience."
                    ),
                    match_confidence=0.0,
                )
            )
        for skill in match_result.missing_preferred:
            gaps.append(
                GapItem(
                    category="preferred",
                    skill=skill,
                    gap_type="missing_preferred",
                    suggestion=(
                        f"Consider adding '{skill}' if you have relevant "
                        f"experience \u2014 it is listed as desirable."
                    ),
                    match_confidence=0.0,
                )
            )
        for sm in match_result.skill_matches:
            category = (
                "preferred" if sm.jd_requirement == "preferred" else "required"
            )
            if sm.match_type == "fuzzy":
                gaps.append(
                    GapItem(
                        category=category,
                        skill=sm.skill,
                        gap_type="partial_match",
                        suggestion=(
                            f"Your CV shows a close match for '{sm.skill}' "
                            f"\u2014 consider also explicitly listing this "
                            f"exact term for ATS clarity."
                        ),
                        match_confidence=sm.confidence,
                    )
                )
            elif sm.match_type == "semantic":
                gaps.append(
                    GapItem(
                        category=category,
                        skill=sm.skill,
                        gap_type="semantic_only",
                        suggestion=(
                            f"Your CV mentions content semantically related "
                            f"to '{sm.skill}' \u2014 consider adding the exact "
                            f"keyword."
                        ),
                        match_confidence=sm.confidence,
                    )
                )
        return gaps

    def build_score_comparison(
        self,
        standalone: ScoreReport,
        full: ScoreReport,
    ) -> dict[str, Any]:
        return {
            "standalone_total": standalone.total_score,
            "full_total": full.total_score,
            "standalone_band": standalone.interpretation_band,
            "full_band": full.interpretation_band,
            "keyword_alignment_impact": full.dimensions.keyword_alignment.score,
            "score_delta": full.total_score - standalone.total_score,
            "dimensions": {
                "parseability": {
                    "standalone": standalone.dimensions.parseability.score,
                    "full": full.dimensions.parseability.score,
                },
                "section_completeness": {
                    "standalone": standalone.dimensions.section_completeness.score,
                    "full": full.dimensions.section_completeness.score,
                },
                "keyword_alignment": {
                    "standalone": standalone.dimensions.keyword_alignment.score,
                    "full": full.dimensions.keyword_alignment.score,
                },
                "consistency": {
                    "standalone": standalone.dimensions.consistency.score,
                    "full": full.dimensions.consistency.score,
                },
            },
        }
