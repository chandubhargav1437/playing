"""
MedFlow AI - Medical Reader MCP Server (SSE, port 8002)
=========================================================
Capabilities: pdf_extraction, patient_data_extraction

MCP Tools:
    extract_patient_data(pdf_path)  → structured patient JSON

MCP Resources:
    medflow://patient_data/latest   → most recent extraction result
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

from mcp_servers.shared_tools import extract_pdf_text
from mcp_servers.llm_factory import get_llm

PORT = 8002
AGENT_ID = "medical_reader"
CAPABILITIES = ["pdf_extraction", "patient_data_extraction"]

mcp = FastMCP("medflow-medical-reader", host="0.0.0.0", port=PORT)

# ── Resource cache ─────────────────────────────────────────────────────────────
_latest_patient_data: dict = {}

# ── LLM prompt ─────────────────────────────────────────────────────────────────
MEDICAL_READER_PROMPT = """\
You are the MEDICAL READER AGENT for MedFlow AI.
Extract structured clinical data from the patient medical report text below.

EXTRACT THESE FIELDS (use null if not found):
  patient_name, patient_id, age, sex, chief_complaint, symptoms (list with severity),
  vital_signs (BP/HR/temp/weight/height/BMI), medical_history, current_medications,
  allergies, family_history, lifestyle, risk_factors_noted

DOCUMENT TEXT:
{document_text}

Respond with ONLY valid JSON (no markdown fences):
{{
  "status": "success",
  "patient_name": null,
  "patient_id": null,
  "age": null,
  "sex": null,
  "chief_complaint": null,
  "symptoms": [{{"symptom": "", "severity": "mild|moderate|severe", "onset": ""}}],
  "vital_signs": {{"blood_pressure": null, "heart_rate": null, "temperature": null,
                   "weight": null, "height": null, "bmi": null}},
  "medical_history": [],
  "current_medications": [{{"drug": "", "dosage": "", "frequency": ""}}],
  "allergies": [],
  "family_history": [],
  "lifestyle": {{"smoking": null, "alcohol": null, "exercise": null, "diet": null}},
  "risk_factors_noted": [],
  "extraction_confidence": 0.0
}}
"""


# ── Health endpoint (FIX 3) ────────────────────────────────────────────────────

@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── MCP Tool ───────────────────────────────────────────────────────────────────

@mcp.tool()
def extract_patient_data(pdf_path: str) -> str:
    """
    Extract structured clinical data from a PDF medical report.

    Args:
        pdf_path: Absolute path to the PDF file on disk.

    Returns:
        JSON string with patient demographics, symptoms, vitals, medications,
        history, allergies, lifestyle, and extraction confidence score.
    """
    global _latest_patient_data

    if not pdf_path or not os.path.exists(pdf_path):
        result = {
            "status": "skipped",
            "reason": "No valid PDF path provided or file not found",
        }
        _latest_patient_data = result
        return json.dumps(result)

    with open(pdf_path, 'rb') as file:
        pdf_bytes = file.read()

    extraction_result = extract_pdf_text(pdf_bytes)

    if not extraction_result.get("success"):
        result = {
            "status": "error", 
            "reason": extraction_result.get("error_detail", "Unknown extraction error"),
            "extraction_method": extraction_result.get("extraction_method")
        }
        _latest_patient_data = result
        return json.dumps(result)

    raw_text = extraction_result.get("text", "")
    extraction_method = extraction_result.get("extraction_method")
    
    logger.info(f"[MedicalReader] Extracted {len(raw_text)} chars from PDF via {extraction_method}")

    prompt = MEDICAL_READER_PROMPT.format(document_text=raw_text[:8000])

    try:
        response = get_llm().invoke(prompt)
        content = response.content.strip()
        if content.startswith("```"):
            lines = [l for l in content.split("\n") if not l.strip().startswith("```")]
            content = "\n".join(lines)
        patient_data = json.loads(content)
        patient_data["status"] = "success"
        patient_data["extraction_method"] = extraction_method

        if extraction_method == "ocr":
            patient_data["warning"] = extraction_result.get("warning", "OCR extraction — verify critical values manually")

        confidence = patient_data.get("extraction_confidence", 0.0)
        logger.info(
            f"[MedicalReader] Extraction complete — confidence={confidence:.0%}, "
            f"symptoms={len(patient_data.get('symptoms', []))}"
        )

    except Exception as e:
        logger.error(f"[MedicalReader] LLM failed: {type(e).__name__}: {e}")
        patient_data = {
            "status": "error",
            "reason": str(e),
            "raw_text_preview": raw_text[:400],
            "extraction_method": extraction_method
        }

    _latest_patient_data = patient_data
    return json.dumps(patient_data)


# ── MCP Resource ───────────────────────────────────────────────────────────────

@mcp.resource("medflow://patient_data/latest")
def get_latest_patient_data() -> str:
    """Returns the most recently extracted patient data record."""
    return json.dumps(_latest_patient_data)


# ── Registry + Heartbeat ───────────────────────────────────────────────────────

async def _register_with_registry() -> None:
    try:
        from registry.agent_registry import agent_registry
        agent_registry.register(agent_id=AGENT_ID, capabilities=CAPABILITIES, port=PORT)
        logger.info(f"[{AGENT_ID}] Registered in SQLite registry")
    except Exception as exc:
        logger.error(f"[{AGENT_ID}] Registry registration failed: {exc}")


async def heartbeat_loop() -> None:
    """Update registry heartbeat every 30 seconds (best-effort, never crash)."""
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
