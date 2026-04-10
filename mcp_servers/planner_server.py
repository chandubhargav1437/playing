"""
MedFlow AI - Planner MCP Server (SSE, port 8001)
==================================================
Capabilities: planning, dag_generation

MCP Tools:
    generate_task_dag(available_inputs)  → Task DAG JSON (capability-only, no agent names)

MCP Resources:
    medflow://planner/latest_dag  → most recently generated DAG

On startup:
    - Registers directly in SQLite registry (shared across processes)
    - Starts heartbeat_loop() background task
    - Exposes /health GET endpoint via FastMCP.custom_route (no FastAPI needed)
"""

import asyncio
import json
import logging
import os
import sys

import httpx
from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

# Ensure project root is on path when run as subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-7s │ %(name)s │ %(message)s",
)
logger = logging.getLogger(__name__)

from core.task_dag import PLANNER_DAG_PROMPT, build_dag_from_llm_response, build_fallback_dag
from mcp_servers.llm_factory import get_llm

PORT = 8001
AGENT_ID = "planner"
CAPABILITIES = ["planning", "dag_generation"]
REGISTRY_URL = "http://localhost:8000"

mcp = FastMCP("medflow-planner", host="0.0.0.0", port=PORT)

# ── In-process state (resource cache) ─────────────────────────────────────────
_latest_dag: dict = {}


# ── Health endpoint (FIX 3) — uses FastMCP.custom_route (no FastAPI needed) ───

@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── MCP Tool ───────────────────────────────────────────────────────────────────

@mcp.tool()
def generate_task_dag(available_inputs: dict) -> str:
    """
    Analyze available input files and generate a capability-based Task DAG.

    Args:
        available_inputs: dict with keys 'pdf', 'excel', 'notes' (truthy = present)

    Returns:
        JSON string containing the Task DAG with capability-only task definitions.
        The DAG never references specific agent names.
    """
    global _latest_dag

    input_summary_parts = []
    if available_inputs.get("pdf"):
        input_summary_parts.append("- PDF medical report is available")
    if available_inputs.get("excel"):
        input_summary_parts.append("- Excel lab results file is available")
    if available_inputs.get("notes"):
        input_summary_parts.append("- Doctor's clinical notes are available")

    if not input_summary_parts:
        return json.dumps({
            "error": "No input files provided",
            "tasks": [],
            "planning_reasoning": "Cannot plan without input data",
        })

    input_summary = "\n".join(input_summary_parts)
    prompt = PLANNER_DAG_PROMPT.format(input_summary=input_summary)

    try:
        response = get_llm().invoke(prompt)
        content = response.content.strip()

        if content.startswith("```"):
            lines = [l for l in content.split("\n") if not l.strip().startswith("```")]
            content = "\n".join(lines)

        llm_result = json.loads(content)
        dag = build_dag_from_llm_response(available_inputs, llm_result)
        result = dag.model_dump()

        logger.info(
            f"[Planner] DAG generated: {len(dag.tasks)} tasks | "
            f"reasoning: {dag.planning_reasoning}"
        )

    except Exception as e:
        logger.warning(f"[Planner] LLM failed ({e}), using fallback DAG")
        dag = build_fallback_dag(available_inputs)
        result = dag.model_dump()

    _latest_dag = result
    return json.dumps(result)


# ── MCP Resource ───────────────────────────────────────────────────────────────

@mcp.resource("medflow://planner/latest_dag")
def get_latest_dag() -> str:
    """Returns the most recently generated Task DAG as JSON."""
    return json.dumps(_latest_dag)


# ── Registry helpers (FIX 9) ──────────────────────────────────────────────────

def _auth_headers() -> dict:
    return {"X-Agent-Secret": os.getenv("AGENT_SECRET", "")}


async def _register_with_registry() -> None:
    """Register directly in SQLite (shared DB — no HTTP server needed)."""
    try:
        from registry.agent_registry import agent_registry
        agent_registry.register(
            agent_id=AGENT_ID,
            capabilities=CAPABILITIES,
            port=PORT,
        )
        logger.info(f"[{AGENT_ID}] ✅ Registered in SQLite registry")
    except Exception as exc:
        logger.error(f"[{AGENT_ID}] Registry registration failed: {exc}")


# ── Heartbeat background task (FIX 4) ─────────────────────────────────────────

async def heartbeat_loop() -> None:
    """Update registry heartbeat every 30 seconds (best-effort, never crash)."""
    await asyncio.sleep(10)  # let server fully start first
    while True:
        try:
            from registry.agent_registry import agent_registry
            agent_registry.heartbeat(AGENT_ID)
            logger.debug(f"[{AGENT_ID}] 💓 Heartbeat sent")
        except Exception:
            pass
        await asyncio.sleep(30)


# ── Entry point ────────────────────────────────────────────────────────────────

async def _run_server():
    """Register, start heartbeat, then run MCP SSE server."""
    await _register_with_registry()
    asyncio.create_task(heartbeat_loop())
    await mcp.run_sse_async()


if __name__ == "__main__":
    logger.info(f"[{AGENT_ID}] Starting MCP server on port {PORT} (SSE transport)")
    asyncio.run(_run_server())
