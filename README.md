# MedFlow AI — Complete Project Summary

## What This System Does

MedFlow AI is a **Clinical Workflow Intelligence** system that autonomously analyses patient data (PDF reports + Excel lab files) and produces a structured medical risk assessment report. It does this using **5 AI agents** that coordinate with each other using two industry-standard protocols: **A2A (Agent-to-Agent)** and **MCP (Model Context Protocol)**.

---

## The Journey: Before → After

### Before (Original Codebase)
The system was a monolithic LangGraph application:
- All 5 agents ran as Python functions in **one single process**
- They communicated through a **shared `ClinicalState` dictionary** — a classic anti-pattern
- Routing was fully hardcoded in `core/graph.py` with `graph.add_edge("planner", "reader")` — changing the workflow required editing code
- Tools (PDF reading, Excel parsing) were plain function calls inside `agents/tools.py`
- The entire thing would crash if any one agent failed

### After (Production A2A + MCP Architecture)
Each agent is a **completely independent OS-level process** running its own HTTP server. They speak to each other over a network via the MCP protocol, with zero shared memory.

---

## Architecture Diagram

```
┌─────────────────────────────────────────────────────────────────┐
│                    Streamlit UI (app.py)                         │
│     Uploads PDF / Excel → calls run_analysis_sync()             │
└──────────────────────────┬──────────────────────────────────────┘
                           │
┌──────────────────────────▼──────────────────────────────────────┐
│                  main.py — Process Manager                        │
│  • Launches all 5 agents as independent subprocesses             │
│  • TCP health-checks each port (no hanging SSE GET)             │
│  • Bootstraps the AgentRegistry in Streamlit's process          │
│  • run_analysis_sync() → delegates to async pipeline            │
└─────┬────────────────────────────────────────────────────────────┘
      │ MCP SSE (sse_client)
      │
┌─────▼─────────────────────────────────────────────────────────────────┐
│                    MCP Server Layer (mcp_servers/)                     │
│                                                                        │
│  planner_server.py   :8001  ──► generate_task_dag()                   │
│  medical_reader_server.py :8002 ──► extract_patient_data()            │
│  lab_analyzer_server.py   :8003 ──► analyze_lab_results()             │
│  risk_detector_server.py  :8004 ──► detect_risks()                    │
│  report_generator_server.py :8005 ──► generate_report()               │
│                                                                        │
│  All use: FastMCP (SSE transport) + @mcp.tool() + @mcp.resource()    │
└───────────────────────┬────────────────────────────────────────────────┘
                        │
         ┌──────────────▼──────────────┐
         │  registry/agent_registry.py  │
         │  Capability → Port mapping   │
         │  "pdf_extraction" → :8002    │
         │  "risk_detection" → :8004    │
         └──────────────┬──────────────┘
                        │ queried by
         ┌──────────────▼──────────────┐
         │   a2a/orchestrator.py        │
         │   Executes TaskDAG in        │
         │   topological (batched)      │
         │   order via A2AMessage bus   │
         └──────────────────────────────┘
```

---

## Every File Built / Changed

### 🆕 New Files Created

#### `mcp_servers/` — The 5 Independent Agent Servers

| File | Port | Capabilities | MCP Tool |
|---|---|---|---|
| `planner_server.py` | 8001 | `planning`, `dag_generation` | `generate_task_dag()` |
| `medical_reader_server.py` | 8002 | `pdf_extraction`, `patient_data_extraction` | `extract_patient_data()` |
| `lab_analyzer_server.py` | 8003 | `lab_analysis`, `reference_range_checking` | `analyze_lab_results()` |
| `risk_detector_server.py` | 8004 | `risk_detection`, `clinical_reasoning` | `detect_risks()` |
| `report_generator_server.py` | 8005 | `report_generation`, `clinical_summarization` | `generate_report()` |

Each server:
- Uses the **official `mcp` Python SDK** with `FastMCP`
- Exposes tools via `@mcp.tool()` decorator (JSON schema auto-generated)
- Exposes state via `@mcp.resource()` (accessible at `medflow://agent/latest_*`)
- Self-registers in the AgentRegistry on startup with its capabilities
- Runs on SSE transport (HTTP streaming), independently processable

#### `mcp_servers/llm_factory.py` — Shared LLM Factory
- Single source of truth for which AI model all agents use
- **Auto-picks Google Gemini** if `GOOGLE_API_KEY` is in `.env`
- Falls back to **OpenAI GPT-4o** if `OPENAI_API_KEY` is set instead
- Change the model in `.env` (`GEMINI_MODEL=gemini-2.0-flash`) without touching any agent code

#### `mcp_servers/shared_tools.py` — Low-Level Document Utilities
- `extract_pdf_text(path)` — reads PDF using `pypdf`, returns plain text
- `parse_excel_labs(path)` — reads Excel lab file using `openpyxl`, classifies values vs. reference ranges as `critical / abnormal / normal`

#### `registry/agent_registry.py` — Agent Discovery
- In-memory registry where each agent registers its: `agent_id`, `capabilities[]`, `port`, `sse_url`, `last_heartbeat`
- Supports **capability-based lookup**: "give me any live agent that can do `pdf_extraction`"
- TTL-based staleness detection — agents must heartbeat every 60s to stay "live"
- This is how the Orchestrator finds agents **dynamically at runtime** with zero hardcoding

#### `core/task_dag.py` — Task DAG Model
- `TaskNode` Pydantic model: `task_id`, `capability_required`, `depends_on[]`, `priority`, `input_keys[]`
- `TaskDAG` model with `tasks[]` and `planning_reasoning` string
- `build_dag_from_llm_response()` — parses the Planner's LLM JSON response into a validated DAG
- `build_fallback_dag()` — rule-based fallback if LLM is unavailable (infers from available file types)
- `PLANNER_DAG_PROMPT` — the LLM prompt that instructs the Planner to produce capability-only task lists (never agent names)
- Topological sort to determine parallel execution batches

#### `a2a/message_bus.py` — A2A Communication
- `A2AMessage` Pydantic model: `message_id`, `correlation_id`, `sender`, `receiver`, `payload`, `status`, `timestamp`
- `MessageBus` class backed by `asyncio.Queue` — fully async, no Redis dependency
- Automatic **audit logging** — every message is logged with sender → receiver + payload signature
- `correlation_id` tracking — all messages in one analysis run share a UUID for tracing

#### `a2a/orchestrator.py` — Task Execution Engine
- Takes a `TaskDAG` and executes it by resolving each `capability_required` to a live agent
- Batches tasks by topological layer (independent tasks run in parallel via `asyncio.gather`)
- For each task: looks up registry → opens MCP SSE session → calls the right tool → stores result in shared context dict
- Passes outputs of earlier tasks as inputs to later tasks (e.g., patient data from medical_reader goes into risk_detector)
- `_fallback_report()` — graceful degradation if LLM tools fail partially

#### `main.py` — Process Manager & Entry Point
- Launches all 5 agent servers as independent `subprocess.Popen` processes
- Redirects stdout/stderr to `logs/<agent_id>.log` — **fixes pipe buffer deadlock bug**
- `_is_port_open()` — TCP socket health check (replaced the hanging `httpx.get()` on SSE endpoint)
- `wait_for_agents()` — polls all 5 ports until responding, with configurable timeout
- `_bootstrap_registry()` — **cross-process fix**: when Streamlit calls `run_analysis_sync()`, it runs in a different OS process than `main.py`, so the in-memory registry is empty. This function TCP-probes all known ports and re-registers live agents in the calling process
- `run_analysis()` — async pipeline: bootstrap → call Planner → build DAG → execute via Orchestrator
- `run_analysis_sync()` — thread-safe wrapper using a dedicated thread with its own event loop (safe for Streamlit's threading model)

#### `test_a2a.py` — Comprehensive Test Suite
- 18 unit tests covering:
  - DAG generation and topological sort correctness
  - Registry capability-based discovery
  - Message bus routing and audit logging
  - Orchestrator failure handling (agent down gracefully)
  - Zero hardcoded agent name coupling verification

---

### 🔧 Bugs Fixed Along the Way

| Bug | Root Cause | Fix |
|---|---|---|
| `TypeError: FastMCP.run() got unexpected keyword 'host'` | `host`/`port` belong in the FastMCP **constructor**, not `run()` | Moved to `FastMCP("name", host="0.0.0.0", port=PORT)` |
| Agent processes blocked / froze silently | `stdout=subprocess.PIPE` fills OS pipe buffer and deadlocks the subprocess | Changed to `open(log_path, "w")` — writes to log files instead |
| Health check never detected agents (timeout always hit) | `httpx.get()` on an SSE streaming endpoint waits forever for a complete response body that never arrives | Replaced with TCP `socket.connect_ex()` check |
| "No live agent registered for capability X" in Streamlit | `AgentRegistry` is an in-memory singleton — `main.py` populates its copy, but Streamlit is a different OS process with an empty copy | Added `_bootstrap_registry()` which TCP-probes known ports and re-registers agents on every analysis call |
| `UnicodeEncodeError: 'charmap' codec` on startup print | Windows `cp1252` terminal can't render `✅` emoji in `print()` | Replaced emoji in `print()` statements with ASCII equivalents |
| "0 risks detected, report=191 chars" | All 5 MCP servers were hardcoded to use `OPENAI_API_KEY`, but `.env` only has `GOOGLE_API_KEY` → LLMs silently failed → 191-char skeleton fallback report | Created `llm_factory.py` that auto-selects Gemini if `GOOGLE_API_KEY` is present |

---

## Current System Status

```
✅ Agent routing & discovery  — Working perfectly
✅ MCP SSE transport           — All 5 servers on ports 8001-8005
✅ A2A message passing         — Correlation IDs, audit log
✅ Dynamic DAG planning        — No hardcoded agent names anywhere
✅ Cross-process registry      — Streamlit bootstraps its own registry
✅ LLM factory                 — Auto-selects Gemini / OpenAI
⏳ LLM responses               — Blocked by Google API free-tier quota
```

### To Run

```powershell
# Terminal 1 — keep running
python main.py

# Terminal 2
streamlit run app.py
```

### The Only Remaining Blocker
The Google Gemini free-tier API key (`GOOGLE_API_KEY` in `.env`) has hit its **daily request quota (limit = 0)**. The system works end-to-end — the agents route correctly, all tools are called, but the LLM calls inside the agents silently fail and fall back to a 191-char skeleton report.

**Fix options:**
1. Go to [aistudio.google.com/apikey](https://aistudio.google.com/apikey) → create a new key → paste into `.env`
2. Wait ~24 hours for the free-tier quota to reset
3. Add `OPENAI_API_KEY` to `.env` (llm_factory.py will automatically pick it up as fallback)
