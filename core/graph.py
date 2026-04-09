"""
MedFlow AI - LangGraph Orchestration
======================================
Compiles the clinical workflow graph with dynamic routing.
The Planner decides which agents run; conditional edges handle routing.
"""

from langgraph.graph import StateGraph, END
from langgraph.checkpoint.memory import MemorySaver
from core.state import ClinicalState
from agents.nodes import (
    planner_node,
    medical_reader_node,
    lab_analyzer_node,
    risk_detector_node,
    report_generator_node,
)

# Initialize memory checkpointer
memory = MemorySaver()


def route_after_planner(state: dict) -> list[str]:
    """
    Dynamic conditional router: reads the task list from the Planner
    and decides which worker nodes to activate.
    Always ensures 'report' runs at the end.
    """
    tasks = state.get("tasks", [])
    agents_requested = {t["agent"] for t in tasks}

    next_nodes = []

    if "medical_reader" in agents_requested:
        next_nodes.append("reader")
    if "lab_analyzer" in agents_requested:
        next_nodes.append("lab")

    # If planner only asked for risk_detector (no reader/lab), route directly
    if not next_nodes:
        if "risk_detector" in agents_requested:
            next_nodes.append("risk")
        else:
            # No agents at all — go straight to report
            next_nodes.append("report")

    return next_nodes


def route_after_workers(state: dict) -> str:
    """
    After reader/lab nodes finish, check if risk_detector was requested.
    If yes, go to risk. Otherwise, go to report.
    """
    tasks = state.get("tasks", [])
    agents_requested = {t["agent"] for t in tasks}

    if "risk_detector" in agents_requested:
        return "risk"
    return "report"


def build_graph() -> StateGraph:
    """Build and compile the MedFlow AI clinical workflow graph."""

    workflow = StateGraph(ClinicalState)

    # --- Add nodes ---
    workflow.add_node("planner", planner_node)
    workflow.add_node("reader", medical_reader_node)
    workflow.add_node("lab", lab_analyzer_node)
    workflow.add_node("risk", risk_detector_node)
    workflow.add_node("report", report_generator_node)

    # --- Entry point ---
    workflow.set_entry_point("planner")

    # --- Dynamic routing from planner ---
    workflow.add_conditional_edges(
        "planner",
        route_after_planner,
        {
            "reader": "reader",
            "lab": "lab",
            "risk": "risk",
            "report": "report",
        },
    )

    # --- After worker nodes, converge to risk or report ---
    workflow.add_conditional_edges("reader", route_after_workers, {"risk": "risk", "report": "report"})
    workflow.add_conditional_edges("lab", route_after_workers, {"risk": "risk", "report": "report"})

    # --- Risk always goes to report ---
    workflow.add_edge("risk", "report")

    # --- Report is the terminal node ---
    workflow.add_edge("report", END)

    # Compile with memory tracking
    return workflow.compile(checkpointer=memory)


# Pre-built compiled graph for import
medflow_graph = build_graph()
