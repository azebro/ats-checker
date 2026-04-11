from __future__ import annotations

from ats_checker.core.models import LayoutReport, Penalty, SeverityLevel

PENALTY_CAP = -15


def calculate_penalties(layout_report: LayoutReport) -> list[Penalty]:
    penalties: list[Penalty] = []
    hidden_risk_types = {
        risk.risk_type for risk in layout_report.risks if risk.risk_type in {"keyword_stuffing"}
    }
    if layout_report.hidden_text_detected and (
        hidden_risk_types
        or not any(
            risk.risk_type == "excessive_repetition" for risk in layout_report.risks
        )
    ):
        penalties.append(
            Penalty(
                name="hidden_text",
                points=-15,
                reason="Hidden or invisible text detected in the document.",
                severity=SeverityLevel.CRITICAL,
            )
        )
    if layout_report.image_only_pages:
        penalties.append(
            Penalty(
                name="image_only_pages",
                points=-15,
                reason="Some pages appear image-only and may require OCR.",
                severity=SeverityLevel.CRITICAL,
            )
        )
    if layout_report.has_headers_footers:
        penalties.append(
            Penalty(
                name="headers_footers",
                points=-10,
                reason="Important details in headers/footers are not consistently ATS-safe.",
                severity=SeverityLevel.WARNING,
            )
        )
    if layout_report.multi_column or layout_report.has_tables:
        penalties.append(
            Penalty(
                name="complex_layout",
                points=-8,
                reason="Multi-column or table-heavy layout can lower parseability.",
                severity=SeverityLevel.WARNING,
            )
        )
    if any(risk.risk_type == "creative_heading" for risk in layout_report.risks):
        penalties.append(
            Penalty(
                name="creative_headings",
                points=-4,
                reason="Creative or non-standard headings may confuse ATS parsers.",
                severity=SeverityLevel.WARNING,
            )
        )
    if any(risk.risk_type == "excessive_repetition" for risk in layout_report.risks):
        penalties.append(
            Penalty(
                name="excessive_repetition",
                points=-4,
                reason="Repeated keywords suggest stuffing rather than natural evidence.",
                severity=SeverityLevel.WARNING,
            )
        )

    total_penalty = sum(item.points for item in penalties)
    if total_penalty < PENALTY_CAP:
        penalties.append(
            Penalty(
                name="penalty_cap_adjustment",
                points=(PENALTY_CAP - total_penalty),
                reason="Penalty cap applied at -15 overall.",
                severity=SeverityLevel.INFO,
            )
        )
    return penalties
