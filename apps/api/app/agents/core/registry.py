from __future__ import annotations

from typing import Any

from app.agents.core.base_agent import BaseAgent
from app.agents.core.contracts import AgentHealth, AgentMetadata


class AgentRegistry:
    """Explicit registry for all seven NailScan-AI agents.
    Prevents dynamic untrusted plugin execution while exposing health & metadata.
    """

    def __init__(self) -> None:
        self._agents: dict[str, BaseAgent[Any, Any]] = {}

    def register(self, agent: BaseAgent[Any, Any]) -> None:
        self._agents[agent.agent_id] = agent

    def get(self, agent_id: str) -> BaseAgent[Any, Any]:
        if agent_id not in self._agents:
            raise KeyError(f"Agent '{agent_id}' is not registered.")
        return self._agents[agent_id]

    def list_metadata(self) -> list[AgentMetadata]:
        return [self._agents[k].metadata() for k in sorted(self._agents.keys())]

    async def health_summary(self) -> list[AgentHealth]:
        results: list[AgentHealth] = []
        for k in sorted(self._agents.keys()):
            results.append(await self._agents[k].health_check())
        return results

    def all_ids(self) -> list[str]:
        return sorted(self._agents.keys())


agent_registry = AgentRegistry()
