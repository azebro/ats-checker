from __future__ import annotations

import os
import time
from collections.abc import Callable

import pytest

from ats_checker.core.models import CandidateRecord
from ats_checker.llm.azure_foundry import AzureFoundryExtractor

pytestmark = [pytest.mark.bakeoff, pytest.mark.slow]


def test_llm_cost_latency_budget(load_fixture: Callable[[str], str]) -> None:
    if not os.getenv("AZURE_OPENAI_ENDPOINT"):
        pytest.skip("AZURE_OPENAI_ENDPOINT not configured for bake-off.")

    extractor = AzureFoundryExtractor(
        endpoint=os.getenv("AZURE_OPENAI_ENDPOINT"),
        deployment=os.getenv("AZURE_OPENAI_DEPLOYMENT", "gpt-4.1-mini"),
    )
    sample_text = load_fixture("cvs/uk_standard_01.txt")

    started = time.perf_counter()
    result = extractor.extract(sample_text, CandidateRecord)
    elapsed = time.perf_counter() - started

    assert result.validated_output is not None
    assert elapsed < 30, f"Azure extraction took {elapsed:.2f}s"
    assert result.cost_usd < 0.10, f"Estimated cost was ${result.cost_usd:.4f}"
