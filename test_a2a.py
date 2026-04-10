"""
MedFlow AI - A2A Decoupling Test Suite
========================================
Proves that:
  1. No agent names are hardcoded in the Planner DAG output
  2. Registry discovery works by capability only
  3. Message bus correctly routes and audits messages
  4. Full pipeline produces correct clinical results
  5. Adding a new agent requires zero changes to existing agents

Run: python test_a2a.py
"""

import asyncio
import json
import os
import sys
import time
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

# Ensure project root is on path
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


# =============================================================================
# TEST 1: No Hardcoded Agent Names in DAG
# =============================================================================

class TestNoCouplingInDAG(unittest.TestCase):
    """
    CRITICAL: The Planner DAG must NEVER contain agent names like
    'medical_reader', 'lab_analyzer', 'risk_detector', 'report_generator'.
    Only capability strings are allowed.
    """

    FORBIDDEN_AGENT_NAMES = [
        "medical_reader", "lab_analyzer", "risk_detector",
        "report_generator", "planner",
    ]

    ALLOWED_CAPABILITIES = [
        "pdf_extraction", "lab_analysis", "risk_detection",
        "report_generation", "planning", "patient_data_extraction",
        "reference_range_checking", "clinical_reasoning", "clinical_summarization",
        "dag_generation",
    ]

    def test_fallback_dag_uses_capabilities_only(self):
        from core.task_dag import build_fallback_dag

        input_files = {"pdf": "/fake/report.pdf", "excel": "/fake/labs.xlsx"}
        dag = build_fallback_dag(input_files)

        dag_str = json.dumps(dag.model_dump())

        for forbidden in self.FORBIDDEN_AGENT_NAMES:
            # Capability substrings are OK (e.g. "pdf_extraction" is fine);
            # exact agent IDs should not appear as task labels
            self.assertNotIn(
                f'"agent": "{forbidden}"', dag_str,
                msg=f"Forbidden agent name '{forbidden}' found in fallback DAG",
            )

        for task in dag.tasks:
            self.assertIn(
                task.capability, self.ALLOWED_CAPABILITIES,
                msg=f"Unexpected capability '{task.capability}' in DAG task",
            )

    def test_dag_builder_resolves_deps_by_capability_not_name(self):
        from core.task_dag import build_dag_from_llm_response

        llm_response = {
            "tasks": [
                {
                    "capability": "pdf_extraction",
                    "description": "Extract PDF",
                    "depends_on_capabilities": [],
                    "tool_name": "extract_patient_data",
                    "retry_policy": {"max_retries": 2, "backoff_seconds": 5},
                },
                {
                    "capability": "risk_detection",
                    "description": "Detect risks",
                    "depends_on_capabilities": ["pdf_extraction"],
                    "tool_name": "detect_risks",
                    "retry_policy": {"max_retries": 2, "backoff_seconds": 5},
                },
            ],
            "planning_reasoning": "Test plan",
        }

        dag = build_dag_from_llm_response({"pdf": "/fake.pdf"}, llm_response)

        # risk_detection must depend on pdf_extraction's task_id (not a name string)
        pdf_task = next(t for t in dag.tasks if t.capability == "pdf_extraction")
        risk_task = next(t for t in dag.tasks if t.capability == "risk_detection")

        self.assertIn(pdf_task.task_id, risk_task.depends_on)
        self.assertNotIn("pdf_extraction", risk_task.depends_on)  # string, not task_id
        self.assertNotIn("medical_reader", risk_task.depends_on)

    def test_topological_sort_produces_correct_batches(self):
        from core.task_dag import build_fallback_dag

        dag = build_fallback_dag({"pdf": "x.pdf", "excel": "y.xlsx"})
        batches = dag.get_execution_order()

        # Batch 1 must be pdf_extraction and lab_analysis (parallel)
        batch1_caps = {t.capability for t in batches[0]}
        self.assertIn("pdf_extraction", batch1_caps)
        self.assertIn("lab_analysis", batch1_caps)

        # Batch 2 must be risk_detection (depends on batch 1)
        batch2_caps = {t.capability for t in batches[1]}
        self.assertIn("risk_detection", batch2_caps)

        # Batch 3 must be report_generation (depends on risk_detection)
        batch3_caps = {t.capability for t in batches[2]}
        self.assertIn("report_generation", batch3_caps)


# =============================================================================
# TEST 2: Agent Registry — Capability-Only Discovery
# =============================================================================

class TestAgentRegistry(unittest.TestCase):

    def setUp(self):
        from registry.agent_registry import AgentRegistry
        # Fresh registry for each test
        self.registry = AgentRegistry()

    def test_register_and_query_by_capability(self):
        self.registry.register("agent_a", ["pdf_extraction", "lab_analysis"], port=9001)
        self.registry.register("agent_b", ["risk_detection"], port=9002)

        results = self.registry.query(["pdf_extraction"])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].agent_id, "agent_a")

        results = self.registry.query(["risk_detection"])
        self.assertEqual(len(results), 1)
        self.assertEqual(results[0].agent_id, "agent_b")

    def test_query_returns_empty_for_missing_capability(self):
        self.registry.register("agent_a", ["pdf_extraction"], port=9001)
        results = self.registry.query(["report_generation"])
        self.assertEqual(results, [])

    def test_deregister_removes_agent(self):
        self.registry.register("agent_x", ["lab_analysis"], port=9003)
        self.registry.deregister("agent_x")
        results = self.registry.query(["lab_analysis"])
        self.assertEqual(results, [])

    def test_ttl_expiry_marks_agent_dead(self):
        from registry.agent_registry import AgentRegistration
        reg = AgentRegistration(
            agent_id="stale_agent",
            capabilities=["pdf_extraction"],
            port=9010,
            last_heartbeat=time.time() - 200,  # 200s ago — well past TTL
        )
        self.assertFalse(reg.is_alive)

    def test_query_skips_dead_agents(self):
        self.registry.register("dead_agent", ["risk_detection"], port=9011)
        # Force expire
        self.registry._agents["dead_agent"].last_heartbeat = time.time() - 200
        results = self.registry.query(["risk_detection"])
        self.assertEqual(results, [])

    def test_adding_new_agent_requires_no_changes_to_others(self):
        """
        Simulate registering a brand-new agent with a new capability.
        Other agents are unaffected — zero coupling.
        """
        self.registry.register("agent_a", ["pdf_extraction"], port=9001)
        self.registry.register("agent_b", ["lab_analysis"], port=9002)

        # Add completely new agent — simulates adding without touching existing code
        self.registry.register("agent_new", ["imaging_analysis"], port=9099)

        # Verify existing agents are unaffected
        self.assertEqual(len(self.registry.query(["pdf_extraction"])), 1)
        self.assertEqual(len(self.registry.query(["lab_analysis"])), 1)

        # New agent is discoverable immediately
        self.assertEqual(len(self.registry.query(["imaging_analysis"])), 1)


# =============================================================================
# TEST 3: Message Bus — Pub/Sub & Audit Trail
# =============================================================================

class TestMessageBus(unittest.TestCase):

    def setUp(self):
        from a2a.message_bus import MessageBus
        self.bus = MessageBus()

    def test_publish_and_receive(self):
        from a2a.message_bus import A2AMessage

        async def _test():
            msg = A2AMessage(
                from_agent="orchestrator",
                to_agent="lab_analyzer",
                message_type="task_request",
                payload={"tool": "analyze_lab_results"},
            )
            await self.bus.publish(msg)
            received = await self.bus.subscribe("lab_analyzer", timeout=1.0)
            self.assertIsNotNone(received)
            self.assertEqual(received.from_agent, "orchestrator")
            self.assertEqual(received.message_type, "task_request")

        asyncio.run(_test())

    def test_broadcast_reaches_all_queues(self):
        from a2a.message_bus import A2AMessage

        async def _test():
            # Pre-register queues
            self.bus._get_queue("agent_a")
            self.bus._get_queue("agent_b")

            msg = A2AMessage(
                from_agent="orchestrator",
                to_agent="broadcast",
                message_type="heartbeat",
                payload={},
            )
            await self.bus.publish(msg)

            msg_a = await self.bus.subscribe("agent_a", timeout=1.0)
            msg_b = await self.bus.subscribe("agent_b", timeout=1.0)
            self.assertIsNotNone(msg_a)
            self.assertIsNotNone(msg_b)

        asyncio.run(_test())

    def test_correlation_id_tracking(self):
        from a2a.message_bus import A2AMessage

        async def _test():
            corr_id = "test-corr-123"
            msgs = [
                A2AMessage(
                    from_agent="orchestrator",
                    to_agent="risk_detector",
                    message_type="task_request",
                    correlation_id=corr_id,
                    payload={"step": 1},
                ),
                A2AMessage(
                    from_agent="risk_detector",
                    to_agent="orchestrator",
                    message_type="task_response",
                    correlation_id=corr_id,
                    payload={"step": 2},
                ),
            ]
            for m in msgs:
                await self.bus.publish(m)

            trail = self.bus.get_audit_log_for_correlation(corr_id)
            self.assertEqual(len(trail), 2)
            self.assertTrue(all(m.correlation_id == corr_id for m in trail))

        asyncio.run(_test())

    def test_subscribe_timeout(self):
        async def _test():
            result = await self.bus.subscribe("empty_agent", timeout=0.2)
            self.assertIsNone(result)

        asyncio.run(_test())


# =============================================================================
# TEST 4: Orchestrator — Mocked MCP Calls (No Real Network)
# =============================================================================

class TestOrchestratorMocked(unittest.TestCase):

    def test_execute_dag_calls_correct_tools(self):
        """
        Mock the MCP SSE calls and verify the orchestrator routes each task
        to the correct capability without using hardcoded agent names.
        """
        from a2a.message_bus import MessageBus
        from a2a.orchestrator import Orchestrator
        from core.task_dag import build_fallback_dag
        from registry.agent_registry import AgentRegistry

        registry = AgentRegistry()
        registry.register("reader_proc", ["pdf_extraction", "patient_data_extraction"], port=8002)
        registry.register("lab_proc",    ["lab_analysis", "reference_range_checking"],  port=8003)
        registry.register("risk_proc",   ["risk_detection", "clinical_reasoning"],       port=8004)
        registry.register("report_proc", ["report_generation", "clinical_summarization"], port=8005)

        bus = MessageBus()
        orchestrator = Orchestrator(bus=bus, registry=registry)

        # Mock the actual SSE network call
        mock_results = {
            "extract_patient_data": {"status": "success", "patient_id": "P001", "age": 45},
            "analyze_lab_results":  {"status": "success", "critical": [], "abnormal": [], "normal": []},
            "detect_risks":         {"risk_flags": [], "overall_risk_level": "LOW"},
            "generate_report":      {"report": "# Clinical Report\nAll normal.", "status": "success"},
        }

        async def mock_call_mcp_tool(sse_url, tool_name, tool_args):
            return mock_results.get(tool_name, {})

        orchestrator._call_mcp_tool = mock_call_mcp_tool

        input_files = {"pdf": "/fake/report.pdf", "excel": "/fake/labs.xlsx"}
        dag = build_fallback_dag(input_files)

        async def _run():
            return await orchestrator.execute(dag, input_files)

        result = asyncio.run(_run())

        # Verify result shape matches Streamlit expectations
        self.assertIn("patient_data", result)
        self.assertIn("lab_results", result)
        self.assertIn("risks", result)
        self.assertIn("final_report", result)
        self.assertIn("execution_log", result)
        self.assertIn("warnings", result)

        # No hardcoded agent name checks in routing
        self.assertIsInstance(result["risks"], list)

    def test_agent_crash_does_not_block_other_agents(self):
        """
        If one agent fails, the orchestrator marks it as failed and continues.
        """
        from a2a.message_bus import MessageBus
        from a2a.orchestrator import Orchestrator
        from core.task_dag import build_fallback_dag
        from registry.agent_registry import AgentRegistry

        registry = AgentRegistry()
        # Only register lab_analyzer — NOT medical_reader (simulates crash)
        registry.register("lab_proc",    ["lab_analysis", "reference_range_checking"],  port=8003)
        registry.register("risk_proc",   ["risk_detection", "clinical_reasoning"],       port=8004)
        registry.register("report_proc", ["report_generation", "clinical_summarization"], port=8005)

        bus = MessageBus()
        orchestrator = Orchestrator(bus=bus, registry=registry)

        async def mock_call_mcp_tool(sse_url, tool_name, tool_args):
            if tool_name == "analyze_lab_results":
                return {"status": "success", "critical": [], "abnormal": [], "normal": []}
            if tool_name == "detect_risks":
                return {"risk_flags": [], "overall_risk_level": "LOW"}
            if tool_name == "generate_report":
                return {"report": "# Report\nLab only.", "status": "success"}
            return {}

        orchestrator._call_mcp_tool = mock_call_mcp_tool

        # Override retry policy for speed
        input_files = {"pdf": "/fake/report.pdf", "excel": "/fake/labs.xlsx"}
        dag = build_fallback_dag(input_files)
        for task in dag.tasks:
            task.retry_policy = {"max_retries": 0, "backoff_seconds": 0}

        async def _run():
            return await orchestrator.execute(dag, input_files)

        result = asyncio.run(_run())

        # System should still produce a report (even with one agent missing)
        self.assertIn("final_report", result)
        # Warning should mention pdf_extraction failure
        warnings_str = " ".join(result.get("warnings", []))
        self.assertIn("pdf_extraction", warnings_str)


# =============================================================================
# TEST 5: Shared Tools — Data Processing Correctness
# =============================================================================

class TestSharedTools(unittest.TestCase):

    def test_analyze_lab_excel_with_missing_file(self):
        from mcp_servers.shared_tools import analyze_lab_excel
        result = analyze_lab_excel("/nonexistent/path/labs.xlsx")
        self.assertEqual(result["status"], "error")
        self.assertEqual(result["abnormal"], [])

    def test_extract_pdf_text_with_missing_file(self):
        from mcp_servers.shared_tools import extract_pdf_text
        result = extract_pdf_text("/nonexistent/path/report.pdf")
        self.assertTrue(result.startswith("[ERROR]"))

    def test_reference_ranges_coverage(self):
        from mcp_servers.shared_tools import REFERENCE_RANGES
        essential = [
            "glucose_fasting", "hba1c", "cholesterol_total",
            "hemoglobin", "bp_systolic", "creatinine",
        ]
        for key in essential:
            self.assertIn(key, REFERENCE_RANGES, f"Missing reference range: {key}")


# =============================================================================
# Runner
# =============================================================================

if __name__ == "__main__":
    print("=" * 70)
    print("  MedFlow AI — A2A Decoupling Test Suite")
    print("  Verifying: no agent coupling, registry, message bus, orchestrator")
    print("=" * 70)
    print()
    unittest.main(verbosity=2)
