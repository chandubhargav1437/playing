"""
MedFlow AI - Agent Registry Service (SQLite-backed)
=====================================================
Agents register on startup, heartbeat every 30 s, deregister on shutdown.
The Planner queries by CAPABILITY — it never references an agent by name.

Storage: SQLite (registry.db at project root) — shared across ALL processes
automatically. No _bootstrap_registry() hack needed.

Schema:
    CREATE TABLE IF NOT EXISTS agents (
        agent_id    TEXT PRIMARY KEY,
        capabilities TEXT,   -- JSON array stored as string
        port        INTEGER,
        sse_url     TEXT,
        last_heartbeat REAL
    )

Discovery API:
    register(agent_id, capabilities, port, sse_url)
    heartbeat(agent_id)
    is_live(agent_id)
    deregister(agent_id)
    query(capabilities)                   → agents with ALL listed capabilities
    query_any(capabilities)               → agents with ANY listed capability
    get_agents_for_capability(capability) → all live agents with that capability
    get_agent(agent_id)                   → single lookup
    list_all()                            → all live agents (AgentRegistration objects)
    get_all_agents()                      → all rows as dicts

HTTP Endpoints (FastAPI — may be mounted on port 8000):
    POST /registry/heartbeat  — X-Agent-Secret required
    POST /registry/register   — X-Agent-Secret required
    GET  /registry/agents     — list all registered agents
"""

import json
import logging
import os
import sqlite3
import time
from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse
from starlette.routing import Route

load_dotenv()
logger = logging.getLogger(__name__)

# ── Constants ──────────────────────────────────────────────────────────────────

# An agent is considered dead if it hasn't heartbeated within this window
TTL_SECONDS: float = 90.0
# Stricter 60-second TTL for is_live() (used by orchestrator's agent selection)
IS_LIVE_TTL: float = 60.0

# SQLite DB path — sits at project root so all processes share the same file
_DB_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "registry.db",
)


# ── Registration record (in-memory view of a DB row) ──────────────────────────

@dataclass
class AgentRegistration:
    agent_id: str
    capabilities: List[str]
    port: int
    host: str = "localhost"
    registered_at: float = field(default_factory=time.time)
    last_heartbeat: float = field(default_factory=time.time)
    metadata: Dict[str, Any] = field(default_factory=dict)

    @property
    def is_alive(self) -> bool:
        return (time.time() - self.last_heartbeat) < TTL_SECONDS

    @property
    def sse_url(self) -> str:
        return f"http://{self.host}:{self.port}/sse"

    def to_dict(self) -> Dict[str, Any]:
        return {
            "agent_id":      self.agent_id,
            "capabilities":  self.capabilities,
            "host":          self.host,
            "port":          self.port,
            "sse_url":       self.sse_url,
            "is_alive":      self.is_alive,
            "registered_at": self.registered_at,
            "last_heartbeat": self.last_heartbeat,
            "metadata":      self.metadata,
        }


# ── SQLite helpers ─────────────────────────────────────────────────────────────

def _get_conn() -> sqlite3.Connection:
    """Open (or reuse) a SQLite connection with check_same_thread=False."""
    conn = sqlite3.connect(_DB_PATH, check_same_thread=False)
    conn.row_factory = sqlite3.Row
    return conn


def _ensure_schema(conn: sqlite3.Connection) -> None:
    conn.execute("""
        CREATE TABLE IF NOT EXISTS agents (
            agent_id       TEXT PRIMARY KEY,
            capabilities   TEXT,
            port           INTEGER,
            sse_url        TEXT,
            last_heartbeat REAL
        )
    """)
    conn.commit()


def _row_to_registration(row: sqlite3.Row) -> AgentRegistration:
    capabilities = json.loads(row["capabilities"] or "[]")
    sse_url = row["sse_url"] or f"http://localhost:{row['port']}/sse"
    # Derive host from sse_url
    try:
        host = sse_url.split("//")[1].split(":")[0]
    except Exception:
        host = "localhost"
    return AgentRegistration(
        agent_id=row["agent_id"],
        capabilities=capabilities,
        port=row["port"],
        host=host,
        last_heartbeat=row["last_heartbeat"] or time.time(),
    )


# ── Registry ───────────────────────────────────────────────────────────────────

class AgentRegistry:
    """
    SQLite-backed agent registry with TTL-based liveness tracking.
    Uses check_same_thread=False — safe for Streamlit multi-thread access.
    Each method opens its own connection to avoid cross-thread issues.
    """

    _instance: Optional["AgentRegistry"] = None

    def __init__(self) -> None:
        # Initialise schema on first use
        conn = _get_conn()
        try:
            _ensure_schema(conn)
        finally:
            conn.close()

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
        sse_url: str = "",
        metadata: Optional[Dict[str, Any]] = None,
    ) -> AgentRegistration:
        if not sse_url:
            sse_url = f"http://{host}:{port}/sse"
        caps_json = json.dumps(capabilities)
        now = time.time()

        conn = _get_conn()
        try:
            conn.execute(
                """
                INSERT OR REPLACE INTO agents
                    (agent_id, capabilities, port, sse_url, last_heartbeat)
                VALUES (?, ?, ?, ?, ?)
                """,
                (agent_id, caps_json, port, sse_url, now),
            )
            conn.commit()
        finally:
            conn.close()

        logger.info(
            f"[Registry] ✅ Registered: {agent_id} | "
            f"capabilities={capabilities} | port={port}"
        )
        return AgentRegistration(
            agent_id=agent_id,
            capabilities=capabilities,
            port=port,
            host=host,
            last_heartbeat=now,
            metadata=metadata or {},
        )

    def heartbeat(self, agent_id: str) -> bool:
        """Update last_heartbeat timestamp. Returns True if agent exists."""
        conn = _get_conn()
        try:
            cur = conn.execute(
                "UPDATE agents SET last_heartbeat = ? WHERE agent_id = ?",
                (time.time(), agent_id),
            )
            conn.commit()
            if cur.rowcount > 0:
                logger.debug(f"[Registry] 💓 Heartbeat: {agent_id}")
                return True
            logger.warning(f"[Registry] Heartbeat from unknown agent: {agent_id}")
            return False
        finally:
            conn.close()

    def is_live(self, agent_id: str) -> bool:
        """Returns True only if (time.time() - last_heartbeat) < IS_LIVE_TTL (60s)."""
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT last_heartbeat FROM agents WHERE agent_id = ?",
                (agent_id,),
            ).fetchone()
        finally:
            conn.close()

        if row is None:
            return False
        return (time.time() - row["last_heartbeat"]) < IS_LIVE_TTL

    def deregister(self, agent_id: str) -> None:
        conn = _get_conn()
        try:
            conn.execute("DELETE FROM agents WHERE agent_id = ?", (agent_id,))
            conn.commit()
        finally:
            conn.close()
        logger.info(f"[Registry] ❌ Deregistered: {agent_id}")

    # ── Discovery ──────────────────────────────────────────────────────────────

    def _all_live_rows(self) -> List[AgentRegistration]:
        """Fetch all rows from DB and return those within TTL_SECONDS."""
        cutoff = time.time() - TTL_SECONDS
        conn = _get_conn()
        try:
            rows = conn.execute(
                "SELECT * FROM agents WHERE last_heartbeat > ?", (cutoff,)
            ).fetchall()
        finally:
            conn.close()
        return [_row_to_registration(r) for r in rows]

    def query(self, capabilities: List[str]) -> List[AgentRegistration]:
        """Return all ALIVE agents that possess ALL listed capabilities."""
        return [
            a for a in self._all_live_rows()
            if all(cap in a.capabilities for cap in capabilities)
        ]

    def query_any(self, capabilities: List[str]) -> List[AgentRegistration]:
        """Return alive agents that have ANY of the listed capabilities."""
        seen: set = set()
        results = []
        for cap in capabilities:
            for a in self._all_live_rows():
                if a.agent_id not in seen and cap in a.capabilities:
                    results.append(a)
                    seen.add(a.agent_id)
        return results

    def get_agents_for_capability(self, capability: str) -> List[AgentRegistration]:
        """Return ALL live agents with the given capability (FIX 7)."""
        return [a for a in self._all_live_rows() if capability in a.capabilities]

    def get_agent(self, agent_id: str) -> Optional[AgentRegistration]:
        conn = _get_conn()
        try:
            row = conn.execute(
                "SELECT * FROM agents WHERE agent_id = ?", (agent_id,)
            ).fetchone()
        finally:
            conn.close()
        if row is None:
            return None
        reg = _row_to_registration(row)
        return reg if reg.is_alive else None

    def list_all(self) -> List[AgentRegistration]:
        return self._all_live_rows()

    def get_all_agents(self) -> List[Dict[str, Any]]:
        """Return all rows (including dead agents) as plain dicts."""
        conn = _get_conn()
        try:
            rows = conn.execute("SELECT * FROM agents").fetchall()
        finally:
            conn.close()
        return [
            {
                "agent_id":       row["agent_id"],
                "capabilities":   json.loads(row["capabilities"] or "[]"),
                "port":           row["port"],
                "sse_url":        row["sse_url"],
                "last_heartbeat": row["last_heartbeat"],
                "is_alive": (time.time() - (row["last_heartbeat"] or 0)) < TTL_SECONDS,
            }
            for row in rows
        ]

    def list_all_raw(self) -> List[Dict[str, Any]]:
        """Serialisable version for API responses — alias for get_all_agents()."""
        return self.get_all_agents()


# ── Module-level singleton ─────────────────────────────────────────────────────

agent_registry = AgentRegistry.get_instance()


# ── Auth helper ───────────────────────────────────────────────────────────────

def _verify_agent_secret(request: Request) -> bool:
    """Verify X-Agent-Secret header matches AGENT_SECRET env var."""
    expected = os.getenv("AGENT_SECRET", "")
    if not expected:
        return True  # no secret configured — allow all (dev mode)
    actual = request.headers.get("X-Agent-Secret", "")
    return actual == expected


# ── FastAPI HTTP endpoints ─────────────────────────────────────────────────────

def create_registry_app() -> Starlette:
    """Create a Starlette app exposing registry HTTP endpoints on port 8000."""
    # Build routes list first, then construct Starlette app
    routes = []

    async def registry_heartbeat(request: Request) -> JSONResponse:
        if not _verify_agent_secret(request):
            return JSONResponse({"error": "Unauthorized"}, status_code=401)
        body = await request.json()
        agent_id = body.get("agent_id", "")
        if agent_registry.heartbeat(agent_id):
            return JSONResponse({"status": "ok", "agent_id": agent_id}, status_code=200)
        return JSONResponse({"error": f"Unknown agent: {agent_id}"}, status_code=404)

    async def registry_register(request: Request) -> JSONResponse:
        if not _verify_agent_secret(request):
            return JSONResponse({"error": "Unauthorized"}, status_code=401)
        body = await request.json()
        reg = agent_registry.register(
            agent_id=body.get("agent_id", ""),
            capabilities=body.get("capabilities", []),
            port=body.get("port", 0),
            host=body.get("host", "localhost"),
            sse_url=body.get("sse_url", ""),
            metadata=body.get("metadata", {}),
        )
        return JSONResponse(reg.to_dict(), status_code=200)

    async def registry_list_agents(request: Request) -> JSONResponse:
        return JSONResponse(agent_registry.get_all_agents())

    async def health(request: Request) -> JSONResponse:
        return JSONResponse({"status": "ok", "service": "registry", "port": 8000})

    # NEW: Supervisor Status Route 
    async def supervisor_status(request: Request) -> JSONResponse:
        import main
        if not getattr(main, "_supervisor", None):
            return JSONResponse({"error": "Supervisor not running"}, status_code=503)
        return JSONResponse({"agents": main._supervisor.get_status()})

    app = Starlette(routes=[
        Route("/registry/heartbeat", registry_heartbeat, methods=["POST"]),
        Route("/registry/register",  registry_register,  methods=["POST"]),
        Route("/registry/agents",    registry_list_agents, methods=["GET"]),
        Route("/health",             health,             methods=["GET"]),
        Route("/supervisor/status",  supervisor_status,  methods=["GET"]), # Integrated from spec
    ])
    return app


# ── Standalone entry point ─────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn
    logging.basicConfig(level=logging.INFO)
    app = create_registry_app()
    logger.info(f"[Registry] Starting on port 8000 | DB: {_DB_PATH}")
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
