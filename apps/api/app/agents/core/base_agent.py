from __future__ import annotations

import asyncio
import time
import uuid
from abc import ABC, abstractmethod
from datetime import UTC, datetime
from typing import Any, Generic, TypeVar

from pydantic import BaseModel

from app.agents.core.context import AgentContext
from app.agents.core.contracts import (
    AgentExecutionStatus,
    AgentHealth,
    AgentMetadata,
    AgentResult,
)
from app.agents.core.exceptions import AgentError, AgentPreconditionError, AgentTimeoutError
from app.agents.core.policies import AgentPolicy, DEFAULT_POLICY
from app.agents.core.telemetry import log_agent_event

InputT = TypeVar("InputT", bound=BaseModel)
OutputT = TypeVar("OutputT", bound=BaseModel)


class BaseAgent(ABC, Generic[InputT, OutputT]):
    """Abstract base contract for all NailScan-AI functional and orchestration agents."""

    agent_id: str
    agent_key: str
    agent_name: str
    agent_version: str = "2.0.0"
    description: str = ""
    dependencies: list[str] = []
    tools: list[str] = []
    capabilities: list[str] = []
    input_schema: type[InputT]
    output_schema: type[OutputT]
    policy: AgentPolicy = DEFAULT_POLICY

    def metadata(self) -> AgentMetadata:
        return AgentMetadata(
            agent_id=self.agent_id,
            agent_key=self.agent_key,
            agent_name=self.agent_name,
            agent_version=self.agent_version,
            description=self.description,
            dependencies=list(self.dependencies),
            tools=list(self.tools),
            capabilities=list(self.capabilities),
            active=True,
        )

    def validate_preconditions(self, payload: InputT, ctx: AgentContext) -> None:
        """Override to enforce agent-specific preconditions before execution."""
        return None

    @abstractmethod
    async def execute(
        self, payload: InputT, ctx: AgentContext
    ) -> tuple[OutputT, list[str], list[str]]:
        """Execute core agent logic.
        Returns: (typed_output, evidence_references, warnings)
        """

    async def health_check(self) -> AgentHealth:
        return AgentHealth(
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            agent_version=self.agent_version,
            healthy=True,
            status="healthy",
            details={"tools": list(self.tools)},
        )

    async def run(
        self,
        raw_input: InputT | dict[str, Any],
        ctx: AgentContext,
    ) -> AgentResult[OutputT]:
        execution_id = str(uuid.uuid4())
        started_at = datetime.now(UTC)
        t0 = time.perf_counter()
        retry_count = 0

        try:
            payload = (
                raw_input
                if isinstance(raw_input, self.input_schema)
                else self.input_schema.model_validate(raw_input)
            )
            self.validate_preconditions(payload, ctx)
        except Exception as exc:
            completed_at = datetime.now(UTC)
            duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
            err_code = exc.error_code if isinstance(exc, AgentError) else "VALIDATION_ERROR"
            log_agent_event(
                "agent_validation_failed",
                trace_id=ctx.trace_id,
                screening_id=ctx.screening_id,
                agent_id=self.agent_id,
                error=str(exc),
                error_code=err_code,
            )
            return AgentResult[OutputT](
                agent_id=self.agent_id,
                agent_name=self.agent_name,
                agent_version=self.agent_version,
                execution_id=execution_id,
                screening_id=ctx.screening_id,
                trace_id=ctx.trace_id,
                status=AgentExecutionStatus.FAILED,
                started_at=started_at,
                completed_at=completed_at,
                duration_ms=duration_ms,
                errors=[str(exc)],
                error_code=err_code,
            )

        max_attempts = 1 + max(0, self.policy.max_retries)
        last_error: Exception | None = None
        last_code = "EXECUTION_ERROR"
        timed_out = False

        for attempt in range(max_attempts):
            try:
                out, evidence_refs, warnings = await asyncio.wait_for(
                    self.execute(payload, ctx),
                    timeout=self.policy.timeout_seconds,
                )
                # Validate structured output contract
                validated_out = (
                    out
                    if isinstance(out, self.output_schema)
                    else self.output_schema.model_validate(out)
                )
                completed_at = datetime.now(UTC)
                duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
                log_agent_event(
                    "agent_succeeded",
                    trace_id=ctx.trace_id,
                    screening_id=ctx.screening_id,
                    agent_id=self.agent_id,
                    duration_ms=duration_ms,
                    retry_count=retry_count,
                )
                return AgentResult[OutputT](
                    agent_id=self.agent_id,
                    agent_name=self.agent_name,
                    agent_version=self.agent_version,
                    execution_id=execution_id,
                    screening_id=ctx.screening_id,
                    trace_id=ctx.trace_id,
                    status=AgentExecutionStatus.SUCCEEDED,
                    started_at=started_at,
                    completed_at=completed_at,
                    duration_ms=duration_ms,
                    output=validated_out,
                    evidence_references=evidence_refs,
                    warnings=warnings,
                    retry_count=retry_count,
                )
            except TimeoutError:
                timed_out = True
                last_error = AgentTimeoutError(
                    f"{self.agent_name} timed out after {self.policy.timeout_seconds}s"
                )
                last_code = "TIMED_OUT"
                if attempt + 1 < max_attempts:
                    retry_count += 1
                    await asyncio.sleep(self.policy.retry_backoff_seconds * retry_count)
                    continue
                break
            except AgentPreconditionError as exc:
                last_error = exc
                last_code = exc.error_code
                break
            except AgentError as exc:
                last_error = exc
                last_code = exc.error_code
                if exc.retryable and attempt + 1 < max_attempts:
                    retry_count += 1
                    await asyncio.sleep(self.policy.retry_backoff_seconds * retry_count)
                    continue
                break
            except Exception as exc:
                last_error = exc
                last_code = "UNEXPECTED_ERROR"
                break

        completed_at = datetime.now(UTC)
        duration_ms = max(1, int((time.perf_counter() - t0) * 1000))
        final_status = (
            AgentExecutionStatus.TIMED_OUT if timed_out else AgentExecutionStatus.FAILED
        )
        log_agent_event(
            "agent_failed",
            trace_id=ctx.trace_id,
            screening_id=ctx.screening_id,
            agent_id=self.agent_id,
            status=final_status.value,
            error_code=last_code,
            error=str(last_error),
            retry_count=retry_count,
        )
        return AgentResult[OutputT](
            agent_id=self.agent_id,
            agent_name=self.agent_name,
            agent_version=self.agent_version,
            execution_id=execution_id,
            screening_id=ctx.screening_id,
            trace_id=ctx.trace_id,
            status=final_status,
            started_at=started_at,
            completed_at=completed_at,
            duration_ms=duration_ms,
            errors=[str(last_error)] if last_error else ["Unknown agent failure"],
            error_code=last_code,
            retry_count=retry_count,
        )
