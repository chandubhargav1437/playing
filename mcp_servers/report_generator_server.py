"""
MedFlow AI - Report Generator MCP Server (SSE, port 8005)
===========================================================
Capabilities: report_generation, clinical_summarization

MCP Tools:
    generate_report(patient_data, lab_results, risks, warnings)  → Markdown report

MCP Resources:
    medflow://report/latest  → most recently generated clinical report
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

from mcp_servers.llm_factory import get_llm

PORT = 8005
AGENT_ID = "report_generator"
CAPABILITIES = ["report_generation", "clinical_summarization"]

mcp = FastMCP("medflow-report-generator", host="0.0.0.0", port=PORT)

# ── Resource cache ─────────────────────────────────────────────────────────────
_latest_report: str = ""

# ── LLM prompt ─────────────────────────────────────────────────────────────────
REPORT_GENERATOR_PROMPT = """\
You are the REPORT GENERATOR AGENT for MedFlow AI.
Synthesise ALL agent outputs into a clear, professional clinical summary report.

REPORT STRUCTURE:
  1. Patient Overview      (demographics, chief complaint)
  2. Clinical Findings     (symptoms, vitals)
  3. Laboratory Results    (abnormal values marked [CRITICAL] or [ABNORMAL])
  4. Risk Assessment       (each risk with confidence score and explanation)
  5. Recommendations       (specific, actionable next steps)
  6. Data Limitations      (missing data or quality issues)

WRITING RULES:
  - Write for physicians; use appropriate medical terminology
  - Be concise but complete
  - Mark critical findings with [CRITICAL]
  - Include confidence scores next to each risk
  - Make all recommendations specific and actionable

AVAILABLE DATA:
Patient Data:      {patient_data}
Lab Results:       {lab_results}
Risks Detected:    {risks}
Warnings:          {warnings}

Generate a professional clinical summary report in Markdown format.
"""


def _fallback_report(
    patient_data: dict,
    lab_results: dict,
    risks: list,
    warnings: list,
) -> str:
    """Minimal Markdown report when LLM is unavailable."""
    lines = ["# MedFlow AI — Clinical Summary Report\n"]

    lines.append("## Patient Overview")
    if patient_data.get("status") == "success":
        lines.append(f"- **Patient ID**: {patient_data.get('patient_id', 'N/A')}")
        lines.append(f"- **Age**: {patient_data.get('age', 'N/A')}")
        lines.append(f"- **Sex**: {patient_data.get('sex', 'N/A')}")
        lines.append(f"- **Chief Complaint**: {patient_data.get('chief_complaint', 'N/A')}")
    else:
        lines.append("*Patient data not available.*")

    lines.append("\n## Laboratory Results")
    if lab_results.get("status") == "success":
        for item in lab_results.get("critical", []):
            lines.append(
                f"- **[CRITICAL]** {item['test']}: {item['value']} "
                f"{item.get('unit', '')} (range: {item.get('normal_range', '?')})"
            )
        for item in lab_results.get("abnormal", []):
            lines.append(
                f"- **[ABNORMAL]** {item['test']}: {item['value']} {item.get('unit', '')} "
                f"({item['status']}, range: {item.get('normal_range', '?')})"
            )
    else:
        lines.append("*Lab data not available.*")

    lines.append("\n## Risk Assessment")
    if risks:
        for r in risks:
            lines.append(f"### {r.get('risk', 'Unknown')}")
            lines.append(f"- **Confidence**: {r.get('confidence', 0):.0%}")
            lines.append(f"- **Explanation**: {r.get('explanation', 'N/A')}")
            lines.append(f"- **Recommendation**: {r.get('recommendation', 'N/A')}")
    else:
        lines.append("*No significant risks detected.*")

    if warnings:
        lines.append("\n## Data Limitations")
        for w in warnings:
            lines.append(f"- {w}")

    return "\n".join(lines)


# ── Health endpoint (FIX 3) ────────────────────────────────────────────────────

@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── MCP Tool ───────────────────────────────────────────────────────────────────

@mcp.tool()
def generate_report(
    patient_data: dict,
    lab_results: dict,
    risks: list,
    warnings: list,
) -> str:
    """
    Synthesise all agent outputs into a professional Markdown clinical report.
    """
    global _latest_report

    prompt = REPORT_GENERATOR_PROMPT.format(
        patient_data=json.dumps(patient_data, indent=2, default=str)[:4000],
        lab_results=json.dumps(lab_results, indent=2, default=str)[:4000],
        risks=json.dumps(risks, indent=2, default=str)[:3000],
        warnings=json.dumps(warnings, default=str),
    )

    try:
        response = get_llm().invoke(prompt)
        report = response.content
        logger.info(f"[ReportGenerator] Report ready ({len(report)} chars)")

    except Exception as e:
        logger.error(f"[ReportGenerator] LLM failed: {type(e).__name__}: {e} — using fallback")
        report = _fallback_report(patient_data, lab_results, risks, warnings)

    _latest_report = report
    return json.dumps({"report": report, "status": "success"})


# ── MCP Resource ───────────────────────────────────────────────────────────────

@mcp.resource("medflow://report/latest")
def get_latest_report() -> str:
    """Returns the most recently generated clinical report."""
    return json.dumps({"report": _latest_report})


# ── Registry + Heartbeat ───────────────────────────────────────────────────────

async def _register_with_registry() -> None:
    try:
        from registry.agent_registry import agent_registry
        agent_registry.register(agent_id=AGENT_ID, capabilities=CAPABILITIES, port=PORT)
        logger.info(f"[{AGENT_ID}] Registered in SQLite registry")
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
