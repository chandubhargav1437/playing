"""
MedFlow AI - Security & PHI Masking
====================================
Performs regex-based redaction of Protected Health Information (PHI)
before payloads touch external logging systems or unauthenticated boundaries.
"""

import re
import json
from typing import Any, Dict, List, Optional, Union

# Regex patterns for common PHI types
PHI_PATTERNS = {
    "SSN": re.compile(r"\b\d{3}-\d{2}-\d{4}\b"),
    "MRN": re.compile(r"\bMRN-?[0-9A-Z]{5,10}\b", re.IGNORECASE),
    "PHONE": re.compile(r"\b(?:\+?1[-.●]?)?\(?([0-9]{3})\)?[-.●]?([0-9]{3})[-.●]?([0-9]{4})\b"),
    "EMAIL": re.compile(r"\b[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Z|a-z]{2,}\b"),
    "DOB": re.compile(r"\b(?:DOB|Date of Birth)[\s:]*(\d{1,2}[/-]\d{1,2}[/-]\d{2,4})\b", re.IGNORECASE),
}

def mask_text(text: str) -> str:
    """Masks defined PHI patterns within unstructured text string."""
    masked = text
    for phi_type, pattern in PHI_PATTERNS.items():
        masked = pattern.sub(f"[REDACTED {phi_type}]", masked)
    return masked

def mask_dict(data: Dict[str, Any], sensitive_keys: Optional[List[str]] = None) -> Dict[str, Any]:
    """Recursively mask dictionary values and specific sensitive keys."""
    if sensitive_keys is None:
        sensitive_keys = ["patient_name", "first_name", "last_name", "dob", "ssn", "mrn", "address"]
        
    masked_data = {}
    for k, v in data.items():
        if k.lower() in sensitive_keys:
            masked_data[k] = "[REDACTED]"
        elif isinstance(v, dict):
            masked_data[k] = mask_dict(v, sensitive_keys)
        elif isinstance(v, list):
            masked_data[k] = [
                mask_dict(i, sensitive_keys) if isinstance(i, dict) else (mask_text(str(i)) if isinstance(i, str) else i)
                for i in v
            ]
        elif isinstance(v, str):
            masked_data[k] = mask_text(v)
        else:
            masked_data[k] = v
            
    return masked_data
