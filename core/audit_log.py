"""
MedFlow AI - Audit Logger
==========================
Captures HIPAA-adjacent append-only audit traces of all workflow execution actions
into `logs/audit.jsonl`. Tracks DAG IDs, agent routing, and metadata sizes.
"""

import json
import logging
import os
import time
from datetime import datetime, timezone
from typing import Any, Dict

import aiofiles

logger = logging.getLogger(__name__)

AUDIT_LOG_PATH = os.path.join(
    os.path.dirname(os.path.dirname(os.path.abspath(__file__))),
    "logs",
    "audit.jsonl"
)

class AuditLogger:
    def __init__(self):
        os.makedirs(os.path.dirname(AUDIT_LOG_PATH), exist_ok=True)
        
    async def log_workflow(self, dag_id: str, context: Dict[str, Any], final_result: Dict[str, Any]) -> None:
        """
        Record a comprehensive execution trace of the workflow.
        Intentionally DOES NOT store the raw payload content to avoid PHI leakage 
        into plaintext logs unless explicitly required. Focuses on metadata tracing.
        """
        try:
            patient_meta = final_result.get("patient_data", {})
            
            audit_entry = {
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "trace_id": dag_id,
                "event_type": "workflow_execution_completed",
                "patient_id": patient_meta.get("patient_id", "UNKNOWN"),
                "tasks_executed": len(final_result.get("tasks", [])),
                "warnings": len(final_result.get("warnings", [])),
                "performance": final_result.get("performance", {}),
                "file_handles": {
                    "pdf": bool(context.get("input_files", {}).get("pdf")),
                    "excel": bool(context.get("input_files", {}).get("excel")),
                }
            }
            
            async with aiofiles.open(AUDIT_LOG_PATH, 'a', encoding='utf-8') as f:
                await f.write(json.dumps(audit_entry) + "\n")
                
        except Exception as e:
            logger.error(f"Audit log writing failed catastrophically: {e}")

audit_logger = AuditLogger()
