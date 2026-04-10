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

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
logger = logging.getLogger(__name__)

from mcp_servers.shared_tools import analyze_lab_excel

PORT = 8003
AGENT_ID = "lab_analyzer"
CAPABILITIES = ["lab_analysis", "reference_range_checking"]

mcp = FastMCP("medflow-lab-analyzer", host="0.0.0.0", port=PORT)

# ── Resource cache ─────────────────────────────────────────────────────────────
_latest_lab_results: dict = {}


# ── MCP Tool ───────────────────────────────────────────────────────────────────

@mcp.tool()
def analyze_lab_results(excel_path: str) -> str:
    """
    Read lab data from an Excel file and compare against clinical reference ranges.

    Args:
        excel_path: Absolute path to the Excel (.xlsx/.xls) file on disk.

    Returns:
        JSON string with:
          status      - "success" | "error" | "skipped"
          total_tests - count of tests parsed
          critical    - list of critical-value findings
          abnormal    - list of abnormal (high/low) findings
          normal      - list of in-range findings
          all_values  - dict of all parsed test values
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


# ── FastAPI health endpoint (FIX 3) ───────────────────────────────────────────

health_app = FastAPI()


@health_app.get("/health")
async def health_check():
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── Heartbeat background task (FIX 4) ─────────────────────────────────────────

async def heartbeat_loop():
    """POST heartbeat to registry every 30 seconds (best-effort, never crash)."""
    await asyncio.sleep(5)
    while True:
        try:
            async with httpx.AsyncClient(timeout=5.0) as client:
                await client.post(
                    "http://localhost:8000/registry/heartbeat",
                    json={"agent_id": AGENT_ID, "port": PORT},
                    headers={"X-Agent-Secret": os.getenv("AGENT_SECRET", "")},
                )
        except Exception:
            pass
        await asyncio.sleep(30)


# ── Entry point ────────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import uvicorn

    mcp_app = mcp.sse_app()
    mcp_app.mount("/", health_app)

    @mcp_app.on_event("startup")
    async def _on_startup():
        asyncio.create_task(heartbeat_loop())

    logger.info(f"[{AGENT_ID}] Starting MCP server on port {PORT} (SSE transport)")
    uvicorn.run(mcp_app, host="0.0.0.0", port=PORT, log_level="info")
