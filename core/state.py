"""
MedFlow AI - Shared Clinical State
===================================
TypedDict definition for the LangGraph shared state.
All agents READ from and WRITE to this state (A2A communication).
"""

from typing import TypedDict, List, Dict, Any, Annotated
from operator import add


def merge_dicts(a: Dict, b: Dict) -> Dict:
    """Merge two dicts, b overwrites a for overlapping keys."""
    merged = {**a}
    merged.update(b)
    return merged


class ClinicalState(TypedDict):
    # --- Input Layer ---
    input_files: Annotated[Dict[str, str], merge_dicts]  # {"pdf": path, "excel": path, "notes": text}

    # --- Planner Output ---
    tasks: List[Dict[str, Any]]  # [{"agent": "...", "priority": 1, "reason": "..."}]

    # --- Agent Outputs ---
    patient_data: Annotated[Dict[str, Any], merge_dicts]  # From medical reader
    lab_results: Annotated[Dict[str, Any], merge_dicts]    # From lab analyzer
    findings: Annotated[List[Dict[str, Any]], add]          # Aggregated findings
    risks: Annotated[List[Dict[str, Any]], add]             # Each: {risk, confidence, confidence_reason, explanation, recommendation}

    # --- Observability ---
    execution_log: Annotated[List[str], add]   # Live timeline for Streamlit UI
    warnings: Annotated[List[str], add]        # Robustness: missing data, corrupt files, etc.

    # --- Final Output ---
    final_report: str  # Markdown synthesis from report generator
