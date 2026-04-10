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

import httpx
from dotenv import load_dotenv
from fastapi import FastAPI
from fastapi.responses import JSONResponse
from mcp.server.fastmcp import FastMCP

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

load_dotenv()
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
  patient_id, age, sex, chief_complaint, symptoms (list with severity),
  vital_signs (BP/HR/temp/weight/height/BMI), medical_history, current_medications,
  allergies, family_history, lifestyle, risk_factors_noted

DOCUMENT TEXT:
{document_text}

Respond with ONLY valid JSON (no markdown fences):
{{
  "status": "success",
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

    # Step 1: Extract raw text via shared tool
    raw_text = extract_pdf_text(pdf_path)

    if raw_text.startswith("[ERROR]"):
        result = {"status": "error", "reason": raw_text}
        _latest_patient_data = result
        return json.dumps(result)

    logger.info(f"[MedicalReader] Extracted {len(raw_text)} chars from PDF")

    # Step 2: LLM structured extraction
    prompt = MEDICAL_READER_PROMPT.format(document_text=raw_text[:8000])

    try:
        response = get_llm().invoke(prompt)
        content = response.content.strip()
        if content.startswith("```"):
            lines = [l for l in content.split("\n") if not l.strip().startswith("```")]
            content = "\n".join(lines)
        patient_data = json.loads(content)
        patient_data["status"] = "success"

        confidence = patient_data.get("extraction_confidence", 0.0)
        logger.info(
            f"[MedicalReader] Extraction complete — confidence={confidence:.0%}, "
            f"symptoms={len(patient_data.get('symptoms', []))}"
        )

    except Exception as e:
        logger.error(f"[MedicalReader] LLM failed: {e}")
        patient_data = {
            "status": "error",
            "reason": str(e),
            "raw_text_preview": raw_text[:400],
        }

    _latest_patient_data = patient_data
    return json.dumps(patient_data)


# ── MCP Resource ───────────────────────────────────────────────────────────────

@mcp.resource("medflow://patient_data/latest")
def get_latest_patient_data() -> str:
    """Returns the most recently extracted patient data record."""
    return json.dumps(_latest_patient_data)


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
