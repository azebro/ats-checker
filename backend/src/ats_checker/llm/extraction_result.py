from __future__ import annotations

from pydantic import BaseModel, ConfigDict, Field


class ExtractionResult[T](BaseModel):
    model_config = ConfigDict(arbitrary_types_allowed=True)

    validated_output: T | None = None
    raw_response: str = ""
    validation_errors: list[str] = Field(default_factory=list)
    model_id: str = "phase-0-placeholder"
    provider_id: str = "stub"
    prompt_hash: str | None = None
    token_usage: int = 0
    cost_usd: float = 0.0
    confidence: float = 0.0
    fallback_used: bool = False
