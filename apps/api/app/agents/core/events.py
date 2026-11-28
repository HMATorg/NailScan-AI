from __future__ import annotations

import asyncio
from datetime import UTC, datetime
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.agents.core.contracts import AgentEventType
from app.database.models import AgentEvent, ScreeningEvent


class AgentEventBus:
    """Sequenced event emitter that persists AgentEvent rows and fans out to SSE subscribers."""

    def __init__(self) -> None:
        self._subscribers: dict[str, list[asyncio.Queue[dict[str, Any]]]] = {}
        self._seq_counters: dict[str, int] = {}

    def subscribe(self, screening_id: str) -> asyncio.Queue[dict[str, Any]]:
        q: asyncio.Queue[dict[str, Any]] = asyncio.Queue(maxsize=128)
        self._subscribers.setdefault(screening_id, []).append(q)
        return q

    def unsubscribe(self, screening_id: str, q: asyncio.Queue[dict[str, Any]]) -> None:
        subs = self._subscribers.get(screening_id)
        if subs and q in subs:
            subs.remove(q)

    def reset_sequence(self, workflow_run_id: str, start: int = 0) -> None:
        self._seq_counters[workflow_run_id] = start

    def _next_seq(self, workflow_run_id: str) -> int:
        nxt = self._seq_counters.get(workflow_run_id, 0) + 1
        self._seq_counters[workflow_run_id] = nxt
        return nxt

    async def emit(
        self,
        db: AsyncSession,
        *,
        screening_id: str,
        workflow_run_id: str,
        trace_id: str,
        agent_id: str,
        agent_name: str,
        event_type: AgentEventType,
        status: str,
        message: str,
        agent_execution_id: str | None = None,
        duration_ms: int | None = None,
        public_metadata: dict[str, Any] | None = None,
        legacy_stage: str | None = None,
    ) -> dict[str, Any]:
        seq = self._next_seq(workflow_run_id)
        now = datetime.now(UTC)

        evt = AgentEvent(
            workflow_run_id=workflow_run_id,
            agent_execution_id=agent_execution_id,
            sequence_number=seq,
            event_type=event_type.value,
            status=status,
            message=message,
            public_metadata={
                "agent_id": agent_id,
                "agent_name": agent_name,
                "trace_id": trace_id,
                "duration_ms": duration_ms,
                **(public_metadata or {}),
            },
        )
        db.add(evt)

        if legacy_stage:
            db.add(
                ScreeningEvent(
                    screening_id=screening_id,
                    stage=legacy_stage,
                    message=message,
                    details=public_metadata,
                )
            )
        await db.flush()

        payload: dict[str, Any] = {
            "event_id": evt.id,
            "screening_id": screening_id,
            "workflow_run_id": workflow_run_id,
            "execution_id": agent_execution_id,
            "trace_id": trace_id,
            "sequence_number": seq,
            "agent_id": agent_id,
            "agent_name": agent_name,
            "event_type": event_type.value,
            "status": status,
            "message": message,
            "duration_ms": duration_ms,
            "timestamp": (evt.created_at or now).isoformat(),
            "safe_public_metadata": public_metadata or {},
        }

        for q in list(self._subscribers.get(screening_id, [])):
            try:
                q.put_nowait(payload)
            except asyncio.QueueFull:
                pass
        return payload


agent_event_bus = AgentEventBus()
