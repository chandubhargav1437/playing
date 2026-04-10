"""
MedFlow AI - Planner MCP Server (SSE, port 8001)
==================================================
Capabilities: planning, dag_generation

MCP Tools:
    generate_task_dag(available_inputs)  → Task DAG JSON (capability-only, no agent names)

MCP Resources:
    medflow://planner/latest_dag  → most recently generated DAG
"""

import asyncio
import json
import logging
import os
import sys

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP

# Ensure project root is on path when run as subprocess
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
logger = logging.getLogger(__name__)

from core.task_dag import PLANNER_DAG_PROMPT, build_dag_from_llm_response, build_fallback_dag
from mcp_servers.llm_factory import get_llm

PORT = 8001
AGENT_ID = "planner"
CAPABILITIES = ["planning", "dag_generation"]

mcp = FastMCP("medflow-planner", host="0.0.0.0", port=PORT)

# ── In-process state (resource cache) ─────────────────────────────────────────
_latest_dag: dict = {}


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

        # Strip code fences if LLM wrapped in markdown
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


# ── FastAPI health endpoint (FIX 3) ───────────────────────────────────────────

health_app = FastAPI()


@health_app.get("/health")
async def health_check():
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── Heartbeat background task (FIX 4) ─────────────────────────────────────────

async def heartbeat_loop():
    """POST heartbeat to registry every 30 seconds (best-effort, never crash)."""
    await asyncio.sleep(5)  # initial delay to let registry start
    while True:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    "http://localhost:8000/registry/heartbeat",
                    json={"agent_id": AGENT_ID, "port": PORT},
                    headers={"X-Agent-Secret": os.getenv("AGENT_SECRET", "")},
                )
        except Exception:
            pass  # best-effort — never crash the agent
        await asyncio.sleep(30)


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    # Mount health endpoint on the same ASGI app
    mcp_app = mcp.sse_app()
    mcp_app.mount("/", health_app)

    # Start heartbeat as background task
    @mcp_app.on_event("startup")
    async def _on_startup():
        asyncio.create_task(heartbeat_loop())

    logger.info(f"[{AGENT_ID}] Starting MCP server on port {PORT} (SSE transport)")
    uvicorn.run(mcp_app, host="0.0.0.0", port=PORT, log_level="info")
