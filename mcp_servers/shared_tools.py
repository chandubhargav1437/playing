"""
MedFlow AI - Shared Tools for MCP Servers
==========================================
Pure functions for data extraction — no agent logic here.
Imported by individual MCP server files; NOT agents themselves.

Tools:
    extract_pdf_text(file_path)   → raw text string
    analyze_lab_excel(file_path)  → structured dict with abnormal/normal/critical
"""

import logging
import os
from typing import Any, Dict

import pandas as pd
from pypdf import PdfReader

logger = logging.getLogger(__name__)


# =============================================================================
# TOOL 1: PDF TEXT EXTRACTOR
# =============================================================================

def extract_pdf_text(file_path: str) -> str:
    """
    Extract all text from a PDF file.
    Returns raw text string or an [ERROR] prefixed string on failure.
    """
    try:
        reader = PdfReader(file_path)
        pages = []
        for page in reader.pages:
            page_text = page.extract_text()
            if page_text:
                pages.append(page_text)

        full_text = "\n".join(pages)

        if not full_text.strip():
            return "[ERROR] PDF was read but contained no extractable text."

        logger.info(
            f"PDF extracted: {len(full_text)} chars from {len(reader.pages)} pages"
        )
        return full_text

    except Exception as e:
        logger.error(f"PDF extraction failed: {e}")
        return f"[ERROR] Failed to read PDF: {str(e)}"


# =============================================================================
# TOOL 2: EXCEL LAB ANALYZER
# =============================================================================

# Clinical reference ranges — NOT a full medical engine
REFERENCE_RANGES: Dict[str, Dict[str, Any]] = {
    "glucose_fasting":   {"min": 70,    "max": 100,  "unit": "mg/dL",  "critical_high": 300},
    "glucose_random":    {"min": 70,    "max": 140,  "unit": "mg/dL",  "critical_high": 400},
    "hba1c":             {"min": 0,     "max": 5.6,  "unit": "%",      "critical_high": 10},
    "cholesterol_total": {"min": 0,     "max": 200,  "unit": "mg/dL",  "critical_high": 300},
    "ldl":               {"min": 0,     "max": 100,  "unit": "mg/dL",  "critical_high": 190},
    "hdl":               {"min": 40,    "max": 999,  "unit": "mg/dL",  "critical_low": 25},
    "triglycerides":     {"min": 0,     "max": 150,  "unit": "mg/dL",  "critical_high": 500},
    "creatinine":        {"min": 0.6,   "max": 1.2,  "unit": "mg/dL",  "critical_high": 4.0},
    "egfr":              {"min": 60,    "max": 999,  "unit": "mL/min", "critical_low": 15},
    "hemoglobin":        {"min": 12.0,  "max": 17.5, "unit": "g/dL",   "critical_low": 7.0},
    "wbc":               {"min": 4.5,   "max": 11.0, "unit": "K/uL",   "critical_high": 30},
    "platelet_count":    {"min": 150,   "max": 400,  "unit": "K/uL",   "critical_low": 50},
    "bmi":               {"min": 18.5,  "max": 24.9, "unit": "kg/m²",  "critical_high": 40},
    "bp_systolic":       {"min": 90,    "max": 120,  "unit": "mmHg",   "critical_high": 180},
    "bp_diastolic":      {"min": 60,    "max": 80,   "unit": "mmHg",   "critical_high": 120},
    "ast":               {"min": 0,     "max": 40,   "unit": "U/L",    "critical_high": 200},
    "alt":               {"min": 0,     "max": 44,   "unit": "U/L",    "critical_high": 200},
    "bilirubin":         {"min": 0.1,   "max": 1.2,  "unit": "mg/dL",  "critical_high": 5.0},
}

# Fuzzy column-name aliases → standard keys
NAME_ALIASES: Dict[str, str] = {
    "fasting glucose": "glucose_fasting", "glucose (fasting)": "glucose_fasting",
    "fasting blood sugar": "glucose_fasting", "fbs": "glucose_fasting",
    "random glucose": "glucose_random", "blood sugar": "glucose_random",
    "rbs": "glucose_random", "hba1c": "hba1c", "a1c": "hba1c",
    "glycated hemoglobin": "hba1c", "total cholesterol": "cholesterol_total",
    "cholesterol": "cholesterol_total", "ldl cholesterol": "ldl", "ldl": "ldl",
    "hdl cholesterol": "hdl", "hdl": "hdl", "triglycerides": "triglycerides",
    "creatinine": "creatinine", "serum creatinine": "creatinine",
    "egfr": "egfr", "gfr": "egfr", "hemoglobin": "hemoglobin",
    "hb": "hemoglobin", "hgb": "hemoglobin", "wbc": "wbc",
    "white blood cells": "wbc", "platelets": "platelet_count",
    "platelet count": "platelet_count", "bmi": "bmi",
    "body mass index": "bmi", "systolic bp": "bp_systolic",
    "systolic": "bp_systolic", "diastolic bp": "bp_diastolic",
    "diastolic": "bp_diastolic", "ast": "ast", "sgot": "ast",
    "alt": "alt", "sgpt": "alt", "bilirubin": "bilirubin",
    "total bilirubin": "bilirubin",
}


def _normalize_test_name(raw_name: str) -> str:
    cleaned = raw_name.strip().lower()
    return NAME_ALIASES.get(cleaned, cleaned.replace(" ", "_"))


def analyze_lab_excel(file_path: str) -> Dict[str, Any]:
    """
    Read lab data from an Excel file and compare against reference ranges.
    Returns structured dict with status, abnormal, normal, critical lists.
    """
    # Guard: max 5 MB
    try:
        if os.path.getsize(file_path) > 5 * 1024 * 1024:
            return {
                "status": "error",
                "error": "File too large (exceeds 5 MB limit).",
                "abnormal": [], "normal": [], "critical": [],
            }
        df = pd.read_excel(file_path)
    except Exception as e:
        logger.error(f"Excel read failed: {e}")
        return {
            "status": "error", "error": str(e),
            "abnormal": [], "normal": [], "critical": [],
        }

    # Flexible column detection
    name_col = value_col = unit_col = None
    for col in df.columns:
        col_lower = col.strip().lower()
        if col_lower in ("test_name", "test", "name", "parameter", "lab_test"):
            name_col = col
        elif col_lower in ("value", "result", "reading", "test_value"):
            value_col = col
        elif col_lower in ("unit", "units", "uom"):
            unit_col = col

    if not name_col or not value_col:
        return {
            "status": "error",
            "error": "Could not identify test_name and value columns in Excel",
            "abnormal": [], "normal": [], "critical": [],
        }

    abnormal, normal, critical = [], [], []
    all_values: Dict[str, Any] = {}

    for _, row in df.iterrows():
        raw_name = str(row.get(name_col, "")).strip()
        raw_value = row.get(value_col)

        if not raw_name or pd.isna(raw_value):
            continue
        try:
            value = float(raw_value)
        except (ValueError, TypeError):
            continue

        std_key = _normalize_test_name(raw_name)
        unit = str(row.get(unit_col, "")) if unit_col else ""
        ref = REFERENCE_RANGES.get(std_key)

        all_values[std_key] = {"value": value, "unit": unit, "raw_name": raw_name}

        if not ref:
            normal.append({
                "test": raw_name, "value": value, "unit": unit,
                "status": "UNKNOWN", "note": "No reference range available",
            })
            continue

        # Determine status
        is_critical = False
        if ref.get("critical_high") and value >= ref["critical_high"]:
            is_critical, status = True, "CRITICAL_HIGH"
        elif ref.get("critical_low") and value <= ref["critical_low"]:
            is_critical, status = True, "CRITICAL_LOW"
        elif value < ref["min"]:
            status = "LOW"
        elif value > ref["max"]:
            status = "HIGH"
        else:
            status = "NORMAL"

        entry = {
            "test": raw_name,
            "standard_key": std_key,
            "value": value,
            "unit": unit or ref.get("unit", ""),
            "normal_range": f"{ref['min']}-{ref['max']}",
            "status": status,
        }

        if is_critical:
            critical.append(entry)
        elif status in ("HIGH", "LOW"):
            abnormal.append(entry)
        else:
            normal.append(entry)

    logger.info(
        f"Lab analysis: {len(abnormal)} abnormal, {len(critical)} critical, {len(normal)} normal"
    )

    return {
        "status": "success",
        "total_tests": len(all_values),
        "abnormal": abnormal,
        "normal": normal,
        "critical": critical,
        "all_values": all_values,
    }
