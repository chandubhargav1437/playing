"""
MedFlow AI - Agent Registry Service
=====================================
Agents register on startup, heartbeat every 30 s, deregister on shutdown.
The Planner queries by CAPABILITY — it never references an agent by name.

Discovery API:
    register(agent_id, capabilities, port)
    heartbeat(agent_id)
    deregister(agent_id)
    query(capabilities)     → agents with ALL listed capabilities
    query_any(capabilities) → agents with ANY listed capability
    get_agent(agent_id)     → single lookup
    list_all()              → all live agents
"""

import logging
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

logger = logging.getLogger(__name__)

# An agent is considered dead if it hasn't heartbeated within this window
TTL_SECONDS: float = 90.0


# ── Registration record ────────────────────────────────────────────────────────

@dataclass
class AgentRegistration:
    agent_id: str
    capabilities: List[str]
    port: int
    host: str = "localhost"
    registered_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    # ── Health ────────────────────────────────────────────────────────────────

    @property
    def is_alive(self) -> bool:
        return (time.time() - self.last_heartbeat) < TTL_SECONDS

    @property
    def sse_url(self) -> str:
        """MCP SSE endpoint for this agent."""
        return f"http://{self.host}:{self.port}/sse"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id": self.agent_id,
            "capabilities": self.capabilities,
            "host": self.host,
            "port": self.port,
            "sse_url": self.sse_url,
            "is_alive": self.is_alive,
            "registered_at": self.registered_at,
            "last_heartbeat": self.last_heartbeat,
            "metadata": self.metadata,
        }


# ── Registry ───────────────────────────────────────────────────────────────────

class AgentRegistry:
    """
    In-memory agent registry with TTL-based liveness tracking.
    Singleton — shared across the entire process.
    """

    _instance: Optional["AgentRegistry"] = None

    def __init__(self) -> None:
        self._agents: Dict[str, AgentRegistration] = {}

    # ── Singleton ──────────────────────────────────────────────────────────────

    @classmethod
    def get_instance(cls) -> "AgentRegistry":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ── Lifecycle ──────────────────────────────────────────────────────────────

    def register(
        self,
        agent_id: str,
        capabilities: List[str],
        port: int,
        host: str = "localhost",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentRegistration:
        reg = AgentRegistration(
            agent_id=agent_id,
            capabilities=capabilities,
            port=port,
            host=host,
            metadata=metadata or {},
        )
        self._agents[agent_id] = reg
        logger.info(
            f"[Registry] ✅ Registered: {agent_id} | "
            f"capabilities={capabilities} | port={port}"
        )
        return reg

    def heartbeat(self, agent_id: str) -> bool:
        """Update last-seen timestamp. Returns False if agent unknown."""
        if agent_id in self._agents:
            self._agents[agent_id].last_heartbeat = time.time()
            logger.debug(f"[Registry] 💓 Heartbeat: {agent_id}")
            return True
        logger.warning(f"[Registry] Heartbeat from unknown agent: {agent_id}")
        return False

    def deregister(self, agent_id: str) -> None:
        if agent_id in self._agents:
            del self._agents[agent_id]
            logger.info(f"[Registry] ❌ Deregistered: {agent_id}")

    # ── Discovery ──────────────────────────────────────────────────────────────

    def query(self, capabilities: List[str]) -> List[AgentRegistration]:
        """
        Return all ALIVE agents that possess ALL listed capabilities.
        Planner uses this — capabilities are strings, not agent names.
        """
        results = []
        for agent in self._agents.values():
            if not agent.is_alive:
                continue
            if all(cap in agent.capabilities for cap in capabilities):
                results.append(agent)
        return results

    def query_any(self, capabilities: List[str]) -> List[AgentRegistration]:
        """Return alive agents that have ANY of the listed capabilities."""
        results = []
        seen: set = set()
        for cap in capabilities:
            for agent in self._agents.values():
                if agent.agent_id in seen:
                    continue
                if cap in agent.capabilities and agent.is_alive:
                    results.append(agent)
                    seen.add(agent.agent_id)
        return results

    def get_agent(self, agent_id: str) -> Optional[AgentRegistration]:
        agent = self._agents.get(agent_id)
        return agent if (agent and agent.is_alive) else None

    def list_all(self) -> List[AgentRegistration]:
        return [a for a in self._agents.values() if a.is_alive]

    def list_all_raw(self) -> List[Dict[str, Any]]:
        """Serialisable version for API responses."""
        return [a.to_dict() for a in self._agents.values()]


# ── Module-level singleton ─────────────────────────────────────────────────────

agent_registry = AgentRegistry.get_instance()
