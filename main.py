"""
MedFlow AI - Main Process Manager
===================================
Launches all 5 MCP agent servers as independent OS subprocesses (SSE transport),
waits for them to become healthy, and provides a synchronous wrapper that
Streamlit can call without touching asyncio directly.

Registry is now SQLite-backed (registry.db) — shared across ALL processes
automatically. The old _bootstrap_registry() hack is no longer needed.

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
        "agent_id":     "planner",
        "script":       os.path.join(PROJECT_ROOT, "mcp_servers", "planner_server.py"),
        "port":         8001,
        "capabilities": ["planning", "dag_generation"],
    },
    {
        "agent_id":     "medical_reader",
        "script":       os.path.join(PROJECT_ROOT, "mcp_servers", "medical_reader_server.py"),
        "port":         8002,
        "capabilities": ["pdf_extraction", "patient_data_extraction"],
    },
    {
        "agent_id":     "lab_analyzer",
        "script":       os.path.join(PROJECT_ROOT, "mcp_servers", "lab_analyzer_server.py"),
        "port":         8003,
        "capabilities": ["lab_analysis", "reference_range_checking"],
    },
    {
        "agent_id":     "risk_detector",
        "script":       os.path.join(PROJECT_ROOT, "mcp_servers", "risk_detector_server.py"),
        "port":         8004,
        "capabilities": ["risk_detection", "clinical_reasoning"],
    },
    {
        "agent_id":     "report_generator",
        "script":       os.path.join(PROJECT_ROOT, "mcp_servers", "report_generator_server.py"),
        "port":         8005,
        "capabilities": ["report_generation", "clinical_summarization"],
    },
]

# ── Process management ────────────────────────────────────────────────────────

_supervisor = None
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")
os.makedirs(LOGS_DIR, exist_ok=True)
os.environ["LOGS_DIR"] = LOGS_DIR

def _launch_agent_script(script_path: str, agent_id: str):
    """Wrapper function bound to multiprocessing Process to execute the Python script natively."""
    python_exe = sys.executable
    log_path = os.path.join(LOGS_DIR, f"{agent_id}.log")
    with open(log_path, "w", buffering=1) as log_file:
        subprocess.run([python_exe, script_path], cwd=PROJECT_ROOT, stdout=log_file, stderr=log_file)


# ── Core API ──────────────────────────────────────────────────────────────

async def start_supervisor() -> None:
    """Bootstrap the Python Supervisor and loop the daemon state checker."""
    global _supervisor
    from core.supervisor import AgentSupervisor, AgentConfig
    import multiprocessing as mp
    import functools
    
    # 'spawn' is required on macOS; Linux defaults to 'fork' which is faster.
    # On Railway (Linux) we let it use the default fork method.
    import platform
    if platform.system() != "Linux":
        mp.set_start_method('spawn', force=True)
    
    configs = [
        AgentConfig(
            agent_id=spec["agent_id"],
            agent_type="mcp_server",
            launcher_fn=functools.partial(_launch_agent_script, spec["script"], spec["agent_id"]),
            port=spec["port"],
        ) for spec in AGENT_SERVERS
    ]
    
    _supervisor = AgentSupervisor(configs)
    await _supervisor.start_all()
    asyncio.create_task(_supervisor.monitor_loop())

async def run_analysis(input_files: Dict[str, str]) -> Dict[str, Any]:
    from mcp import ClientSession
    from mcp.client.sse import sse_client
    from core.task_dag import build_dag_from_llm_response, build_fallback_dag, TaskDAG
    from a2a.orchestrator import Orchestrator
    from core.idempotency import idempotency_engine

    cached_result = idempotency_engine.get_cached_result(input_files)
    if cached_result:
        # Prevent double-fire mapping cached state identical
        return cached_result

    planner_url = "http://localhost:8001/sse"
    available_inputs = {
        "pdf":   input_files.get("pdf", ""),
        "excel": input_files.get("excel", ""),
        "notes": input_files.get("notes", ""),
    }

    try:
        logger.info("Calling Planner to generate Task DAG...")
        async with sse_client(planner_url) as (r, w):
            async with ClientSession(r, w) as session:
                await session.initialize()
                result = await session.call_tool("generate_task_dag", {"available_inputs": available_inputs})
                raw_text = result.content[0].text if result.content else "{}"
                dag_raw = json.loads(raw_text)

        dag = TaskDAG(**dag_raw)
    except Exception as e:
        logger.warning(f"Planner call failed ({e}), building fallback.")
        dag = build_fallback_dag(input_files)

    orchestrator = Orchestrator()
    final_result = await orchestrator.execute(dag, input_files)
    
    # Cache output to prevent re-execution of identical file inputs
    idempotency_engine.store_result(input_files, final_result)
    
    return final_result


def run_analysis_sync(input_files: Dict[str, str]) -> Dict[str, Any]:
    result_holder: Dict[str, Any] = {}

    def _worker():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            result_holder["result"] = loop.run_until_complete(run_analysis(input_files))
        except Exception as exc:
            logger.error(f"run_analysis failed: {exc}")
            result_holder["result"] = {
                "patient_data": {"status": "error"}, "lab_results": {"status": "error"},
                "risks": [], "final_report": f"Error: {exc}", "tasks": [],
                "execution_log": [], "warnings": [str(exc)], "performance": {}
            }
        finally:
            loop.close()

    t = threading.Thread(target=_worker, daemon=True)
    t.start()
    t.join(timeout=300)
    return result_holder.get("result", {})

def kill_processes_on_ports(ports: List[int]) -> None:
    """Cross-platform port cleanup. Uses taskkill on Windows, fuser/lsof on Linux/macOS."""
    import platform
    system = platform.system()
    for port in ports:
        try:
            if system == "Windows":
                output = subprocess.check_output(
                    f"netstat -ano | findstr :{port}", shell=True
                ).decode()
                for line in output.strip().split("\n"):
                    if "LISTENING" in line:
                        pid = line.strip().split()[-1]
                        if pid and pid != "0":
                            subprocess.call(
                                f"taskkill /F /PID {pid}",
                                shell=True,
                                stdout=subprocess.DEVNULL,
                                stderr=subprocess.DEVNULL,
                            )
            else:
                # Linux / macOS (Railway runs Linux)
                result = subprocess.run(
                    ["lsof", "-ti", f":{port}"],
                    capture_output=True, text=True
                )
                for pid in result.stdout.strip().split("\n"):
                    if pid.strip():
                        subprocess.call(
                            ["kill", "-9", pid.strip()],
                            stdout=subprocess.DEVNULL,
                            stderr=subprocess.DEVNULL,
                        )
        except Exception:
            pass

if __name__ == "__main__":
    import uvicorn
    from registry.agent_registry import create_registry_app

    print("Cleaning up residual ports...")
    kill_processes_on_ports([8000, 8001, 8002, 8003, 8004, 8005])

    def registry_worker():
        app = create_registry_app()
        uvicorn.run(app, host="0.0.0.0", port=8000, log_level="warning")

    t_reg = threading.Thread(target=registry_worker, daemon=True)
    t_reg.start()
    
    print("=" * 60)
    print("  MedFlow AI — A2A + MCP Production System")
    print("  Starting 5 independent agents via Process Supervisor...")
    print("=" * 60)

    loop = asyncio.new_event_loop()
    asyncio.set_event_loop(loop)
    
    try:
        loop.run_until_complete(start_supervisor())
        print("\n[OK] Supervisor and Agents ready!\nStreamlit UI: streamlit run app.py")
        loop.run_forever()
    except KeyboardInterrupt:
        print("Shutting down processes...")
        if _supervisor:
            loop.run_until_complete(_supervisor.stop_all())
    finally:
        loop.close()
