from __future__ import annotations

from pathlib import Path

import pytest

from ats_checker.core.models import FileFormat, FileInput
from ats_checker.pipeline.stage1_triage import FileTriageStage

pytestmark = pytest.mark.bakeoff


def test_text_corpus_parse_rate(cv_fixtures_dir: Path) -> None:
    triage = FileTriageStage()
    fixture_paths = sorted(cv_fixtures_dir.glob("*.txt"))
    assert fixture_paths, "No CV fixtures were found for the bake-off corpus."

    successes = 0
    failures: list[str] = []

    for path in fixture_paths:
        try:
            result = triage.run(
                FileInput(
                    content=path.read_bytes(),
                    filename=path.name,
                    content_type="text/plain",
                )
            )
            assert result.format == FileFormat.TXT
            assert result.reading_order_text.strip()
            successes += 1
        except Exception as exc:  # pragma: no cover - exercised only on failure paths
            failures.append(f"{path.name}: {exc}")

    parse_rate = successes / len(fixture_paths)
    assert parse_rate >= 0.95, (
        f"Text corpus parse rate was {parse_rate:.1%}; failures={failures}"
    )
