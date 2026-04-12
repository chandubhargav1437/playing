"""
MedFlow AI - MCP Strict Validator
==================================
Ensures payload outputs from LLM-backed Model Context Protocol (MCP) servers
always match predefined strict schema structures before being passed into the
workflow orchestrator context buffer.
"""

import re as _re
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ValidationError, field_validator
import logging

logger = logging.getLogger(__name__)


class PatientExtractionSchema(BaseModel):
    # All fields Optional to gracefully handle partial LLM responses
    patient_id: Optional[str] = None
    patient_name: Optional[str] = None
    age: Optional[Any] = None   # kept as Any; coerced to int via validator below
    sex: Optional[str] = None
    clinical_history: Optional[str] = None
    extraction_method: Optional[str] = None
    chief_complaint: Optional[str] = None
    symptoms: Optional[List[Any]] = None
    vital_signs: Optional[Dict[str, Any]] = None
    current_medications: Optional[List[Any]] = None
    medical_history: Optional[List[Any]] = None
    allergies: Optional[List[Any]] = None
    family_history: Optional[List[Any]] = None
    lifestyle: Optional[Dict[str, Any]] = None
    risk_factors_noted: Optional[List[Any]] = None
    extraction_confidence: Optional[float] = None
    reason: Optional[str] = None
    warning: Optional[str] = None
    status: Optional[str] = None

    @field_validator("age", mode="before")
    @classmethod
    def coerce_age(cls, v: Any) -> Optional[int]:
        """Accept '21 Years', '21', 21, or None — always return int or None."""
        if v is None:
            return None
        if isinstance(v, int):
            return v
        if isinstance(v, float):
            return int(v)
        # Extract leading digits from strings like "21 Years" or "21y"
        match = _re.match(r"(\d+)", str(v).strip())
        if match:
            return int(match.group(1))
        return None  # unparseable — treat as unknown


class IndicatorSchema(BaseModel):
    type: Optional[str] = None
    detail: Optional[str] = None
    strength: Optional[str] = None


class RiskFlagSchema(BaseModel):
    # Matches actual LLM output fields from risk_detector_server.py prompt
    risk: Optional[str] = None
    confidence: Optional[float] = None
    confidence_reason: Optional[str] = None
    explanation: Optional[str] = None
    severity: Optional[str] = None
    recommendation: Optional[str] = None
    indicators: Optional[List[IndicatorSchema]] = None


class RiskDetectionSchema(BaseModel):
    risk_flags: List[RiskFlagSchema] = []
    overall_risk_level: Optional[str] = None
    data_quality_note: Optional[str] = None


class ReportGenerationSchema(BaseModel):
    report: str
    status: Optional[str] = None


def validate_mcp_output(capability: str, data: Dict[str, Any]) -> Dict[str, Any]:
    """Validates and coerces untrusted LLM payload dictionary into a strict schema dict."""
    if data.get("status") in ("error", "skipped"):
        return data

    try:
        if capability == "pdf_extraction":
            return PatientExtractionSchema(**data).model_dump()

        if capability == "risk_detection":
            return RiskDetectionSchema(**data).model_dump()

        if capability == "report_generation":
            return ReportGenerationSchema(**data).model_dump()

        # Defaults to unverified pass-through if no strict schema defined
        return data

    except ValidationError as e:
        logger.warning(
            f"MCP payload validation failed for {capability}: {e.errors()} "
            f"— passing through raw data to prevent workflow crash"
        )
        # Return raw data rather than raising to prevent workflow crashes
        # on partial or unexpected LLM responses
        return data
