"""
MedFlow AI - Task DAG (Directed Acyclic Graph)
================================================
The Planner LLM generates a capability-based task graph — it NEVER
references agent names like "medical_reader" or "lab_analyzer".

Capabilities used:
    pdf_extraction      → whoever registered with this capability handles it
    lab_analysis        → whoever registered with this capability handles it
    risk_detection      → depends on pdf_extraction and/or lab_analysis
    report_generation   → depends on risk_detection
"""

import json
import logging
import uuid
from typing import Any, Dict, List, Optional

from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


# ── Task node model ────────────────────────────────────────────────────────────

class TaskNode(BaseModel):
    task_id: str = Field(default_factory=lambda: str(uuid.uuid4())[:8])
    capability: str           # e.g. "pdf_extraction" — NOT an agent name
    description: str
    depends_on: List[str] = Field(default_factory=list)  # list of task_ids
    tool_name: str = ""                                   # MCP tool to invoke
    tool_args: Dict[str, Any] = Field(default_factory=dict)
    success_condition: str = "status == 'success'"
    retry_policy: Dict[str, Any] = Field(
        default_factory=lambda: {"max_retries": 2, "backoff_seconds": 5}
    )
    status: str = "pending"
    error: Optional[str] = None
    
    # Telemetry and Timing
    started_at: Optional[float] = None
    completed_at: Optional[float] = None
    duration_seconds: Optional[float] = None


# ── DAG model ─────────────────────────────────────────────────────────────────

class TaskDAG(BaseModel):
    dag_id: str = Field(default_factory=lambda: str(uuid.uuid4()))
    tasks: List[TaskNode]
    planning_reasoning: str = ""

    def get_execution_order(self) -> List[List[TaskNode]]:
        """
        Kahn's algorithm — returns batches of tasks that can run in PARALLEL.
        Tasks within the same batch have no mutual dependencies.
        """
        task_map: Dict[str, TaskNode] = {t.task_id: t for t in self.tasks}
        in_degree: Dict[str, int] = {t.task_id: len(t.depends_on) for t in self.tasks}
        dependents: Dict[str, List[str]] = {t.task_id: [] for t in self.tasks}

        for task in self.tasks:
            for dep_id in task.depends_on:
                if dep_id in dependents:
                    dependents[dep_id].append(task.task_id)

        batches: List[List[TaskNode]] = []
        ready = [tid for tid, deg in in_degree.items() if deg == 0]

        while ready:
            batches.append([task_map[tid] for tid in ready])
            next_ready: List[str] = []
            for tid in ready:
                for child_id in dependents[tid]:
                    in_degree[child_id] -= 1
                    if in_degree[child_id] == 0:
                        next_ready.append(child_id)
            ready = next_ready

        return batches


# ── Builder ───────────────────────────────────────────────────────────────────

def build_dag_from_llm_response(
    input_files: Dict[str, str],
    llm_response: Dict[str, Any],
) -> TaskDAG:
    """
    Convert the Planner LLM JSON response into a typed TaskDAG.
    Dependencies are expressed as capability names; we resolve them to task_ids.
    """
    raw_tasks: List[Dict] = llm_response.get("tasks", [])

    # First pass — mint task_ids and build capability → task_id map
    capability_to_tid: Dict[str, str] = {}
    task_nodes: List[TaskNode] = []

    for raw in raw_tasks:
        capability = raw.get("capability", "")
        tid = str(uuid.uuid4())[:8]
        capability_to_tid[capability] = tid

        # Resolve static tool_args from available input files
        tool_args: Dict[str, Any] = {}
        if capability == "pdf_extraction":
            tool_args = {"pdf_path": input_files.get("pdf", "")}
        elif capability == "lab_analysis":
            tool_args = {"excel_path": input_files.get("excel", "")}
        # risk_detection & report_generation receive args at runtime from context

        task_nodes.append(
            TaskNode(
                task_id=tid,
                capability=capability,
                description=raw.get("description", ""),
                depends_on=[],  # filled in second pass
                tool_name=raw.get("tool_name", ""),
                tool_args=tool_args,
                retry_policy=raw.get(
                    "retry_policy", {"max_retries": 2, "backoff_seconds": 5}
                ),
            )
        )

    # Second pass — resolve capability-name deps → task_id deps
    for i, raw in enumerate(raw_tasks):
        dep_capabilities: List[str] = raw.get("depends_on_capabilities", [])
        task_nodes[i].depends_on = [
            capability_to_tid[cap]
            for cap in dep_capabilities
            if cap in capability_to_tid
        ]

    return TaskDAG(
        tasks=task_nodes,
        planning_reasoning=llm_response.get("planning_reasoning", ""),
    )


def build_fallback_dag(input_files: Dict[str, str]) -> TaskDAG:
    """
    Rule-based fallback DAG — used when Planner LLM fails.
    Still uses capability strings only (no agent names).
    """
    raw_tasks: List[Dict] = []

    if input_files.get("pdf"):
        raw_tasks.append({
            "capability": "pdf_extraction",
            "description": "Extract patient data from PDF (fallback)",
            "depends_on_capabilities": [],
            "tool_name": "extract_patient_data",
            "retry_policy": {"max_retries": 2, "backoff_seconds": 5},
        })

    if input_files.get("excel"):
        raw_tasks.append({
            "capability": "lab_analysis",
            "description": "Analyze lab results from Excel (fallback)",
            "depends_on_capabilities": [],
            "tool_name": "analyze_lab_results",
            "retry_policy": {"max_retries": 2, "backoff_seconds": 5},
        })

    prior_caps = [t["capability"] for t in raw_tasks]

    raw_tasks.append({
        "capability": "risk_detection",
        "description": "Detect clinical risks from combined findings (fallback)",
        "depends_on_capabilities": prior_caps,
        "tool_name": "detect_risks",
        "retry_policy": {"max_retries": 2, "backoff_seconds": 5},
    })

    raw_tasks.append({
        "capability": "report_generation",
        "description": "Generate final clinical summary (fallback)",
        "depends_on_capabilities": ["risk_detection"],
        "tool_name": "generate_report",
        "retry_policy": {"max_retries": 1, "backoff_seconds": 3},
    })

    return build_dag_from_llm_response(
        input_files,
        {"tasks": raw_tasks, "planning_reasoning": "Rule-based fallback plan"},
    )


# ── Planner LLM prompt ────────────────────────────────────────────────────────

PLANNER_DAG_PROMPT = """\
You are the PLANNER AGENT for MedFlow AI, an autonomous clinical workflow system.

Your task: Produce a Task DAG defining which analytical capabilities to invoke,
in what order, and with what dependencies — based ONLY on the available input files.

CRITICAL RULES:
  1. Use ONLY capability labels — NEVER hardcode agent names.
  2. Only include capabilities for which input data exists.
  3. Always include "risk_detection" if ANY data source is present.
  4. Always include "report_generation" as the terminal task.
  5. Express inter-task dependencies using capability names (depends_on_capabilities).

CAPABILITY CATALOG:
  pdf_extraction      - extracts patient demographics, symptoms, vitals from a PDF
  lab_analysis        - checks Excel lab values against clinical reference ranges
  risk_detection      - detects conditions (diabetes, hypertension, etc.) from combined findings
  report_generation   - synthesises all findings into a Markdown clinical report

AVAILABLE INPUTS:
{input_summary}

Respond with ONLY valid JSON (no markdown fences):
{{
  "tasks": [
    {{
      "capability": "pdf_extraction",
      "description": "One-line description of what this task does",
      "depends_on_capabilities": [],
      "tool_name": "extract_patient_data",
      "retry_policy": {{"max_retries": 2, "backoff_seconds": 5}}
    }},
    {{
      "capability": "risk_detection",
      "description": "Detect clinical risks from all gathered findings",
      "depends_on_capabilities": ["pdf_extraction"],
      "tool_name": "detect_risks",
      "retry_policy": {{"max_retries": 2, "backoff_seconds": 5}}
    }},
    {{
      "capability": "report_generation",
      "description": "Synthesise final clinical report",
      "depends_on_capabilities": ["risk_detection"],
      "tool_name": "generate_report",
      "retry_policy": {{"max_retries": 1, "backoff_seconds": 3}}
    }}
  ],
  "planning_reasoning": "1-2 sentence reasoning for this workflow plan"
}}
"""
