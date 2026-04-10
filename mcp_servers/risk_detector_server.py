"""
MedFlow AI - Risk Detector MCP Server (SSE, port 8004)
========================================================
Capabilities: risk_detection, clinical_reasoning

MCP Tools:
    detect_risks(patient_data, lab_results, notes)  → risk flags JSON

MCP Resources:
    medflow://risks/latest  → most recent risk assessment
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

PORT = 8004
AGENT_ID = "risk_detector"
CAPABILITIES = ["risk_detection", "clinical_reasoning"]

mcp = FastMCP("medflow-risk-detector", host="0.0.0.0", port=PORT)

# ── Resource cache ─────────────────────────────────────────────────────────────
_latest_risks: dict = {}

# ── LLM prompt ─────────────────────────────────────────────────────────────────
RISK_DETECTION_PROMPT = """\
You are the RISK DETECTION AGENT for MedFlow AI.
Analyze ALL available clinical data and identify health risks with confidence scores.

CONDITIONS TO EVALUATE:
  Type 2 Diabetes     (glucose, HbA1c, BMI, symptoms, family history)
  Hypertension        (BP readings, medical history, lifestyle)
  Cardiovascular Risk (cholesterol, BP, smoking, BMI)
  Kidney Disease      (creatinine, eGFR, blood pressure)
  Metabolic Syndrome  (3+ of: obesity, high BP, high glucose, high TG, low HDL)
  Anemia              (hemoglobin, fatigue, pallor symptoms)

CONFIDENCE SCORING:
  0.0-0.3  Unlikely   (minimal evidence)
  0.3-0.5  Possible   (some indicators)
  0.5-0.7  Probable   (multiple indicators)
  0.7-0.9  Likely     (strong evidence)
  0.9-0.99 Very likely (overwhelming evidence)
  NEVER use 1.0

AVAILABLE DATA:
Patient Info:   {patient_data}
Lab Results:    {lab_results}
Doctor Notes:   {notes}

Respond with ONLY valid JSON (no markdown fences):
{{
  "risk_flags": [
    {{
      "risk": "Condition Name",
      "confidence": 0.0,
      "confidence_reason": "Why this confidence level",
      "explanation": "Which data points triggered this risk",
      "severity": "low|moderate|high|critical",
      "recommendation": "Specific actionable next step",
      "indicators": [
        {{"type": "lab|symptom|history|lifestyle", "detail": "specific finding", "strength": "weak|moderate|strong"}}
      ]
    }}
  ],
  "overall_risk_level": "LOW|MODERATE|HIGH|CRITICAL",
  "data_quality_note": "Comment on data completeness"
}}
"""


def _fallback_risk_detection(lab_results: dict) -> list:
    """Simple rule-based risk detection when LLM is unavailable."""
    risks = []
    for category in ("critical", "abnormal"):
        for item in lab_results.get(category, []):
            key = item.get("standard_key", "")
            val = item.get("value", 0)

            if "glucose" in key and val > 126:
                risks.append({
                    "risk": "Type 2 Diabetes",
                    "confidence": min(0.5 + (val - 126) / 200, 0.95),
                    "confidence_reason": f"Glucose {val} exceeds diabetic threshold 126 mg/dL",
                    "explanation": f"Fasting glucose {val} mg/dL is above diabetic threshold",
                    "severity": "high" if val > 200 else "moderate",
                    "recommendation": "Order HbA1c; consult endocrinologist",
                    "indicators": [{"type": "lab", "detail": f"Glucose: {val}", "strength": "strong"}],
                })
            if key == "bp_systolic" and val >= 140:
                risks.append({
                    "risk": "Hypertension",
                    "confidence": min(0.5 + (val - 140) / 100, 0.90),
                    "confidence_reason": f"Systolic BP {val} ≥ 140 mmHg",
                    "explanation": f"Systolic BP {val} mmHg indicates hypertension",
                    "severity": "high" if val >= 180 else "moderate",
                    "recommendation": "Anti-hypertensive medication; lifestyle modifications",
                    "indicators": [{"type": "lab", "detail": f"BP systolic: {val}", "strength": "strong"}],
                })
    return risks


# ── Health endpoint (FIX 3) ────────────────────────────────────────────────────

@mcp.custom_route("/health", methods=["GET"])
async def health_check(request: Request) -> JSONResponse:
    return JSONResponse({"status": "ok", "agent": AGENT_ID, "port": PORT})


# ── MCP Tool ───────────────────────────────────────────────────────────────────

@mcp.tool()
def detect_risks(
    patient_data: dict,
    lab_results: dict,
    notes: str = "",
) -> str:
    """
    Evaluate combined clinical data and identify health risks with confidence scores.
    """
    global _latest_risks

    pd_status = patient_data.get("status", "")
    lr_status = lab_results.get("status", "")
    if pd_status in ("skipped", "error") and lr_status in ("skipped", "error") and not notes:
        result = {
            "risk_flags": [],
            "overall_risk_level": "UNKNOWN",
            "data_quality_note": "Insufficient data for risk analysis",
        }
        _latest_risks = result
        return json.dumps(result)

    patient_json = json.dumps(patient_data, indent=2, default=str)[:4000]
    lab_json = json.dumps(lab_results, indent=2, default=str)[:4000]
    notes_text = (notes or "Not available")[:2000]

    prompt = RISK_DETECTION_PROMPT.format(
        patient_data=patient_json,
        lab_results=lab_json,
        notes=notes_text,
    )

    try:
        response = get_llm().invoke(prompt)
        content = response.content.strip()
        if content.startswith("```"):
            lines = [l for l in content.split("\n") if not l.strip().startswith("```")]
            content = "\n".join(lines)
        result = json.loads(content)

        n_risks = len(result.get("risk_flags", []))
        logger.info(
            f"[RiskDetector] {n_risks} risks detected — "
            f"overall={result.get('overall_risk_level', '?')}"
        )

    except Exception as e:
        logger.error(f"[RiskDetector] LLM failed: {type(e).__name__}: {e} — using rule fallback")
        fallback_risks = _fallback_risk_detection(lab_results)
        result = {
            "risk_flags": fallback_risks,
            "overall_risk_level": "HIGH" if fallback_risks else "LOW",
            "data_quality_note": f"LLM unavailable ({e}); rule-based fallback used",
        }

    _latest_risks = result
    return json.dumps(result)


# ── MCP Resource ───────────────────────────────────────────────────────────────

@mcp.resource("medflow://risks/latest")
def get_latest_risks() -> str:
    """Returns the most recent risk assessment result."""
    return json.dumps(_latest_risks)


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
