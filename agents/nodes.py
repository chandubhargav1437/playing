"""
MedFlow AI - Agent Nodes
=========================
Each function is a LangGraph node that reads/writes to ClinicalState.
All agents communicate via shared state (A2A pattern).
"""

import json
import logging
import os
from typing import Dict, Any

from langchain_openai import ChatOpenAI
from dotenv import load_dotenv

from core.prompts import (
    PLANNER_PROMPT,
    MEDICAL_READER_PROMPT,
    RISK_DETECTION_PROMPT,
    REPORT_GENERATOR_PROMPT,
)
from agents.tools import extract_pdf_text, analyze_lab_excel

load_dotenv()
logger = logging.getLogger(__name__)

# Lazy LLM singleton — only created when first agent runs
_llm = None

def _get_llm() -> ChatOpenAI:
    """Return shared LLM instance, creating it on first call."""
    global _llm
    if _llm is None:
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise EnvironmentError(
                "OPENAI_API_KEY not set. Create a .env file with your key."
            )
        _llm = ChatOpenAI(model="gpt-4o", temperature=0.2, api_key=api_key)
    return _llm


def _safe_json_parse(text: str) -> Dict:
    """Parse JSON from LLM output, handling markdown code fences."""
    cleaned = text.strip()
    if cleaned.startswith("```"):
        # Remove ```json ... ``` wrapping
        lines = cleaned.split("\n")
        lines = [l for l in lines if not l.strip().startswith("```")]
        cleaned = "\n".join(lines)
    try:
        return json.loads(cleaned)
    except json.JSONDecodeError:
        # Last resort: find first { and last }
        start = cleaned.find("{")
        end = cleaned.rfind("}")
        if start != -1 and end != -1:
            return json.loads(cleaned[start : end + 1])
        raise


# =============================================================================
# NODE 1: PLANNER — Decides which agents to activate (LLM-driven)
# =============================================================================

def planner_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """
    Analyzes available inputs and dynamically decides which agents to run.
    Outputs a task list with priorities and reasons.
    """
    log = ["🧠 Planner: Analyzing available inputs..."]
    warnings = []

    input_files = state.get("input_files", {})

    # Build a summary of what's available
    available = []
    if input_files.get("pdf"):
        available.append("PDF medical report is available")
    if input_files.get("excel"):
        available.append("Excel lab results file is available")
    if input_files.get("notes"):
        available.append("Doctor's clinical notes are available")

    if not available:
        log.append("⚠️ Planner: No input files detected!")
        warnings.append("No input files were provided. Cannot perform analysis.")
        return {
            "tasks": [],
            "execution_log": log,
            "warnings": warnings,
        }

    input_summary = "\n".join(f"- {item}" for item in available)

    # Ask LLM to decide the workflow
    prompt = PLANNER_PROMPT.format(input_summary=input_summary)

    try:
        response = _get_llm().invoke(prompt)
        result = _safe_json_parse(response.content)
        tasks = result.get("tasks", [])
        reasoning = result.get("planning_reasoning", "")

        log.append(f"🧠 Planner: {reasoning}")
        for task in tasks:
            log.append(f"   📋 Scheduled: {task['agent']} (priority {task['priority']}) — {task.get('reason', '')}")

        logger.info(f"Planner decided: {[t['agent'] for t in tasks]}")

    except Exception as e:
        logger.error(f"Planner LLM failed: {e}")
        log.append(f"⚠️ Planner: LLM failed, using fallback logic")
        warnings.append(f"Planner LLM error: {str(e)}. Using rule-based fallback.")

        # Fallback: activate agents based on available files
        tasks = []
        priority = 1
        if input_files.get("pdf"):
            tasks.append({"agent": "medical_reader", "priority": priority, "reason": "PDF file available (fallback)"})
            priority += 1
        if input_files.get("excel"):
            tasks.append({"agent": "lab_analyzer", "priority": priority, "reason": "Excel file available (fallback)"})
            priority += 1
        if input_files.get("pdf") or input_files.get("excel") or input_files.get("notes"):
            tasks.append({"agent": "risk_detector", "priority": priority, "reason": "Data available for risk analysis (fallback)"})

    return {
        "tasks": tasks,
        "execution_log": log,
        "warnings": warnings,
    }


# =============================================================================
# NODE 2: MEDICAL READER — Extracts clinical data from PDF
# =============================================================================

def medical_reader_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Extracts structured patient data from a PDF medical report."""
    log = ["📄 Medical Reader: Starting PDF extraction..."]
    warnings = []

    pdf_path = state.get("input_files", {}).get("pdf", "")

    if not pdf_path or not os.path.exists(pdf_path):
        log.append("⚠️ Medical Reader: No valid PDF file found, skipping.")
        warnings.append("PDF file not found or invalid. Medical history extraction skipped.")
        return {
            "patient_data": {"status": "skipped", "reason": "No PDF provided"},
            "findings": [],
            "execution_log": log,
            "warnings": warnings,
        }

    # Step 1: Extract raw text using tool
    raw_text = extract_pdf_text(pdf_path)

    if raw_text.startswith("[ERROR]"):
        log.append(f"⚠️ Medical Reader: {raw_text}")
        warnings.append(f"PDF extraction issue: {raw_text}")
        return {
            "patient_data": {"status": "error", "reason": raw_text},
            "findings": [],
            "execution_log": log,
            "warnings": warnings,
        }

    log.append(f"📄 Medical Reader: Extracted {len(raw_text)} characters from PDF")

    # Step 2: Send to LLM for structured extraction
    prompt = MEDICAL_READER_PROMPT.format(document_text=raw_text[:8000])  # Limit context

    try:
        response = _get_llm().invoke(prompt)
        patient_data = _safe_json_parse(response.content)
        patient_data["status"] = "success"

        # Build findings from extracted data
        findings = []
        for symptom in patient_data.get("symptoms", []):
            findings.append({
                "source": "medical_reader",
                "type": "symptom",
                "detail": symptom.get("symptom", ""),
                "severity": symptom.get("severity", "unknown"),
            })

        for risk in patient_data.get("risk_factors_noted", []):
            findings.append({
                "source": "medical_reader",
                "type": "risk_factor",
                "detail": risk,
            })

        confidence = patient_data.get("extraction_confidence", 0.7)
        log.append(f"📄 Medical Reader: Extracted patient info (confidence: {confidence:.0%})")
        log.append(f"   Found {len(patient_data.get('symptoms', []))} symptoms, "
                    f"{len(patient_data.get('medical_history', []))} history items, "
                    f"{len(patient_data.get('current_medications', []))} medications")

    except Exception as e:
        logger.error(f"Medical Reader LLM failed: {e}")
        log.append(f"⚠️ Medical Reader: LLM extraction failed — {e}")
        warnings.append(f"Medical Reader LLM error: {str(e)}")
        patient_data = {"status": "error", "reason": str(e), "raw_text_preview": raw_text[:500]}
        findings = []

    return {
        "patient_data": patient_data,
        "findings": findings,
        "execution_log": log,
        "warnings": warnings,
    }


# =============================================================================
# NODE 3: LAB ANALYZER — Processes Excel lab results
# =============================================================================

def lab_analyzer_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Analyzes lab results from Excel using pandas-based reference range checks."""
    log = ["📊 Lab Analyzer: Starting lab data analysis..."]
    warnings = []

    excel_path = state.get("input_files", {}).get("excel", "")

    if not excel_path or not os.path.exists(excel_path):
        log.append("⚠️ Lab Analyzer: No valid Excel file found, skipping.")
        warnings.append("Lab data not provided. Risk analysis will be limited to clinical data only.")
        return {
            "lab_results": {"status": "skipped", "reason": "No Excel provided"},
            "findings": [],
            "execution_log": log,
            "warnings": warnings,
        }

    # Use tool to parse and analyze
    lab_data = analyze_lab_excel(excel_path)

    if lab_data.get("status") == "error":
        log.append(f"⚠️ Lab Analyzer: Error — {lab_data.get('error')}")
        warnings.append(f"Lab analysis error: {lab_data.get('error')}")
        return {
            "lab_results": lab_data,
            "findings": [],
            "execution_log": log,
            "warnings": warnings,
        }

    # Build findings from lab results
    findings = []

    for item in lab_data.get("critical", []):
        findings.append({
            "source": "lab_analyzer",
            "type": "critical_lab",
            "detail": f"{item['test']}: {item['value']} {item.get('unit', '')} ({item['status']})",
            "test_key": item.get("standard_key", ""),
            "value": item["value"],
            "status": item["status"],
        })

    for item in lab_data.get("abnormal", []):
        findings.append({
            "source": "lab_analyzer",
            "type": "abnormal_lab",
            "detail": f"{item['test']}: {item['value']} {item.get('unit', '')} ({item['status']})",
            "test_key": item.get("standard_key", ""),
            "value": item["value"],
            "status": item["status"],
        })

    n_critical = len(lab_data.get("critical", []))
    n_abnormal = len(lab_data.get("abnormal", []))
    n_normal = len(lab_data.get("normal", []))

    log.append(f"📊 Lab Analyzer: Analyzed {lab_data.get('total_tests', 0)} tests")
    log.append(f"   🔴 {n_critical} critical | 🟡 {n_abnormal} abnormal | 🟢 {n_normal} normal")

    if n_critical > 0:
        for c in lab_data["critical"]:
            log.append(f"   ⚠️ CRITICAL: {c['test']} = {c['value']} {c.get('unit', '')} (range: {c.get('normal_range', '?')})")

    return {
        "lab_results": lab_data,
        "findings": findings,
        "execution_log": log,
        "warnings": warnings,
    }


# =============================================================================
# NODE 4: RISK DETECTOR — Identifies clinical risks via LLM
# =============================================================================

def risk_detector_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Uses LLM to evaluate all findings and detect clinical risks with confidence scores."""
    log = ["🚨 Risk Detector: Evaluating combined clinical data for risk patterns..."]
    warnings = []

    patient_data = state.get("patient_data", {})
    lab_results = state.get("lab_results", {})
    notes = state.get("input_files", {}).get("notes", "")
    findings = state.get("findings", [])

    # If no meaningful data at all, skip
    if (patient_data.get("status") in ("skipped", "error", None)
            and lab_results.get("status") in ("skipped", "error", None)
            and not notes):
        log.append("⚠️ Risk Detector: Insufficient data for risk analysis.")
        warnings.append("Risk detection skipped due to insufficient data from prior agents.")
        return {
            "risks": [],
            "execution_log": log,
            "warnings": warnings,
        }

    # Prepare context for LLM
    patient_summary = json.dumps(patient_data, indent=2, default=str) if patient_data else "Not available"
    lab_summary = json.dumps(lab_results, indent=2, default=str) if lab_results else "Not available"
    notes_text = notes if notes else "Not available"

    prompt = RISK_DETECTION_PROMPT.format(
        patient_data=patient_summary[:4000],
        lab_results=lab_summary[:4000],
        notes=notes_text[:2000],
    )

    try:
        response = _get_llm().invoke(prompt)
        result = _safe_json_parse(response.content)

        risks = result.get("risk_flags", [])
        overall = result.get("overall_risk_level", "UNKNOWN")
        data_note = result.get("data_quality_note", "")

        log.append(f"🚨 Risk Detector: Overall risk level — {overall}")
        for risk in risks:
            conf = risk.get("confidence", 0)
            log.append(f"   {'🔴' if conf > 0.7 else '🟡' if conf > 0.4 else '🟢'} "
                        f"{risk['risk']}: {conf:.0%} confidence — {risk.get('explanation', '')}")

        if data_note:
            log.append(f"   📝 Data quality: {data_note}")

        logger.info(f"Risk detection complete: {len(risks)} risks, overall={overall}")

    except Exception as e:
        logger.error(f"Risk Detector LLM failed: {e}")
        log.append(f"⚠️ Risk Detector: LLM analysis failed — {e}")
        warnings.append(f"Risk detection LLM error: {str(e)}. Using basic rule fallback.")

        # Fallback: simple rule-based risk detection from findings
        risks = _fallback_risk_detection(findings)
        log.append(f"🚨 Risk Detector (fallback): Detected {len(risks)} risks from rules")

    return {
        "risks": risks,
        "execution_log": log,
        "warnings": warnings,
    }


def _fallback_risk_detection(findings: list) -> list:
    """Simple rule-based fallback if LLM fails."""
    risks = []
    for f in findings:
        key = f.get("test_key", "")
        val = f.get("value", 0)

        if "glucose" in key and val > 126:
            risks.append({
                "risk": "Type 2 Diabetes",
                "confidence": min(0.5 + (val - 126) / 200, 0.95),
                "confidence_reason": f"Glucose value {val} exceeds diabetic threshold of 126 mg/dL",
                "explanation": f"Fasting glucose of {val} mg/dL is above 126 mg/dL (diabetic range)",
                "severity": "high" if val > 200 else "moderate",
                "recommendation": "Order HbA1c test and consult endocrinologist",
                "indicators": [{"type": "lab", "detail": f"Glucose: {val}", "strength": "strong"}],
            })
        if key == "bp_systolic" and val >= 140:
            risks.append({
                "risk": "Hypertension",
                "confidence": min(0.5 + (val - 140) / 100, 0.90),
                "confidence_reason": f"Systolic BP {val} exceeds Stage 2 threshold of 140 mmHg",
                "explanation": f"Systolic BP of {val} mmHg indicates hypertension",
                "severity": "high" if val >= 180 else "moderate",
                "recommendation": "Start anti-hypertensive medication; lifestyle modifications",
                "indicators": [{"type": "lab", "detail": f"BP systolic: {val}", "strength": "strong"}],
            })

    return risks


# =============================================================================
# NODE 5: REPORT GENERATOR — Final clinical summary
# =============================================================================

def report_generator_node(state: Dict[str, Any]) -> Dict[str, Any]:
    """Synthesizes all agent outputs into a professional clinical report."""
    log = ["📝 Report Generator: Compiling final clinical summary..."]

    patient_data = state.get("patient_data", {})
    lab_results = state.get("lab_results", {})
    risks = state.get("risks", [])
    warnings_list = state.get("warnings", [])

    prompt = REPORT_GENERATOR_PROMPT.format(
        patient_data=json.dumps(patient_data, indent=2, default=str)[:4000],
        lab_results=json.dumps(lab_results, indent=2, default=str)[:4000],
        risks=json.dumps(risks, indent=2, default=str)[:3000],
        warnings=json.dumps(warnings_list, default=str),
    )

    try:
        response = _get_llm().invoke(prompt)
        report = response.content

        log.append(f"📝 Report Generator: Clinical summary ready ({len(report)} characters)")
        log.append("✅ MedFlow AI: Analysis complete!")

    except Exception as e:
        logger.error(f"Report Generator LLM failed: {e}")
        log.append(f"⚠️ Report Generator: LLM failed — generating basic report")

        # Fallback: build a simple report manually
        report = _fallback_report(patient_data, lab_results, risks, warnings_list)

    return {
        "final_report": report,
        "execution_log": log,
    }


def _fallback_report(patient_data, lab_results, risks, warnings_list):
    """Generate a basic markdown report if LLM fails."""
    sections = ["# MedFlow AI — Clinical Summary Report\n"]

    sections.append("## Patient Overview")
    if patient_data.get("status") == "success":
        sections.append(f"- **Patient ID**: {patient_data.get('patient_id', 'N/A')}")
        sections.append(f"- **Age**: {patient_data.get('age', 'N/A')}")
        sections.append(f"- **Sex**: {patient_data.get('sex', 'N/A')}")
        sections.append(f"- **Chief Complaint**: {patient_data.get('chief_complaint', 'N/A')}")
    else:
        sections.append("*Patient data not available.*\n")

    sections.append("\n## Laboratory Results")
    if lab_results.get("status") == "success":
        for item in lab_results.get("critical", []):
            sections.append(f"- ⚠️ **CRITICAL** — {item['test']}: {item['value']} {item.get('unit', '')} (range: {item.get('normal_range', '?')})")
        for item in lab_results.get("abnormal", []):
            sections.append(f"- 🟡 {item['test']}: {item['value']} {item.get('unit', '')} ({item['status']}, range: {item.get('normal_range', '?')})")
    else:
        sections.append("*Lab data not available.*\n")

    sections.append("\n## Risk Assessment")
    if risks:
        for r in risks:
            sections.append(f"### {r.get('risk', 'Unknown')}")
            sections.append(f"- **Confidence**: {r.get('confidence', 0):.0%}")
            sections.append(f"- **Explanation**: {r.get('explanation', 'N/A')}")
            sections.append(f"- **Recommendation**: {r.get('recommendation', 'N/A')}")
    else:
        sections.append("*No significant risks detected.*\n")

    if warnings_list:
        sections.append("\n## ⚠️ Data Limitations")
        for w in warnings_list:
            sections.append(f"- {w}")

    return "\n".join(sections)
