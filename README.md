# MedFlow AI — Clinical Workflow Intelligence System

> An autonomous multi-agent system that analyses patient data and generates structured clinical risk assessment reports using A2A and MCP protocols.

---

## What It Does

MedFlow AI accepts three types of clinical input — PDF medical reports, Excel lab result files, and free-text doctor's notes — and autonomously routes them through a pipeline of 5 specialised AI agents. The result is a professional Markdown report ready for physician review, containing identified health risks, lab abnormalities, and a clinical summary.

The system is built on two industry-standard protocols:

- **MCP (Model Context Protocol)** — each agent exposes its capabilities as MCP tools over SSE transport, callable by any MCP-compatible client
- **A2A (Agent-to-Agent)** — a custom message bus tracks all inter-agent communication with correlation IDs and a full audit log

---

## Architecture

```
┌─────────────────────────────────────────────┐
│            Streamlit UI  (app.py)            │
│   Upload PDF / Excel / Notes → run analysis  │
└────────────────────┬────────────────────────┘
                     │
┌────────────────────▼────────────────────────┐
│          main.py — Process Manager           │
│  Spawns 5 agent subprocesses                 │
│  Writes stdout/stderr → logs/<agent>.log     │
└────────────────────┬────────────────────────┘
                     │  MCP SSE
┌────────────────────▼────────────────────────┐
│           5 Independent Agent Servers        │
│                                              │
│  planner_server.py         :8001             │
│  medical_reader_server.py  :8002             │
│  lab_analyzer_server.py    :8003             │
│  risk_detector_server.py   :8004             │
│  report_generator_server.py :8005            │
└────────────────────┬────────────────────────┘
                     │
        ┌────────────▼────────────┐
        │   registry/             │
        │   agent_registry.py     │
        │   SQLite-backed         │
        │   capability → port     │
        └────────────┬────────────┘
                     │
        ┌────────────▼────────────┐
        │   a2a/orchestrator.py   │
        │   Topological DAG exec  │
        │   Parallel batch tasks  │
        │   Exponential backoff   │
        └─────────────────────────┘
```

### Key Design Decisions

**No shared memory.** Agents run as independent OS-level processes. All data flows through the orchestrator — no shared state, no global variables.

**Capability-based routing.** The orchestrator never references agent names. It asks the registry: "give me a live agent that can do `pdf_extraction`." Zero hardcoding.

**LLM-generated task DAG.** The Planner agent uses an LLM to dynamically build a Directed Acyclic Graph of tasks based on what input types are available. Change the inputs, the DAG changes — no code edits required.

---

## The 5 Agents

| Agent | Port | Capabilities | MCP Tool |
|---|---|---|---|
| Planner | 8001 | `planning`, `dag_generation` | `generate_task_dag()` |
| Medical Reader | 8002 | `pdf_extraction`, `patient_data_extraction` | `extract_patient_data()` |
| Lab Analyzer | 8003 | `lab_analysis`, `reference_range_checking` | `analyze_lab_results()` |
| Risk Detector | 8004 | `risk_detection`, `clinical_reasoning` | `detect_risks()` |
| Report Generator | 8005 | `report_generation`, `clinical_summarization` | `generate_report()` |

Each agent self-registers into a shared SQLite registry on startup and sends a heartbeat every 30 seconds. Agents whose heartbeat is older than 60 seconds are considered offline and skipped by the orchestrator.

---

## Resilience & Production Features

**SQLite agent registry** — replaced the original in-memory dict. Cross-process safe (`check_same_thread=False`), persists across subprocess restarts, inspectable with any SQLite viewer.

**Live heartbeats** — each agent runs an `asyncio` background loop that refreshes its timestamp in the registry every 30s. Agents that crash are automatically evicted within 60 seconds.

**Exponential backoff retry** — all MCP tool calls are wrapped in `call_with_retry()` (3 attempts, `base_delay * 2^attempt` seconds). One transient failure does not kill a task.

**Multi-agent fallback** — if the primary agent for a capability is unavailable, the orchestrator queries the registry for all live agents with that capability and tries them in order.

**Rule-based LLM fallback** — if the Gemini API returns `429 RESOURCE_EXHAUSTED` or `404 NOT_FOUND`, agents fall back to deterministic clinical rules (e.g. glucose > 126 mg/dL triggers a diabetes alert). The pipeline never returns an empty report.

**Shared secret auth** — registry endpoints (`/register`, `/heartbeat`) require an `X-Agent-Secret` header matching `AGENT_SECRET` from `.env`. Rogue agents get `401 Unauthorized`.

**Health endpoints** — all 5 servers expose `GET /health` via `mcp.custom_route()` returning `{"status": "ok", "agent": "<name>", "port": <port>}`. No FastAPI dependency added.

**A2A audit log** — every inter-agent message is wrapped in an `A2AMessage` object with a `correlation_id`, sender, receiver, payload hash, and timestamp. Full audit trail for every analysis run.

---

## Project Structure

```
medflow/
├── app.py                           # Streamlit UI
├── main.py                          # Process manager
├── .env                             # API keys (GOOGLE_API_KEY, AGENT_SECRET)
├── registry.db                      # SQLite agent registry (auto-created)
├── mcp_servers/
│   ├── llm_factory.py               # Shared LLM selector (Gemini / OpenAI)
│   ├── shared_tools.py              # PDF (pdfplumber) + Excel (openpyxl) utils
│   ├── planner_server.py            # Port 8001
│   ├── medical_reader_server.py     # Port 8002
│   ├── lab_analyzer_server.py       # Port 8003
│   ├── risk_detector_server.py      # Port 8004
│   └── report_generator_server.py   # Port 8005
├── registry/
│   └── agent_registry.py            # SQLite-backed capability registry
├── core/
│   └── task_dag.py                  # TaskNode, TaskDAG, topological sort
├── a2a/
│   ├── message_bus.py               # A2AMessage, asyncio.Queue bus
│   └── orchestrator.py              # DAG executor with retry + fallback
├── logs/                            # Per-agent log files (auto-created)
└── test_a2a.py                      # Unit + integration tests
```

---

## Setup & Running

### 1. Install dependencies

```bash
pip install -r requirements.txt
```

### 2. Configure environment

```bash
# .env
GOOGLE_API_KEY=your_gemini_api_key_here
GEMINI_MODEL=gemini-2.0-flash
AGENT_SECRET=medflow-internal-secret
```

Get a free Gemini API key at [aistudio.google.com/apikey](https://aistudio.google.com/apikey).

### 3. Run

```bash
# Terminal 1 — keep this running
python main.py

# Terminal 2
streamlit run app.py
```

`main.py` launches all 5 agent servers, waits for each port to respond, and bootstraps the registry. The Streamlit UI appears at `http://localhost:8501`.

---

## Running Tests

```bash
# Unit tests only (no API key required)
pytest test_a2a.py -v

# Include end-to-end integration test (requires GOOGLE_API_KEY)
pytest test_a2a.py -v -m integration
```

The integration test uploads real fixture files, runs the full pipeline, and asserts the report is a genuine LLM-generated clinical summary (not a fallback skeleton).

---

## Technology Stack

| Layer | Technology |
|---|---|
| UI | Streamlit |
| Agent transport | MCP FastMCP (SSE) |
| Agent communication | Custom A2A message bus (asyncio) |
| Service discovery | SQLite agent registry |
| LLM | Google Gemini 2.0 Flash (OpenAI GPT-4o as fallback) |
| PDF parsing | pdfplumber |
| Excel parsing | openpyxl |
| HTTP client | httpx (async) |
| Language | Python 3.10+ |

---

## Monitoring

Agent logs are written to `logs/<agent_name>.log`. The Streamlit UI includes a live log viewer showing the last 20 lines from each agent in real time. Use the "Refresh logs" button to pull the latest output during an analysis run.

To check if all agents are healthy:

```bash
curl http://localhost:8001/health
curl http://localhost:8002/health
curl http://localhost:8003/health
curl http://localhost:8004/health
curl http://localhost:8005/health
```

Each returns `{"status": "ok", "agent": "<name>", "port": <port>}`.

---

## Known Constraints

- Free-tier Gemini API keys have a daily quota. If you hit a `429` error, the rule-based fallback activates automatically. To restore full LLM output, generate a new key or wait ~24 hours for the quota to reset.
- The system is designed for localhost deployment. To deploy remotely, update the registry URL and SSE endpoint references in `main.py` and `a2a/orchestrator.py`.