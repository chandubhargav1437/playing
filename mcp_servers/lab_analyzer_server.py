"""
MedFlow AI - Lab Analyzer MCP Server (SSE, port 8003)
=======================================================
Capabilities: lab_analysis, reference_range_checking

MCP Tools:
    analyze_lab_results(excel_path)  → structured lab findings JSON

MCP Resources:
    medflow://lab_results/latest     → most recent lab analysis
"""

import asyncio
import json
import logging
import os
import sys

from dotenv import load_dotenv
from mcp.server.fastmcp import FastMCP
from starlette.requests import Request
from starlette.responses import JSONResponse

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-7s │ %(name)s │ %(message)s",
)
logger = logging.getLogger(__name__)

from mcp_servers.shared_tools import analyze_lab_excel

PORT = 8003
AGENT_ID = "lab_analyzer"
CAPABILITIES = ["lab_analysis", "reference_range_checking"]

mcp = FastMCP("medflow-lab-analyzer", host="0.0.0.0", port=PORT)

# ── Resource cache ─────────────────────────────────────────────────────────────
_latest_lab_results: dict = {}


# ── Health endpoint (FIX 3) ────────────────────────────────────────────────────

@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── MCP Tool ───────────────────────────────────────────────────────────────────

@mcp.tool()
def analyze_lab_results(excel_path: str) -> str:
    """
    Read lab data from an Excel file and compare against clinical reference ranges.

    Args:
        excel_path: Absolute path to the Excel (.xlsx/.xls) file on disk.

    Returns:
        JSON string with status, critical/abnormal/normal findings, and all_values.
    """
    global _latest_lab_results

    if not excel_path or not os.path.exists(excel_path):
        result = {
            "status": "skipped",
            "reason": "No valid Excel path provided or file not found",
            "abnormal": [], "normal": [], "critical": [],
        }
        _latest_lab_results = result
        return json.dumps(result)

    lab_data = analyze_lab_excel(excel_path)

    n_crit = len(lab_data.get("critical", []))
    n_abn = len(lab_data.get("abnormal", []))
    n_norm = len(lab_data.get("normal", []))

    logger.info(
        f"[LabAnalyzer] Analysis complete — "
        f"{n_crit} critical | {n_abn} abnormal | {n_norm} normal"
    )

    _latest_lab_results = lab_data
    return json.dumps(lab_data)


# ── MCP Resource ───────────────────────────────────────────────────────────────

@mcp.resource("medflow://lab_results/latest")
def get_latest_lab_results() -> str:
    """Returns the most recently analyzed lab results."""
    return json.dumps(_latest_lab_results)


# ── Registry + Heartbeat ───────────────────────────────────────────────────────

async def _register_with_registry() -> None:
    try:
        from registry.agent_registry import agent_registry
        agent_registry.register(agent_id=AGENT_ID, capabilities=CAPABILITIES, port=PORT)
        logger.info(f"[{AGENT_ID}] ✅ Registered in SQLite registry")
    except Exception as exc:
        logger.error(f"[{AGENT_ID}] Registry registration failed: {exc}")


async def heartbeat_loop() -> None:
    await asyncio.sleep(10)
    while True:
        try:
            from registry.agent_registry import agent_registry
            agent_registry.heartbeat(AGENT_ID)
        except Exception:
            pass
        await asyncio.sleep(30)


# ── Entry point ────────────────────────────────────────────────────────────────

async def _run_server():
    await _register_with_registry()
    asyncio.create_task(heartbeat_loop())
    await mcp.run_sse_async()


if __name__ == "__main__":
    logger.info(f"[{AGENT_ID}] Starting MCP server on port {PORT} (SSE transport)")
    asyncio.run(_run_server())
