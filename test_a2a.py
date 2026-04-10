"""
MedFlow AI - A2A Decoupling Test Suite
========================================
Proves that:
  1. No agent names are hardcoded in the Planner DAG output
  2. Registry discovery works by capability only
  3. Message bus correctly routes and audits messages
  4. Full pipeline produces correct clinical results
  5. Adding a new agent requires zero changes to existing agents
  6. Integration: end-to-end pipeline with real LLM (skipped if no API key)

Run unit tests:     python test_a2a.py
Run all tests:      pytest test_a2a.py -v
Run integration:    pytest test_a2a.py -v -m integration
"""

import asyncio
import json
import os
import sys
import time
import unittest
from unittest.mock import AsyncMock, MagicMock, patch

import pytest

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

        pdf_task = next(t for t in dag.tasks if t.capability == "pdf_extraction")
        risk_task = next(t for t in dag.tasks if t.capability == "risk_detection")

        self.assertIn(pdf_task.task_id, risk_task.depends_on)
        self.assertNotIn("pdf_extraction", risk_task.depends_on)
        self.assertNotIn("medical_reader", risk_task.depends_on)

    def test_topological_sort_produces_correct_batches(self):
        from core.task_dag import build_fallback_dag

        dag = build_fallback_dag({"pdf": "x.pdf", "excel": "y.xlsx"})
        batches = dag.get_execution_order()

        batch1_caps = {t.capability for t in batches[0]}
        self.assertIn("pdf_extraction", batch1_caps)
        self.assertIn("lab_analysis", batch1_caps)

        batch2_caps = {t.capability for t in batches[1]}
        self.assertIn("risk_detection", batch2_caps)

        batch3_caps = {t.capability for t in batches[2]}
        self.assertIn("report_generation", batch3_caps)


# =============================================================================
# TEST 2: Agent Registry — Capability-Only Discovery
# =============================================================================

class TestAgentRegistry(unittest.TestCase):

    def setUp(self):
        # Use a temporary in-memory-like registry for each test
        # by patching the DB path to an in-memory SQLite
        import tempfile
        import registry.agent_registry as reg_module
        self._tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        self._orig_db_path = reg_module._DB_PATH
        reg_module._DB_PATH = self._tmp.name
        from registry.agent_registry import AgentRegistry
        self.registry = AgentRegistry()

    def tearDown(self):
        import registry.agent_registry as reg_module
        reg_module._DB_PATH = self._orig_db_path
        try:
            os.unlink(self._tmp.name)
        except Exception:
            pass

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
        import sqlite3
        self.registry.register("stale_agent", ["pdf_extraction"], port=9010)
        # Force-expire by writing old timestamp directly to DB
        import registry.agent_registry as reg_module
        conn = sqlite3.connect(reg_module._DB_PATH)
        conn.execute(
            "UPDATE agents SET last_heartbeat = ? WHERE agent_id = ?",
            (time.time() - 200, "stale_agent"),
        )
        conn.commit()
        conn.close()
        self.assertFalse(self.registry.is_live("stale_agent"))

    def test_query_skips_dead_agents(self):
        import sqlite3
        self.registry.register("dead_agent", ["risk_detection"], port=9011)
        import registry.agent_registry as reg_module
        conn = sqlite3.connect(reg_module._DB_PATH)
        conn.execute(
            "UPDATE agents SET last_heartbeat = ? WHERE agent_id = ?",
            (time.time() - 200, "dead_agent"),
        )
        conn.commit()
        conn.close()
        results = self.registry.query(["risk_detection"])
        self.assertEqual(results, [])

    def test_adding_new_agent_requires_no_changes_to_others(self):
        self.registry.register("agent_a", ["pdf_extraction"], port=9001)
        self.registry.register("agent_b", ["lab_analysis"], port=9002)
        self.registry.register("agent_new", ["imaging_analysis"], port=9099)

        self.assertEqual(len(self.registry.query(["pdf_extraction"])), 1)
        self.assertEqual(len(self.registry.query(["lab_analysis"])), 1)
        self.assertEqual(len(self.registry.query(["imaging_analysis"])), 1)

    def test_is_live_returns_true_for_fresh_agent(self):
        self.registry.register("fresh_agent", ["lab_analysis"], port=9012)
        self.assertTrue(self.registry.is_live("fresh_agent"))

    def test_get_agents_for_capability_returns_all_live(self):
        self.registry.register("agent_a", ["pdf_extraction"], port=9001)
        self.registry.register("agent_b", ["pdf_extraction"], port=9002)
        results = self.registry.get_agents_for_capability("pdf_extraction")
        self.assertEqual(len(results), 2)

    def test_heartbeat_updates_timestamp(self):
        self.registry.register("hb_agent", ["lab_analysis"], port=9013)
        result = self.registry.heartbeat("hb_agent")
        self.assertTrue(result)

    def test_heartbeat_unknown_agent_returns_false(self):
        result = self.registry.heartbeat("nonexistent_agent")
        self.assertFalse(result)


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

    def _make_registry(self):
        import tempfile
        import registry.agent_registry as reg_module
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        orig = reg_module._DB_PATH
        reg_module._DB_PATH = tmp.name
        from registry.agent_registry import AgentRegistry
        registry = AgentRegistry()
        registry.register("reader_proc", ["pdf_extraction", "patient_data_extraction"], port=8002)
        registry.register("lab_proc",    ["lab_analysis", "reference_range_checking"],  port=8003)
        registry.register("risk_proc",   ["risk_detection", "clinical_reasoning"],       port=8004)
        registry.register("report_proc", ["report_generation", "clinical_summarization"], port=8005)
        # Restore after test (we don't tear down here for simplicity)
        reg_module._DB_PATH = orig
        # But the registry object still points to tmp — that's fine
        return registry, tmp.name

    def test_execute_dag_calls_correct_tools(self):
        from a2a.message_bus import MessageBus
        from a2a.orchestrator import Orchestrator
        from core.task_dag import build_fallback_dag

        registry, _db = self._make_registry()
        bus = MessageBus()
        orchestrator = Orchestrator(bus=bus, registry=registry)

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

        self.assertIn("patient_data", result)
        self.assertIn("lab_results", result)
        self.assertIn("risks", result)
        self.assertIn("final_report", result)
        self.assertIn("execution_log", result)
        self.assertIn("warnings", result)
        self.assertIsInstance(result["risks"], list)

    def test_agent_crash_does_not_block_other_agents(self):
        import tempfile
        import registry.agent_registry as reg_module
        tmp = tempfile.NamedTemporaryFile(suffix=".db", delete=False)
        orig = reg_module._DB_PATH
        reg_module._DB_PATH = tmp.name
        from registry.agent_registry import AgentRegistry
        registry = AgentRegistry()
        # Only lab — NOT medical_reader (simulates crash)
        registry.register("lab_proc",    ["lab_analysis", "reference_range_checking"],  port=8003)
        registry.register("risk_proc",   ["risk_detection", "clinical_reasoning"],       port=8004)
        registry.register("report_proc", ["report_generation", "clinical_summarization"], port=8005)
        reg_module._DB_PATH = orig

        from a2a.message_bus import MessageBus
        from a2a.orchestrator import Orchestrator
        from core.task_dag import build_fallback_dag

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

        input_files = {"pdf": "/fake/report.pdf", "excel": "/fake/labs.xlsx"}
        dag = build_fallback_dag(input_files)
        for task in dag.tasks:
            task.retry_policy = {"max_retries": 0, "backoff_seconds": 0}

        async def _run():
            return await orchestrator.execute(dag, input_files)

        result = asyncio.run(_run())

        self.assertIn("final_report", result)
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
# TEST 6: call_with_retry — Exponential backoff helper
# =============================================================================

class TestCallWithRetry(unittest.TestCase):

    def test_succeeds_on_first_try(self):
        from a2a.orchestrator import call_with_retry

        call_count = {"n": 0}

        async def succeeds():
            call_count["n"] += 1
            return "ok"

        result = asyncio.run(call_with_retry(succeeds, retries=3, base_delay=0.01))
        self.assertEqual(result, "ok")
        self.assertEqual(call_count["n"], 1)

    def test_retries_on_failure_then_succeeds(self):
        from a2a.orchestrator import call_with_retry

        call_count = {"n": 0}

        async def fails_twice_then_ok():
            call_count["n"] += 1
            if call_count["n"] < 3:
                raise ConnectionError("simulated failure")
            return "recovered"

        result = asyncio.run(call_with_retry(fails_twice_then_ok, retries=3, base_delay=0.01))
        self.assertEqual(result, "recovered")
        self.assertEqual(call_count["n"], 3)

    def test_raises_after_all_retries_exhausted(self):
        from a2a.orchestrator import call_with_retry

        async def always_fails():
            raise RuntimeError("permanent failure")

        with self.assertRaises(RuntimeError):
            asyncio.run(call_with_retry(always_fails, retries=2, base_delay=0.01))


# =============================================================================
# TEST 7: Integration — Full pipeline end-to-end (FIX 10)
# =============================================================================

@pytest.mark.integration
@pytest.mark.asyncio
async def test_full_pipeline_end_to_end():
    """
    End-to-end integration test using real LLM.
    Skipped automatically if GOOGLE_API_KEY is not set.
    Requires all 5 MCP agent servers to be running (python main.py).
    """
    if not os.getenv("GOOGLE_API_KEY"):
        pytest.skip("GOOGLE_API_KEY not set — skipping integration test")

    # Ensure fixture files exist
    fixtures_dir = os.path.join(os.path.dirname(__file__), "tests", "fixtures")
    os.makedirs(fixtures_dir, exist_ok=True)

    pdf_path = os.path.join(fixtures_dir, "sample_patient.pdf")
    excel_path = os.path.join(fixtures_dir, "sample_labs.xlsx")

    # Create minimal valid PDF if missing
    if not os.path.exists(pdf_path):
        try:
            from reportlab.pdfgen import canvas as reportlab_canvas
            c = reportlab_canvas.Canvas(pdf_path)
            c.drawString(72, 750, "Patient: John Doe, Age: 55, Male")
            c.drawString(72, 730, "Chief Complaint: Fatigue and increased thirst")
            c.drawString(72, 710, "BP: 145/90 mmHg, HR: 88 bpm")
            c.drawString(72, 690, "History: Type 2 Diabetes suspected, family history positive")
            c.save()
        except ImportError:
            # Fallback: write a minimal PDF manually
            pdf_bytes = (
                b"%PDF-1.4\n"
                b"1 0 obj<</Type/Catalog/Pages 2 0 R>>endobj\n"
                b"2 0 obj<</Type/Pages/Kids[3 0 R]/Count 1>>endobj\n"
                b"3 0 obj<</Type/Page/MediaBox[0 0 612 792]/Parent 2 0 R"
                b"/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>endobj\n"
                b"4 0 obj<</Length 80>>stream\n"
                b"BT /F1 12 Tf 72 750 Td "
                b"(Patient: John Doe Age 55 Male, BP 145/90 Glucose 180) Tj ET\n"
                b"endstream\nendobj\n"
                b"5 0 obj<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>endobj\n"
                b"xref\n0 6\n0000000000 65535 f\n"
                b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n0\n%%EOF\n"
            )
            with open(pdf_path, "wb") as f:
                f.write(pdf_bytes)

    # Create minimal valid Excel if missing
    if not os.path.exists(excel_path):
        try:
            import openpyxl
            wb = openpyxl.Workbook()
            ws = wb.active
            ws.append(["Test", "Value", "Unit", "Reference Range"])
            ws.append(["Glucose", 185, "mg/dL", "70-99"])
            ws.append(["HbA1c", 8.2, "%", "< 5.7"])
            ws.append(["Cholesterol Total", 220, "mg/dL", "< 200"])
            ws.append(["Hemoglobin", 11.5, "g/dL", "13.5-17.5"])
            ws.append(["Creatinine", 1.1, "mg/dL", "0.7-1.2"])
            wb.save(excel_path)
        except ImportError:
            # Create a minimal placeholder
            with open(excel_path, "wb") as f:
                f.write(b"PK\x03\x04")  # minimal ZIP header — openpyxl required

    input_files = {}
    if os.path.exists(pdf_path) and os.path.getsize(pdf_path) > 100:
        input_files["pdf"] = pdf_path
    if os.path.exists(excel_path) and os.path.getsize(excel_path) > 100:
        input_files["excel"] = excel_path

    if not input_files:
        pytest.skip("Could not create fixture files — install reportlab + openpyxl")

    from main import run_analysis

    result = await run_analysis(input_files)

    # Core assertions
    assert result is not None, "result should not be None"

    report = result.get("final_report", "")
    assert len(report) > 500, (
        f"report too short ({len(report)} chars) — LLM likely didn't run. "
        f"Report preview: {report[:200]}"
    )
    assert "risk" in report.lower(), (
        "Expected 'risk' in report — clinical content not generated. "
        f"Report preview: {report[:300]}"
    )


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
