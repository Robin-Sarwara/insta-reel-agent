"""Common BaseAgent contract with schema validation, retries, timeout, and usage tracking."""

from __future__ import annotations

import logging
import time
from abc import ABC, abstractmethod
from concurrent.futures import ThreadPoolExecutor, TimeoutError as FuturesTimeoutError
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from insta_agent.studio.providers import ModelProvider
from insta_agent.studio.schemas import AgentRunRecord

logger = logging.getLogger(__name__)

InT = TypeVar("InT", bound=BaseModel)
OutT = TypeVar("OutT", bound=BaseModel)


class AgentExecutionError(RuntimeError):
    """Raised when an agent fails after exhausting its retry budget."""


class UsageAccumulator:
    """Mutable per-run usage tracker populated by agents when calling a ModelProvider."""

    def __init__(self) -> None:
        self.prompt_tokens: int = 0
        self.output_tokens: int = 0
        self.estimated_cost_usd: float = 0.0
        self.model_name: str = ""

    def record(self, *, prompt_tokens: int, output_tokens: int, estimated_cost_usd: float, model_name: str) -> None:
        self.prompt_tokens += int(prompt_tokens)
        self.output_tokens += int(output_tokens)
        self.estimated_cost_usd += float(estimated_cost_usd)
        if model_name:
            self.model_name = model_name


class BaseAgent(ABC, Generic[InT, OutT]):
    """Standard interface shared by every logical agent in the studio pipeline."""

    agent_id: str = "base_agent"
    name: str = "Base Agent"
    description: str = ""
    responsibilities: tuple[str, ...] = ()
    system_instructions: str = ""
    input_schema: type[InT]
    output_schema: type[OutT]
    dependencies: tuple[str, ...] = ()
    tools: tuple[str, ...] = ()
    timeout_sec: float = 120.0
    max_retries: int = 2

    def __init__(self, provider: ModelProvider | None = None) -> None:
        self.provider = provider

    @abstractmethod
    def _execute(self, payload: InT, usage: UsageAccumulator) -> OutT:
        """Core agent logic. Must return an instance matching output_schema."""

    def run(self, payload: InT | dict[str, Any], *, stage: str = "") -> tuple[OutT, AgentRunRecord]:
        validated_in = (
            payload
            if isinstance(payload, self.input_schema)
            else self.input_schema.model_validate(payload)
        )
        t0 = time.perf_counter()
        last_exc: Exception | None = None
        attempts = 0
        usage = UsageAccumulator()

        for attempt in range(1, self.max_retries + 2):
            attempts = attempt
            usage = UsageAccumulator()
            try:
                if self.timeout_sec and self.timeout_sec > 0:
                    with ThreadPoolExecutor(max_workers=1) as pool:
                        fut = pool.submit(self._execute, validated_in, usage)
                        raw_out = fut.result(timeout=self.timeout_sec)
                else:
                    raw_out = self._execute(validated_in, usage)

                validated_out = (
                    raw_out
                    if isinstance(raw_out, self.output_schema)
                    else self.output_schema.model_validate(raw_out)
                )
                duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
                record = AgentRunRecord(
                    agent_id=self.agent_id,
                    agent_name=self.name,
                    stage=stage,
                    status="retried" if attempt > 1 else "completed",
                    attempts=attempts,
                    duration_ms=duration_ms,
                    prompt_tokens=usage.prompt_tokens,
                    output_tokens=usage.output_tokens,
                    estimated_cost_usd=round(usage.estimated_cost_usd, 6),
                    model_name=usage.model_name or (self.provider.name if self.provider else "deterministic"),
                )
                logger.info(
                    "Agent %s finished in %.1fms (attempts=%d, status=%s)",
                    self.agent_id,
                    duration_ms,
                    attempts,
                    record.status,
                )
                return validated_out, record
            except FuturesTimeoutError:
                last_exc = TimeoutError(f"Agent '{self.agent_id}' exceeded timeout of {self.timeout_sec}s")
                logger.warning("Agent %s attempt %d timed out", self.agent_id, attempt)
            except Exception as exc:
                last_exc = exc
                logger.warning("Agent %s attempt %d failed: %s", self.agent_id, attempt, exc)

            if attempt <= self.max_retries:
                time.sleep(min(2.0, 0.25 * (2 ** (attempt - 1))))

        duration_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        fail_record = AgentRunRecord(
            agent_id=self.agent_id,
            agent_name=self.name,
            stage=stage,
            status="failed",
            attempts=attempts,
            duration_ms=duration_ms,
            model_name=self.provider.name if self.provider else "deterministic",
            error=str(last_exc),
        )
        raise AgentExecutionError(f"Agent '{self.agent_id}' failed after {attempts} attempts: {last_exc}") from last_exc
