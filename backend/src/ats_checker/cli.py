from __future__ import annotations

import json
import sys
from pathlib import Path

import click

from ats_checker.core.config import get_settings


def _read_file_bytes(path: str) -> bytes:
    """Read a file and return bytes."""
    return Path(path).read_bytes()


def _read_text_file(path: str) -> str:
    return Path(path).read_text(encoding="utf-8")


def _detect_content_type(filename: str) -> str:
    ext = Path(filename).suffix.lower()
    return {
        ".pdf": "application/pdf",
        ".docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
        ".txt": "text/plain",
    }.get(ext, "application/octet-stream")


def _bar(score: int, max_score: int, width: int = 10) -> str:
    filled = round((score / max_score) * width) if max_score > 0 else 0
    return "\u2588" * filled + "\u2591" * (width - filled)


def _format_table(report: object, cover_letter_result: object | None = None) -> str:
    """Format a ScoreReport as a coloured ASCII table."""
    dims = report.dimensions  # type: ignore[union-attr]
    total = report.total_score  # type: ignore[union-attr]
    band = report.interpretation_band  # type: ignore[union-attr]

    w = 48
    lines: list[str] = []
    lines.append("\u2554" + "\u2550" * w + "\u2557")
    lines.append(
        "\u2551"
        + f"  ATS Compatibility Score: {total}/100  ({band})".ljust(w)
        + "\u2551"
    )
    lines.append("\u2560" + "\u2550" * w + "\u2563")

    for dim in [
        dims.parseability,
        dims.section_completeness,
        dims.keyword_alignment,
        dims.consistency,
    ]:
        label = dim.name.replace("_", " ").title()
        bar = _bar(dim.score, dim.max_score)
        entry = f"  {label:<24}{bar}  {dim.score:>2}/{dim.max_score}"
        lines.append("\u2551" + entry.ljust(w) + "\u2551")

    checks = report.binary_checks  # type: ignore[union-attr]
    if checks:
        lines.append("\u2560" + "\u2550" * w + "\u2563")
        lines.append("\u2551" + "  Binary Checks:".ljust(w) + "\u2551")
        for c in checks:
            icon = "\u2713" if c.passed else "\u2717"
            entry = f"  {icon} {c.name}"
            lines.append("\u2551" + entry.ljust(w) + "\u2551")

    recs = report.recommendations  # type: ignore[union-attr]
    if recs:
        lines.append("\u2560" + "\u2550" * w + "\u2563")
        lines.append("\u2551" + "  Recommendations:".ljust(w) + "\u2551")
        for r in recs:
            msg = r.message if hasattr(r, "message") else str(r)
            entry = f"  \u2022 {msg}"
            if len(entry) > w:
                entry = entry[: w - 1] + "\u2026"
            lines.append("\u2551" + entry.ljust(w) + "\u2551")

    if cover_letter_result is not None:
        lines.append("\u2560" + "\u2550" * w + "\u2563")
        lines.append(
            "\u2551"
            + f"  Cover Letter Score: {cover_letter_result.total}/30".ljust(w)
            + "\u2551"
        )
        for cl_check in cover_letter_result.binary_checks:
            icon = "\u2713" if cl_check.passed else "\u2717"
            entry = f"  {icon} {cl_check.name}"
            lines.append("\u2551" + entry.ljust(w) + "\u2551")

    lines.append("\u255a" + "\u2550" * w + "\u255d")
    return "\n".join(lines)


def _format_markdown(report: object, cover_letter_result: object | None = None) -> str:
    """Format a ScoreReport as Markdown."""
    dims = report.dimensions  # type: ignore[union-attr]
    total = report.total_score  # type: ignore[union-attr]
    band = report.interpretation_band  # type: ignore[union-attr]

    lines: list[str] = []
    lines.append("# ATS Compatibility Report\n")
    lines.append(f"**Score: {total}/100** ({band})\n")

    lines.append("## Dimension Breakdown\n")
    lines.append("| Dimension | Score | Max |")
    lines.append("|-----------|------:|----:|")
    for dim in [
        dims.parseability,
        dims.section_completeness,
        dims.keyword_alignment,
        dims.consistency,
    ]:
        label = dim.name.replace("_", " ").title()
        lines.append(f"| {label} | {dim.score} | {dim.max_score} |")
    lines.append("")

    checks = report.binary_checks  # type: ignore[union-attr]
    if checks:
        lines.append("## Binary Checks\n")
        for c in checks:
            icon = "\u2705" if c.passed else "\u274c"
            lines.append(f"- {icon} **{c.name}**: {c.message}")
        lines.append("")

    recs = report.recommendations  # type: ignore[union-attr]
    if recs:
        lines.append("## Recommendations\n")
        for r in recs:
            msg = r.message if hasattr(r, "message") else str(r)
            lines.append(f"- {msg}")
        lines.append("")

    if cover_letter_result is not None:
        lines.append(f"## Cover Letter Score: {cover_letter_result.total}/30\n")
        for cl_check in cover_letter_result.binary_checks:
            icon = "\u2705" if cl_check.passed else "\u274c"
            lines.append(f"- {icon} **{cl_check.name}**: {cl_check.message}")
        lines.append("")

    return "\n".join(lines)


def _format_json(report: object, cover_letter_result: object | None = None) -> str:
    """Format a ScoreReport as JSON."""
    data = report.model_dump(mode="json")  # type: ignore[union-attr]
    if cover_letter_result is not None:
        from dataclasses import asdict

        data["cover_letter"] = asdict(cover_letter_result)
    return json.dumps(data, indent=2)


@click.group()
@click.version_option(version="0.1.0")
def main() -> None:
    """ATS CV Validator — check your CV for ATS compatibility."""


@main.command()
@click.argument("cv_path", type=click.Path(exists=True, readable=True))
@click.option(
    "--jd", "-j", type=click.Path(exists=True, readable=True), help="Job description file"
)
@click.option("--jd-text", "-t", type=str, help="Job description text (inline)")
@click.option(
    "--profile",
    "-p",
    default="uk",
    help="Market profile (uk, dach-traditional, france, etc.)",
)
@click.option(
    "--format",
    "-f",
    "output_format",
    type=click.Choice(["json", "table", "markdown"]),
    default="table",
    help="Output format",
)
@click.option(
    "--cover-letter",
    "-c",
    type=click.Path(exists=True, readable=True),
    help="Cover letter file to validate",
)
@click.option("--simulate-ats", "-s", is_flag=True, help="Run ATS vendor simulation")
@click.option("--vendors", type=str, default="", help="Comma-separated ATS vendor IDs")
@click.option("--verbose", "-v", is_flag=True, help="Show detailed output")
def validate(
    cv_path: str,
    jd: str | None,
    jd_text: str | None,
    profile: str,
    output_format: str,
    cover_letter: str | None,
    simulate_ats: bool,
    vendors: str,
    verbose: bool,
) -> None:
    """Validate a CV for ATS compatibility.

    Examples:\n
        ats-checker validate cv.pdf\n
        ats-checker validate cv.pdf --jd jd.txt --profile uk --format json\n
        ats-checker validate cv.pdf -j jd.txt -c cover-letter.pdf -s
    """
    from ats_checker.core.audit import AuditLogger
    from ats_checker.core.market_profiles import MarketProfileRegistry
    from ats_checker.core.models import FileInput, MarketContext
    from ats_checker.pipeline.jobs import JobManager
    from ats_checker.pipeline.orchestrator import PipelineOrchestrator

    # Resolve JD text
    jd_content: str | None = jd_text
    if jd is not None:
        jd_content = _read_text_file(jd)

    # Validate market profile
    try:
        market_profile = MarketProfileRegistry.get(profile)
    except ValueError:
        available = [p.profile_id for p in MarketProfileRegistry.list_profiles()]
        click.echo(
            click.style(f"Error: Unknown profile '{profile}'.", fg="red")
            + f" Available: {', '.join(available)}",
            err=True,
        )
        sys.exit(1)

    # Read CV
    content = _read_file_bytes(cv_path)
    content_type = _detect_content_type(cv_path)
    file_input = FileInput(
        content=content,
        filename=Path(cv_path).name,
        content_type=content_type,
        market_context=MarketContext(profile=market_profile),
    )

    job_manager = JobManager()
    orchestrator = PipelineOrchestrator(job_manager, audit_logger=AuditLogger())
    job = job_manager.create_job(file_input)

    try:
        report = orchestrator.run(
            job.job_id,
            content,
            Path(cv_path).name,
            jd_content,
            profile,
            market_profile_explicit=True,
            content_type=content_type,
        )
    except Exception as exc:
        click.echo(click.style(f"Error: {exc}", fg="red"), err=True)
        sys.exit(1)

    # Cover letter validation
    cl_result = None
    if cover_letter is not None:
        from ats_checker.scoring.cover_letter import CoverLetterValidator

        cl_text = _read_text_file(cover_letter)
        validator = CoverLetterValidator()

        parsed_jd = None
        if jd_content is not None:
            from ats_checker.matchers.jd_parser import BasicJDParser

            parsed_jd = BasicJDParser().parse(jd_content)

        cl_result = validator.validate(cl_text, parsed_jd=parsed_jd)

    # ATS simulation
    if simulate_ats and verbose:
        click.echo("Running ATS vendor simulation...")

    # Output
    if output_format == "json":
        click.echo(_format_json(report, cl_result))
    elif output_format == "markdown":
        click.echo(_format_markdown(report, cl_result))
    else:
        click.echo(_format_table(report, cl_result))


@main.command("list-profiles")
def list_profiles() -> None:
    """List available market profiles."""
    from ats_checker.core.market_profiles import MarketProfileRegistry

    profiles = MarketProfileRegistry.list_profiles()
    click.echo(f"{'ID':<25} {'Name':<30} {'Languages'}")
    click.echo("-" * 75)
    for p in profiles:
        langs = ", ".join(p.languages)
        click.echo(f"{p.profile_id:<25} {p.name:<30} {langs}")


@main.command("list-ats")
def list_ats_profiles() -> None:
    """List ATS vendor profiles for simulation."""
    from ats_checker.scoring.ats_profiles import ATSProfileRegistry

    registry = ATSProfileRegistry()
    profiles = registry.list_profiles()
    click.echo(f"{'ID':<20} {'Name':<30} {'Regions'}")
    click.echo("-" * 70)
    for p in profiles:
        regions = ", ".join(p.regions)
        click.echo(f"{p.vendor_id:<20} {p.vendor_name:<30} {regions}")


@main.command("show-config")
def show_config() -> None:
    """Display the active runtime environment."""
    settings = get_settings()
    click.echo(f"environment={settings.environment.value}")
    click.echo(f"api={settings.api_host}:{settings.api_port}")


if __name__ == "__main__":
    main()
