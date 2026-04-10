"""
MedFlow AI - A2A Message Bus
==============================
Async pub/sub using Python's built-in asyncio.Queue.
Zero shared memory between agents — all communication via typed messages.

Message Schema:
    message_id      : UUID auto-generated
    timestamp       : ISO-8601 UTC
    from_agent      : sender agent_id
    to_agent        : receiver agent_id or "broadcast"
    message_type    : task_request | task_response | error | heartbeat | status_update
    correlation_id  : UUID for request/response pairing & debugging
    payload         : arbitrary JSON dict
    context_window  : last N messages (capped at 10k tokens worth)
"""

import asyncio
import uuid
from datetime import datetime, timezone
from typing import Any, Dict, List, Literal, Optional

from pydantic import BaseModel, Field

# ── Type aliases ─────────────────────────────────────────────────────────────

MessageType = Literal[
    "task_request",
    "task_response",
    "error",
    "heartbeat",
    "status_update",
]


# ── Message model ─────────────────────────────────────────────────────────────

class A2AMessage(BaseModel):
    message_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    timestamp: str = Field(
        default_factory=lambda: datetime.now(timezone.utc).isoformat()
    )
    from_agent: str
    to_agent: str  # specific agent_id OR "broadcast"
    message_type: MessageType
    correlation_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    payload: Dict[str, Any] = Field(default_factory=dict)
    context_window: List[Dict[str, Any]] = Field(default_factory=list)

    def summary(self) -> str:
        return (
            f"[{self.message_type}] {self.from_agent} → {self.to_agent} "
            f"(corr={self.correlation_id[:8]})"
        )


# ── Message Bus ───────────────────────────────────────────────────────────────

class MessageBus:
    """
    Singleton async pub/sub message bus.

    Each agent gets its own asyncio.Queue.  Orchestrator publishes messages;
    agents subscribe by awaiting their queue.  All messages are appended to
    an append-only audit log for full correlation_id tracing.
    """

    _instance: Optional["MessageBus"] = None

    def __init__(self) -> None:
        self._queues: Dict[str, asyncio.Queue] = {}
        self._audit_log: List[A2AMessage] = []

    # ── Singleton access ──────────────────────────────────────────────────────

    @classmethod
    def get_instance(cls) -> "MessageBus":
        if cls._instance is None:
            cls._instance = cls()
        return cls._instance

    # ── Queue management ──────────────────────────────────────────────────────

    def _get_queue(self, agent_id: str) -> asyncio.Queue:
        if agent_id not in self._queues:
            self._queues[agent_id] = asyncio.Queue()
        return self._queues[agent_id]

    # ── Core pub/sub ──────────────────────────────────────────────────────────

    async def publish(self, message: A2AMessage) -> None:
        """Route a message to the target agent queue (or all if broadcast)."""
        self._audit_log.append(message)

        if message.to_agent == "broadcast":
            for queue in self._queues.values():
                await queue.put(message)
        else:
            await self._get_queue(message.to_agent).put(message)

    async def subscribe(
        self,
        agent_id: str,
        timeout: float = 30.0,
    ) -> Optional[A2AMessage]:
        """
        Block until a message arrives for *agent_id*, or timeout elapses.
        Returns None on timeout.
        """
        queue = self._get_queue(agent_id)
        try:
            return await asyncio.wait_for(queue.get(), timeout=timeout)
        except asyncio.TimeoutError:
            return None

    async def heartbeat(self, agent_id: str) -> None:
        """Agents call this every 30 s to signal liveness."""
        msg = A2AMessage(
            from_agent=agent_id,
            to_agent="orchestrator",
            message_type="heartbeat",
            payload={"agent_id": agent_id},
        )
        await self.publish(msg)

    # ── Observability ─────────────────────────────────────────────────────────

    def get_audit_log(self) -> List[A2AMessage]:
        """Return a copy of the full audit trail for debugging."""
        return list(self._audit_log)

    def get_audit_log_for_correlation(self, correlation_id: str) -> List[A2AMessage]:
        """Retrieve all messages associated with a specific correlation_id."""
        return [m for m in self._audit_log if m.correlation_id == correlation_id]

    def clear(self) -> None:
        """Reset the bus between test sessions."""
        self._queues.clear()
        self._audit_log.clear()


# ── Module-level singleton ────────────────────────────────────────────────────

message_bus = MessageBus.get_instance()
