from __future__ import annotations

import re

from ats_checker.core.models import (
    CandidateRecord,
    DimensionBreakdown,
    DimensionScore,
    FileFormat,
    LayoutReport,
    MatchResult,
    SkillMatch,
    SubScore,
)

_MONTH_YEAR_RE = re.compile(
    r"(?i)\b(?:jan(?:uary)?|feb(?:ruary)?|mar(?:ch)?|apr(?:il)?|may|jun(?:e)?|"
    r"jul(?:y)?|aug(?:ust)?|sep(?:t(?:ember)?)?|oct(?:ober)?|nov(?:ember)?|"
    r"dec(?:ember)?)\s+\d{4}\b"
)
_NUMERIC_DATE_RE = re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b|\b\d{1,2}/\d{4}\b")
_ISO_DATE_RE = re.compile(r"\b\d{4}-\d{2}-\d{2}\b")
_YEAR_ONLY_RE = re.compile(r"\b(?:19|20)\d{2}\b")

_MATCH_TYPE_WEIGHTS: dict[str, float] = {
    "exact": 1.0,
    "synonym": 0.95,
    "fuzzy": 0.85,
    "semantic": 0.70,
}

_PLACEMENT_WEIGHTS: dict[str, float] = {
    "experience": 1.2,
    "skills": 1.0,
    "summary": 0.8,
}


def build_parseability_dimension(layout_report: LayoutReport) -> DimensionScore:
    parse_result = layout_report.parse_result
    file_format_score = _score_file_format(layout_report)
    text_score = _score_text_extraction(parse_result.reading_order_text or parse_result.raw_text)
    layout_score = max(
        0,
        10
        - (5 if layout_report.multi_column else 0)
        - (3 if layout_report.has_tables else 0)
        - (2 if layout_report.has_text_boxes else 0),
    )
    header_score = 0 if layout_report.has_headers_footers else 5
    sub_scores = [
        SubScore(
            name="file_format",
            score=file_format_score,
            max_score=15,
            details=f"Format: {parse_result.format.value}",
        ),
        SubScore(
            name="text_extraction",
            score=text_score,
            max_score=10,
            details="Scores usable extracted text volume for downstream ATS parsing.",
        ),
        SubScore(
            name="layout_simplicity",
            score=layout_score,
            max_score=10,
            details="Deducts for multi-column layouts, tables, and text boxes.",
        ),
        SubScore(
            name="header_footer_safety",
            score=header_score,
            max_score=5,
            details="Scores lower when contact details may sit in headers or footers.",
        ),
    ]
    return DimensionScore(
        name="parseability",
        score=min(sum(item.score for item in sub_scores), 40),
        max_score=40,
        sub_scores=sub_scores,
    )


def build_section_completeness_dimension(
    candidate: CandidateRecord, layout_report: LayoutReport | None = None
) -> DimensionScore:
    section_names = (
        {section.canonical_name for section in layout_report.sections} if layout_report else set()
    )

    contact_score = (
        (3 if candidate.contact.name else 0)
        + (3 if candidate.contact.email else 0)
        + (1 if candidate.contact.phone else 0)
        + (1 if candidate.contact.location else 0)
    )
    has_experience_section = "experience" in section_names or bool(candidate.experience)
    has_experience_dates = any(entry.start or entry.end for entry in candidate.experience)
    has_experience_descriptions = any(entry.description.strip() for entry in candidate.experience)
    experience_score = (
        (5 if has_experience_section else 0)
        + (3 if has_experience_dates else 0)
        + (2 if has_experience_descriptions else 0)
    )
    has_education_section = "education" in section_names or bool(candidate.education)
    education_score = (2 if has_education_section else 0) + (2 if candidate.education else 0)
    skills_score = (2 if "skills" in section_names or bool(candidate.skills) else 0) + (
        1 if candidate.certifications else 0
    )
    sub_scores = [
        SubScore(
            name="contact_info",
            score=contact_score,
            max_score=8,
            details="Name, email, phone, and location are each scored independently.",
        ),
        SubScore(
            name="experience",
            score=experience_score,
            max_score=10,
            details="Rewards a clear experience section, dated roles, and role descriptions.",
        ),
        SubScore(
            name="education",
            score=education_score,
            max_score=4,
            details="Rewards a distinct education section with at least one entry.",
        ),
        SubScore(
            name="skills_and_certs",
            score=skills_score,
            max_score=3,
            details="Rewards an explicit skills section and any certifications.",
        ),
    ]
    return DimensionScore(
        name="section_completeness",
        score=min(sum(item.score for item in sub_scores), 25),
        max_score=25,
        sub_scores=sub_scores,
    )


def build_keyword_alignment_dimension(match_result: MatchResult | None) -> DimensionScore:
    if match_result is None:
        return DimensionScore.empty("keyword_alignment", 25)

    required_matches: list[SkillMatch] = []
    preferred_matches: list[SkillMatch] = []
    for sm in match_result.skill_matches:
        if sm.jd_requirement == "preferred":
            preferred_matches.append(sm)
        else:
            required_matches.append(sm)

    total_required = len(required_matches) + len(match_result.missing_required)
    total_preferred = len(preferred_matches) + len(match_result.missing_preferred)
    has_preferred = total_preferred > 0

    required_max = 15 if has_preferred else 20
    preferred_max = 5 if has_preferred else 0

    required_score = _score_weighted_matches(required_matches, total_required, required_max)
    preferred_score = _score_weighted_matches(preferred_matches, total_preferred, preferred_max)

    matched_required_count = len(required_matches)
    required_ratio = matched_required_count / total_required if total_required else 0.0
    coverage_score = _score_section_coverage(match_result, required_ratio)

    skill_sub_scores = _build_skill_sub_scores(match_result.skill_matches)

    sub_scores = [
        SubScore(
            name="required_skills",
            score=required_score,
            max_score=required_max,
            details=(
                f"Matched {len(required_matches)}/{total_required} required skills, "
                f"weighted by match type and CV placement."
            ),
        ),
        SubScore(
            name="preferred_skills",
            score=preferred_score,
            max_score=preferred_max,
            details=(
                f"Matched {len(preferred_matches)}/{total_preferred} preferred skills."
                if has_preferred
                else "No preferred skills specified in job description."
            ),
        ),
        SubScore(
            name="coverage_across_sections",
            score=coverage_score,
            max_score=5,
            details="Rewards matched skills appearing across multiple CV sections.",
        ),
        *skill_sub_scores,
    ]
    return DimensionScore(
        name="keyword_alignment",
        score=min(required_score + preferred_score + coverage_score, 25),
        max_score=25,
        sub_scores=sub_scores,
    )


def build_consistency_dimension(
    layout_report: LayoutReport, candidate: CandidateRecord | None = None
) -> DimensionScore:
    date_score = _score_date_consistency(layout_report)
    headings_score = _score_heading_consistency(layout_report)
    entry_score = _score_entry_schema(candidate)
    sub_scores = [
        SubScore(
            name="date_formats",
            score=date_score,
            max_score=4,
            details="Checks whether date styles are consistently presented throughout the CV.",
        ),
        SubScore(
            name="heading_standards",
            score=headings_score,
            max_score=3,
            details="Rewards standard ATS-friendly headings and penalises creative ones.",
        ),
        SubScore(
            name="entry_schema",
            score=entry_score,
            max_score=3,
            details="Rewards consistent work-entry structure across title, employer, and dates.",
        ),
    ]
    return DimensionScore(
        name="consistency",
        score=min(sum(item.score for item in sub_scores), 10),
        max_score=10,
        sub_scores=sub_scores,
    )


def build_dimension_breakdown(
    layout_report: LayoutReport,
    candidate: CandidateRecord,
    match_result: MatchResult | None,
) -> DimensionBreakdown:
    return DimensionBreakdown(
        parseability=build_parseability_dimension(layout_report),
        section_completeness=build_section_completeness_dimension(candidate, layout_report),
        keyword_alignment=build_keyword_alignment_dimension(match_result),
        consistency=build_consistency_dimension(layout_report, candidate),
    )


def _score_file_format(layout_report: LayoutReport) -> int:
    parse_result = layout_report.parse_result
    if layout_report.image_only_pages or parse_result.format is FileFormat.IMAGE:
        return 0
    if parse_result.format is FileFormat.PDF:
        return 5 if parse_result.ocr_used else 15
    if parse_result.format is FileFormat.DOCX:
        return 15
    if parse_result.format in {FileFormat.TXT, FileFormat.RTF}:
        return 10
    return 0


def _score_text_extraction(text: str) -> int:
    length = len(text.strip())
    if length > 1000:
        return 10
    if length > 500:
        return 7
    if length > 50:
        return 4
    return 0


def _best_placement_weight(cv_location: str | None) -> float:
    if not cv_location:
        return 1.0
    locations = [part.strip() for part in cv_location.split(",")]
    weights = [_PLACEMENT_WEIGHTS.get(loc, 1.0) for loc in locations]
    return max(weights) if weights else 1.0


def _score_weighted_matches(matches: list[SkillMatch], total: int, max_points: int) -> int:
    if total == 0 or max_points == 0:
        return 0
    weighted_sum = 0.0
    for sm in matches:
        match_weight = _MATCH_TYPE_WEIGHTS.get(sm.match_type, 0.7)
        placement_weight = _best_placement_weight(sm.cv_location)
        weighted_sum += match_weight * placement_weight
    ratio = weighted_sum / total
    return round(ratio * max_points)


def _build_skill_sub_scores(skill_matches: list[SkillMatch]) -> list[SubScore]:
    sub_scores: list[SubScore] = []
    for sm in skill_matches:
        match_weight = _MATCH_TYPE_WEIGHTS.get(sm.match_type, 0.7)
        placement_weight = _best_placement_weight(sm.cv_location)
        effective = match_weight * placement_weight
        sub_scores.append(
            SubScore(
                name=f"skill_{sm.skill}",
                score=round(effective * 100),
                max_score=100,
                details=(
                    f"{sm.match_type} match ({sm.confidence:.0%}), "
                    f"placement: {sm.cv_location or 'unknown'}, "
                    f"effective weight: {effective:.2f}"
                ),
            )
        )
    return sub_scores


def _score_section_coverage(match_result: MatchResult, required_ratio: float) -> int:
    if required_ratio <= 0:
        return 0

    matched_sections: set[str] = set()
    for match in match_result.skill_matches:
        for part in (match.cv_location or "").split(","):
            cleaned = part.strip()
            if cleaned:
                matched_sections.add(cleaned)

    if {"skills", "experience"} <= matched_sections:
        return 5
    if len(matched_sections) >= 2:
        return max(3, round(required_ratio * 5))
    if matched_sections:
        return max(1, round(required_ratio * 4))
    return 0


def _score_date_consistency(layout_report: LayoutReport) -> int:
    text = layout_report.parse_result.reading_order_text or layout_report.parse_result.raw_text
    buckets = {
        "month_year": bool(_MONTH_YEAR_RE.search(text)),
        "numeric": bool(_NUMERIC_DATE_RE.search(text)),
        "iso": bool(_ISO_DATE_RE.search(text)),
        "year_only": bool(_YEAR_ONLY_RE.search(text)),
    }
    active = {name for name, present in buckets.items() if present}
    if not active:
        return 0
    if len(active) == 1:
        return 4
    if active <= {"month_year", "year_only"}:
        return 4
    if active <= {"numeric", "year_only"}:
        return 4
    if active <= {"iso", "year_only"}:
        return 4
    return 2


def _score_heading_consistency(layout_report: LayoutReport) -> int:
    if not layout_report.sections:
        return 0
    if any(risk.risk_type == "creative_heading" for risk in layout_report.risks):
        return 1
    if all(section.canonical_name != "body" for section in layout_report.sections):
        return 3
    return 1


def _score_entry_schema(candidate: CandidateRecord | None) -> int:
    if candidate is None or not candidate.experience:
        return 0

    complete_entries = 0
    partial_entries = 0
    for entry in candidate.experience:
        has_dates = bool(entry.start or entry.end)
        has_role_info = bool(entry.title or entry.company)
        has_description = bool(entry.description.strip())
        if has_dates and has_role_info:
            complete_entries += 1
        elif has_dates or has_description:
            partial_entries += 1

    if complete_entries == len(candidate.experience):
        return 3
    if complete_entries or partial_entries:
        return 2
    return 0
