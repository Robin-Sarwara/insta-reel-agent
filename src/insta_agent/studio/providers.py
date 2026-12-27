"""Modular AI model provider adapters with token/cost tracking and offline fallback."""

from __future__ import annotations

import logging
import os
import time
from abc import ABC, abstractmethod
from pathlib import Path
from typing import Generic, TypeVar

from pydantic import BaseModel

logger = logging.getLogger(__name__)

T = TypeVar("T", bound=BaseModel)

# Approximate pricing per 1M tokens for Gemini Flash tiers (USD)
_GEMINI_PRICING = {
    "gemini-2.5-flash": (0.15, 0.60),
    "gemini-2.5-flash-lite": (0.10, 0.40),
    "gemini-2.0-flash": (0.10, 0.40),
}


class ProviderResponse(BaseModel, Generic[T]):
    parsed: T
    model_name: str
    prompt_tokens: int = 0
    output_tokens: int = 0
    estimated_cost_usd: float = 0.0
    latency_ms: float = 0.0


class ModelProvider(ABC):
    """Abstract interface so agents are never tightly coupled to a single LLM SDK."""

    name: str = "abstract"
    supports_vision: bool = False

    @abstractmethod
    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        image_paths: list[Path] | None = None,
        temperature: float = 0.2,
    ) -> ProviderResponse[T]:
        """Generate a schema-validated Pydantic response."""


class HeuristicFallbackProvider(ModelProvider):
    """Marker provider used when running offline or without an API key.

    Agents check `is_fallback` and execute deterministic logic grounded strictly
    in real CV/DSP media measurements instead of fabricating LLM prose.
    """

    name = "heuristic_offline"
    supports_vision = False
    is_fallback = True

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        image_paths: list[Path] | None = None,
        temperature: float = 0.2,
    ) -> ProviderResponse[T]:
        raise RuntimeError(
            "HeuristicFallbackProvider does not execute raw LLM prompts; agents must use deterministic paths."
        )


class GeminiProvider(ModelProvider):
    """Google Gemini adapter reusing the project's existing google-genai SDK."""

    is_fallback = False
    supports_vision = True

    def __init__(self, api_key: str | None = None, model_name: str | None = None) -> None:
        self.api_key = (api_key or os.environ.get("GEMINI_API_KEY") or "").strip()
        if not self.api_key:
            try:
                from insta_agent.config import get_settings

                self.api_key = get_settings().gemini_api_key.strip()
            except Exception:
                self.api_key = ""
        if not self.api_key:
            raise ValueError("GEMINI_API_KEY is required for GeminiProvider.")
        self.model_name = (model_name or os.environ.get("STUDIO_GEMINI_MODEL") or "gemini-2.5-flash").strip()
        self.name = f"gemini:{self.model_name}"
        from google import genai

        self._client = genai.Client(api_key=self.api_key)

    def _estimate_cost(self, prompt_tokens: int, output_tokens: int) -> float:
        in_rate, out_rate = _GEMINI_PRICING.get(self.model_name, (0.15, 0.60))
        return round((prompt_tokens * in_rate + output_tokens * out_rate) / 1_000_000.0, 6)

    def generate_structured(
        self,
        *,
        system_prompt: str,
        user_prompt: str,
        response_schema: type[T],
        image_paths: list[Path] | None = None,
        temperature: float = 0.2,
    ) -> ProviderResponse[T]:
        from google.genai import types

        t0 = time.perf_counter()
        contents: list[object] = []
        if image_paths:
            for img_p in image_paths[:6]:
                if img_p.exists():
                    mime = "image/png" if img_p.suffix.lower() == ".png" else "image/jpeg"
                    contents.append(types.Part.from_bytes(data=img_p.read_bytes(), mime_type=mime))
        contents.append(user_prompt)

        config = types.GenerateContentConfig(
            system_instruction=system_prompt,
            response_mime_type="application/json",
            response_schema=response_schema,
            temperature=temperature,
        )
        resp = self._client.models.generate_content(
            model=self.model_name,
            contents=contents,
            config=config,
        )
        latency_ms = (time.perf_counter() - t0) * 1000.0
        usage = getattr(resp, "usage_metadata", None)
        p_tok = int(getattr(usage, "prompt_token_count", 0) or 0)
        o_tok = int(getattr(usage, "candidates_token_count", 0) or 0)

        parsed_obj = getattr(resp, "parsed", None)
        if isinstance(parsed_obj, response_schema):
            validated = parsed_obj
        else:
            raw_text = (getattr(resp, "text", None) or "").strip()
            validated = response_schema.model_validate_json(raw_text)

        return ProviderResponse(
            parsed=validated,
            model_name=self.model_name,
            prompt_tokens=p_tok,
            output_tokens=o_tok,
            estimated_cost_usd=self._estimate_cost(p_tok, o_tok),
            latency_ms=round(latency_ms, 2),
        )


def build_default_provider(*, offline: bool = False, model_name: str | None = None) -> ModelProvider:
    """Return GeminiProvider when online & configured, otherwise HeuristicFallbackProvider."""
    if offline:
        return HeuristicFallbackProvider()
    api_key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not api_key:
        try:
            from insta_agent.config import get_settings

            api_key = get_settings().gemini_api_key.strip()
        except Exception:
            api_key = ""
    if not api_key:
        logger.info("GEMINI_API_KEY not set; using HeuristicFallbackProvider.")
        return HeuristicFallbackProvider()
    try:
        return GeminiProvider(api_key=api_key, model_name=model_name)
    except Exception as exc:
        logger.warning("Failed to initialize GeminiProvider (%s); falling back to offline mode.", exc)
        return HeuristicFallbackProvider()
