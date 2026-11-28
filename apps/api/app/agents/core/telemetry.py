from __future__ import annotations

from typing import Any

from app.core.logging import get_logger

_logger = get_logger("agents")


def log_agent_event(event: str, *, trace_id: str, screening_id: str, agent_id: str, **kwargs: Any) -> None:
    _logger.info(
        event,
        trace_id=trace_id,
        screening_id=screening_id,
        agent_id=agent_id,
        **kwargs,
    )
