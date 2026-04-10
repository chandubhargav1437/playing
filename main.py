"""
MedFlow AI - Main Process Manager
===================================
Launches all 5 MCP agent servers as independent OS subprocesses (SSE transport),
waits for them to become healthy, and provides a synchronous wrapper that
Streamlit can call without touching asyncio directly.

Usage:
    # Start all servers (blocking — keeps them alive):
    python main.py

    # Or import the sync wrapper in Streamlit:
    from main import run_analysis_sync
    result = run_analysis_sync(input_files)
"""

import asyncio
import json
import logging
import os
import signal
import socket
import subprocess
import sys
import threading
import time
from typing import Any, Dict, List, Optional

from dotenv import load_dotenv

load_dotenv()
logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s │ %(levelname)-7s │ %(name)s │ %(message)s",
)
logger = logging.getLogger("medflow.main")

# ── Agent server specifications ───────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))

AGENT_SERVERS: List[Dict[str, Any]] = [
    {
        "agent_id":    "planner",
        "script":      os.path.join(PROJECT_ROOT, "mcp_servers", "planner_server.py"),
        "port":        8001,
        "capabilities": ["planning", "dag_generation"],
    },
    {
        "agent_id":    "medical_reader",
        "script":      os.path.join(PROJECT_ROOT, "mcp_servers", "medical_reader_server.py"),
        "port":        8002,
        "capabilities": ["pdf_extraction", "patient_data_extraction"],
    },
    {
        "agent_id":    "lab_analyzer",
        "script":      os.path.join(PROJECT_ROOT, "mcp_servers", "lab_analyzer_server.py"),
        "port":        8003,
        "capabilities": ["lab_analysis", "reference_range_checking"],
    },
    {
        "agent_id":    "risk_detector",
        "script":      os.path.join(PROJECT_ROOT, "mcp_servers", "risk_detector_server.py"),
        "port":        8004,
        "capabilities": ["risk_detection", "clinical_reasoning"],
    },
    {
        "agent_id":    "report_generator",
        "script":      os.path.join(PROJECT_ROOT, "mcp_servers", "report_generator_server.py"),
        "port":        8005,
        "capabilities": ["report_generation", "clinical_summarization"],
    },
]

# ── Process management ────────────────────────────────────────────────────────

_procs: List[subprocess.Popen] = []


# ── Log directory ─────────────────────────────────────────────────────────────
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
os.makedirs(LOGS_DIR, exist_ok=True)


def _is_port_open(host: str, port: int, timeout: float = 1.0) -> bool:
    """TCP socket check — True if a server is accepting connections on the port."""
    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.settimeout(timeout)
    try:
        result = sock.connect_ex((host, port))
        return result == 0
    except Exception:
        return False
    finally:
        sock.close()


def start_agent_servers() -> None:
    """
    Launch all MCP agent servers as independent subprocesses.
    stdout/stderr are written to logs/<agent_id>.log to prevent
    pipe buffer blocking (a classic subprocess gotcha).
    """
    global _procs
    python_exe = sys.executable

    for spec in AGENT_SERVERS:
        log_path = os.path.join(LOGS_DIR, f"{spec['agent_id']}.log")
        log_file = open(log_path, "w", buffering=1)  # line-buffered
        logger.info(
            f"Launching [{spec['agent_id']}] → port {spec['port']}  "
            f"(log: logs/{spec['agent_id']}.log)"
        )
        proc = subprocess.Popen(
            [python_exe, spec["script"]],
            cwd=PROJECT_ROOT,
            stdout=log_file,
            stderr=log_file,
        )
        _procs.append(proc)

    logger.info(f"All {len(_procs)} agent servers launched.")


def stop_agent_servers() -> None:
    """Terminate all running agent subprocesses."""
    for proc in _procs:
        try:
            proc.terminate()
        except Exception:
            pass
    _procs.clear()
    logger.info("All agent servers stopped.")


def wait_for_agents(timeout: float = 90.0, poll_interval: float = 3.0) -> bool:
    """
    Poll each agent port via TCP socket until all are accepting connections,
    or until timeout is reached.

    TCP socket check avoids the httpx SSE streaming hang (httpx.get() on an
    SSE endpoint waits forever for a complete response body).
    """
    deadline = time.time() + timeout
    pending = {spec["agent_id"]: spec["port"] for spec in AGENT_SERVERS}

    logger.info(f"Waiting for {len(pending)} agents to become ready (timeout={timeout}s)...")

    while pending and time.time() < deadline:
        for agent_id in list(pending.keys()):
            port = pending[agent_id]
            if _is_port_open("127.0.0.1", port):
                logger.info(f"[{agent_id}] ✅ Ready on port {port}")
                pending.pop(agent_id)

                # Register in the in-process registry
                from registry.agent_registry import agent_registry
                spec = next(s for s in AGENT_SERVERS if s["agent_id"] == agent_id)
                agent_registry.register(
                    agent_id=agent_id,
                    capabilities=spec["capabilities"],
                    port=port,
                )

        if pending:
            time.sleep(poll_interval)

    if pending:
        logger.warning(
            f"Timed out waiting for agents: {list(pending.keys())}. "
            f"Check logs/ directory for startup errors."
        )
        return False
    return True


# ── Heartbeat background task ─────────────────────────────────────────────────

async def _heartbeat_loop() -> None:
    """Update registry heartbeats every 30 s for all live agents."""
    from registry.agent_registry import agent_registry
    while True:
        await asyncio.sleep(30)
        for spec in AGENT_SERVERS:
            agent_registry.heartbeat(spec["agent_id"])


# ── Registry bootstrap (cross-process fix) ────────────────────────────────────

def _bootstrap_registry() -> None:
    """
    Populate the in-memory AgentRegistry of the CALLING process by TCP-probing
    the known agent ports.

    WHY THIS IS NEEDED:
    main.py runs as one process and populates its own registry.
    Streamlit (app.py) is a completely separate Python process with its own
    empty registry singleton. Before the Orchestrator can route tasks by
    capability, the registry in this process must be seeded with the live agents.
    """
    from registry.agent_registry import agent_registry
    registered_any = False
    for spec in AGENT_SERVERS:
        if _is_port_open("127.0.0.1", spec["port"]):
            if not agent_registry.get_agent(spec["agent_id"]):
                agent_registry.register(
                    agent_id=spec["agent_id"],
                    capabilities=spec["capabilities"],
                    port=spec["port"],
                )
                registered_any = True
            else:
                # Refresh heartbeat to reset TTL
                agent_registry.heartbeat(spec["agent_id"])
        else:
            logger.warning(
                f"[Bootstrap] Agent '{spec['agent_id']}' not reachable on port "
                f"{spec['port']} — is main.py running?"
            )

    if registered_any:
        from registry.agent_registry import agent_registry as reg
        count = len(reg.list_all())
        logger.info(f"[Bootstrap] Registry populated — {count} live agents registered")


# ── Core async analysis pipeline ──────────────────────────────────────────────

async def run_analysis(input_files: Dict[str, str]) -> Dict[str, Any]:
    """
    Full async pipeline:
      1. Bootstrap registry in this process (TCP-probe live agent ports)
      2. Call Planner MCP server → generate capability-based Task DAG
      3. Pass DAG to Orchestrator → executes tasks via MCP/SSE
      4. Return structured result dict (Streamlit-compatible)
    """
    from mcp import ClientSession
    from mcp.client.sse import sse_client
    from core.task_dag import build_dag_from_llm_response, build_fallback_dag, TaskDAG
    from a2a.orchestrator import Orchestrator

    # ── Step 0: Seed registry in this process ─────────────────────────────────
    _bootstrap_registry()

    planner_url = "http://localhost:8001/sse"
    available_inputs = {
        "pdf":   bool(input_files.get("pdf")),
        "excel": bool(input_files.get("excel")),
        "notes": bool(input_files.get("notes")),
    }

    try:
        logger.info("Calling Planner to generate Task DAG...")
        async with sse_client(planner_url) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                result = await session.call_tool(
                    "generate_task_dag",
                    {"available_inputs": available_inputs},
                )
                raw_text = result.content[0].text if result.content else "{}"
                dag_raw = json.loads(raw_text)

        # dag_raw is already the TaskDAG model_dump() from planner_server
        dag = TaskDAG(**dag_raw)
        logger.info(
            f"DAG received: {len(dag.tasks)} tasks — {dag.planning_reasoning}"
        )

    except Exception as e:
        logger.warning(f"Planner call failed ({e}), building fallback DAG")
        dag = build_fallback_dag(input_files)

    # ── Step 2: Orchestrator executes DAG ─────────────────────────────────────
    orchestrator = Orchestrator()
    return await orchestrator.execute(dag, input_files)


# ── Streamlit-safe synchronous wrapper ────────────────────────────────────────

def run_analysis_sync(input_files: Dict[str, str]) -> Dict[str, Any]:
    """
    Synchronous wrapper for run_analysis().
    Runs the async pipeline in a dedicated thread with its own event loop,
    so Streamlit's main thread is never blocked by asyncio.run().
    """
    result_holder: Dict[str, Any] = {}

    def _worker():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result_holder["result"] = loop.run_until_complete(run_analysis(input_files))
        except Exception as exc:
            logger.error(f"run_analysis failed: {exc}")
            result_holder["result"] = {
                "patient_data":  {"status": "error"},
                "lab_results":   {"status": "error"},
                "risks":         [],
                "final_report":  f"Pipeline error: {exc}",
                "tasks":         [],
                "execution_log": [f"❌ Pipeline error: {exc}"],
                "warnings":      [str(exc)],
            }
        finally:
            loop.close()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=300)  # 5-minute hard limit

    return result_holder.get("result", {
        "patient_data": {}, "lab_results": {}, "risks": [],
        "final_report": "", "tasks": [], "execution_log": [], "warnings": [],
    })


# ── CLI entry point ────────────────────────────────────────────────────────────

if __name__ == "__main__":
    import atexit

    atexit.register(stop_agent_servers)

    def _sigterm(sig, frame):
        stop_agent_servers()
        sys.exit(0)

    signal.signal(signal.SIGTERM, _sigterm)
    if hasattr(signal, "SIGINT"):
        signal.signal(signal.SIGINT, _sigterm)

    print("=" * 60)
    print("  MedFlow AI — A2A + MCP Production System")
    print("  Starting 5 independent MCP agent servers...")
    print("=" * 60)

    start_agent_servers()

    print("\nWaiting for all agents to become healthy...")
    healthy = wait_for_agents(timeout=60)

    if not healthy:
        print("[FAIL] Some agents failed to start. Check logs/ directory for errors.")
        stop_agent_servers()
        sys.exit(1)

    print("\n[OK] All agents ready!")
    print("\nAgent Registry:")
    from registry.agent_registry import agent_registry
    for a in agent_registry.list_all():
        print(f"  * {a.agent_id:20s} {a.sse_url}  caps={a.capabilities}")

    print("\nStreamlit UI:  streamlit run app.py")
    print("Press Ctrl+C to stop all agents.\n")

    try:
        # Keep main process alive; agents run as subprocesses
        while True:
            time.sleep(30)
            for spec in AGENT_SERVERS:
                agent_registry.heartbeat(spec["agent_id"])
    except KeyboardInterrupt:
        pass
    finally:
        stop_agent_servers()
