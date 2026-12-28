from __future__ import annotations

import json
import os
from hashlib import sha256
from typing import Any, TypeVar

from azure.identity import DefaultAzureCredential, get_bearer_token_provider
from openai import APIError, APITimeoutError, AzureOpenAI, RateLimitError
from pydantic import BaseModel, ValidationError

from ats_checker.core.cache import LLMResponseCache
from ats_checker.core.errors import ProviderError
from ats_checker.core.models import ParsedJD
from ats_checker.llm.explanation_generator import ExplanationGenerator
from ats_checker.llm.extraction_result import ExtractionResult
from ats_checker.llm.jd_parser import JDParser
from ats_checker.llm.structured_extractor import StructuredExtractor

T = TypeVar("T", bound=BaseModel)
_SYSTEM_PROMPT = (
    "You are an ATS CV entity extractor. Return JSON only. "
    "Populate every field that can be inferred from the CV text, "
    "use null or empty arrays when unknown, "
    "and preserve UK CV conventions."
)


class AzureFoundryExtractor(StructuredExtractor, JDParser, ExplanationGenerator):
    """Azure OpenAI-backed structured extractor using Managed Identity (DefaultAzureCredential)."""

    def __init__(
        self,
        endpoint: str | None = None,
        deployment: str | None = None,
        *,
        api_version: str = "2024-08-01-preview",
        timeout: float = 30.0,
        cache: LLMResponseCache | None = None,
    ) -> None:
        self.endpoint: str | None = endpoint or os.getenv("AZURE_OPENAI_ENDPOINT")
        self.deployment: str = (
            deployment or os.getenv("AZURE_OPENAI_DEPLOYMENT", "default") or "default"
        )
        self.api_version = os.getenv("AZURE_OPENAI_API_VERSION", api_version)
        self.timeout = timeout
        self.cache = cache
        self._client: AzureOpenAI | None = None

    def extract(self, text: str, schema: type[T]) -> ExtractionResult[T]:
        if not self.endpoint:
            raise ProviderError(
                "AZURE_OPENAI_ENDPOINT is not configured. "
                "Set it to enable Azure AI Foundry extraction."
            )

        prompt = self._build_prompt(text, schema)
        prompt_hash = sha256(prompt.encode("utf-8")).hexdigest()[:16]
        cache_key = None
        if self.cache is not None:
            cache_key = self.cache.make_key(self.deployment, prompt_hash, text)
            cached_result = self.cache.get(cache_key)
            if isinstance(cached_result, ExtractionResult):
                result = cached_result.model_copy(deep=True)
                result.token_usage = 0
                result.cost_usd = 0.0
                return result

        try:
            response = self._get_client().chat.completions.create(
                model=self.deployment or "default",
                temperature=0,
                response_format={"type": "json_object"},
                timeout=self.timeout,
                messages=[
                    {"role": "system", "content": _SYSTEM_PROMPT},
                    {"role": "user", "content": prompt},
                ],
            )
        except APITimeoutError as exc:
            raise ProviderError(
                "Azure OpenAI request timed out.",
                details={"provider": "azure-foundry"},
            ) from exc
        except RateLimitError as exc:
            raise ProviderError(
                "Azure OpenAI rate limit exceeded.",
                details={"provider": "azure-foundry"},
            ) from exc
        except APIError as exc:
            raise ProviderError(
                "Azure OpenAI request failed.",
                details={
                    "provider": "azure-foundry",
                    "status_code": getattr(exc, "status_code", None),
                },
            ) from exc
        except Exception as exc:
            raise ProviderError(
                f"Azure OpenAI request failed unexpectedly: {exc.__class__.__name__}",
                details={
                    "provider": "azure-foundry",
                    "error_type": exc.__class__.__name__,
                },
            ) from exc

        raw_response = self._extract_message_content(response)
        usage = getattr(response, "usage", None)
        prompt_tokens = int(getattr(usage, "prompt_tokens", 0) or 0)
        completion_tokens = int(getattr(usage, "completion_tokens", 0) or 0)
        total_tokens = int(getattr(usage, "total_tokens", prompt_tokens + completion_tokens) or 0)
        cost_usd = self._estimate_cost(prompt_tokens, completion_tokens)

        try:
            payload = json.loads(raw_response)
            validated_output = schema.model_validate(payload)
            result = ExtractionResult[T](
                validated_output=validated_output,
                raw_response=raw_response,
                model_id=self.deployment,
                provider_id="azure-foundry",
                prompt_hash=prompt_hash,
                token_usage=total_tokens,
                cost_usd=cost_usd,
                confidence=0.9,
                fallback_used=False,
            )
        except json.JSONDecodeError as exc:
            result = ExtractionResult[T](
                raw_response=raw_response,
                validation_errors=[f"Invalid JSON response: {exc}"],
                model_id=self.deployment,
                provider_id="azure-foundry",
                prompt_hash=prompt_hash,
                token_usage=total_tokens,
                cost_usd=cost_usd,
                confidence=0.0,
            )
        except ValidationError as exc:
            result = ExtractionResult[T](
                raw_response=raw_response,
                validation_errors=[error["msg"] for error in exc.errors()],
                model_id=self.deployment,
                provider_id="azure-foundry",
                prompt_hash=prompt_hash,
                token_usage=total_tokens,
                cost_usd=cost_usd,
                confidence=0.2,
            )

        if self.cache is not None and cache_key is not None:
            self.cache.set(cache_key, result.model_copy(deep=True))
        return result

    def parse(self, text: str) -> ExtractionResult[ParsedJD]:
        return self.extract(text, ParsedJD)

    def explain(self, context: dict[str, Any]) -> str:
        total_score = context.get("total_score")
        return (
            "Azure Foundry explanation unavailable in detail; "
            f"current score context: {total_score}."
        )

    def _get_client(self) -> AzureOpenAI:
        if self._client is None:
            credential = DefaultAzureCredential()
            token_provider = get_bearer_token_provider(
                credential, "https://cognitiveservices.azure.com/.default"
            )
            self._client = AzureOpenAI(
                azure_endpoint=self.endpoint or "",
                azure_ad_token_provider=token_provider,
                api_version=self.api_version,
            )
        return self._client

    @staticmethod
    def _build_prompt(text: str, schema: type[T]) -> str:
        schema_json = json.dumps(schema.model_json_schema(), indent=2, sort_keys=True)
        if schema is ParsedJD:
            instruction = (
                "Extract a structured job description from the following job posting text."
            )
            label = "JOB DESCRIPTION TEXT"
        else:
            instruction = (
                "Extract a complete structured candidate record from the following CV text."
            )
            label = "CV TEXT"
        return (
            f"{instruction}\n"
            "Return valid JSON only and match this schema exactly:\n"
            f"{schema_json}\n\n"
            f"{label}:\n"
            f"{text}"
        )

    @staticmethod
    def _extract_message_content(response: Any) -> str:
        message = response.choices[0].message
        parsed = getattr(message, "parsed", None)
        if isinstance(parsed, BaseModel):
            return parsed.model_dump_json()
        content = getattr(message, "content", "")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            parts: list[str] = []
            for item in content:
                if isinstance(item, dict):
                    text = item.get("text")
                    if isinstance(text, str):
                        parts.append(text)
                else:
                    text = getattr(item, "text", None)
                    if isinstance(text, str):
                        parts.append(text)
            return "".join(parts)
        return str(content or "")

    def _estimate_cost(self, prompt_tokens: int, completion_tokens: int) -> float:
        rates = {
            "gpt-4.1": (2.0 / 1_000_000, 8.0 / 1_000_000),
            "gpt-4.1-mini": (0.4 / 1_000_000, 1.6 / 1_000_000),
        }
        input_rate, output_rate = rates.get(self.deployment, (1.0 / 1_000_000, 4.0 / 1_000_000))
        return round(prompt_tokens * input_rate + completion_tokens * output_rate, 6)
