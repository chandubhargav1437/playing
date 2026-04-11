"""
MedFlow AI - Streamlit UI (A2A + MCP Edition)
===============================================
The UI is unchanged from the user perspective.
Internally it calls run_analysis_sync() which routes through MCP servers
rather than the old LangGraph shared-state graph.

Prerequisite: Run `python main.py` in a separate terminal first to start
all 5 MCP agent servers, then launch this with `streamlit run app.py`.
"""

import html
import os
import tempfile
import time

import streamlit as st

# Must be first Streamlit call
st.set_page_config(
    page_title="MedFlow AI",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)

# ── Constants ──────────────────────────────────────────────────────────────────

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")

AGENT_LOG_FILES = [
    ("🧠 Planner",          "planner"),
    ("📄 Medical Reader",   "medical_reader"),
    ("📊 Lab Analyzer",     "lab_analyzer"),
    ("🚨 Risk Detector",    "risk_detector"),
    ("📝 Report Generator", "report_generator"),
]


def main():
    # ── Custom CSS ────────────────────────────────────────────────────────────
    st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Outfit:wght@300;400;500;600;700&family=Inter:wght@400;500;600&display=swap');

        .stApp { 
            font-family: 'Inter', sans-serif;
            background-color: #f8fafc;
        }

        h1, h2, h3, h4, h5, h6 { font-family: 'Outfit', sans-serif !important; }

        header[data-testid="stHeader"] { background-color: transparent !important; }

        /* Main animated gradient header */
        .main-header {
            position: relative;
            padding: 3rem;
            border-radius: 24px;
            margin-bottom: 2.5rem;
            color: white;
            overflow: hidden;
            background: linear-gradient(-45deg, #0f172a, #1e3a8a, #0f766e, #047857);
            background-size: 400% 400%;
            animation: gradientBG 15s ease infinite;
            box-shadow: 0 20px 40px -15px rgba(15, 118, 110, 0.4);
        }

        @keyframes gradientBG {
            0% { background-position: 0% 50%; }
            50% { background-position: 100% 50%; }
            100% { background-position: 0% 50%; }
        }

        /* Glassmorphic overlay for header content */
        .header-content {
            position: relative;
            z-index: 2;
            background: rgba(255, 255, 255, 0.03);
            backdrop-filter: blur(10px);
            border: 1px solid rgba(255, 255, 255, 0.1);
            padding: 2rem;
            border-radius: 16px;
        }

        .main-header h1 { 
            margin: 0; 
            font-size: 2.8rem; 
            font-weight: 700; 
            letter-spacing: -0.02em;
            background: linear-gradient(to right, #ffffff, #cbd5e1);
            -webkit-background-clip: text;
            -webkit-text-fill-color: transparent;
        }
        .main-header p  { 
            margin: 0.8rem 0 0 0; 
            opacity: 0.9; 
            font-size: 1.15rem; 
            font-weight: 300;
        }

        .arch-badge {
            display: inline-flex;
            align-items: center;
            background: rgba(255, 255, 255, 0.1);
            border: 1px solid rgba(255, 255, 255, 0.2);
            border-radius: 30px;
            padding: 0.4rem 1rem;
            font-size: 0.85rem;
            margin-top: 1.2rem;
            font-weight: 500;
            backdrop-filter: blur(4px);
            transition: all 0.3s ease;
        }
        .arch-badge:hover {
            background: rgba(255, 255, 255, 0.2);
            transform: translateY(-2px);
        }

        /* Logs timeline with smooth left border and soft background */
        .log-entry {
            padding: 0.8rem 1.2rem;
            margin: 0.5rem 0;
            border-radius: 12px;
            font-size: 0.95rem;
            border-left: 4px solid;
            transition: all 0.2s ease;
            background: white;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        }
        .log-entry:hover { transform: translateX(4px); box-shadow: 0 4px 6px rgba(0,0,0,0.05); }

        .log-planner { border-color: #6366f1; color: #312e81; }
        .log-reader  { border-color: #10b981; color: #064e3b; }
        .log-lab     { border-color: #f59e0b; color: #78350f; }
        .log-risk    { border-color: #ef4444; color: #7f1d1d; }
        .log-report  { border-color: #0ea5e9; color: #0c4a6e; }
        .log-warning { border-color: #eab308; color: #713f12; }
        .log-success { border-color: #22c55e; color: #14532d; }
        .log-orch    { border-color: #8b5cf6; color: #4c1d95; }

        /* Dashboard Cards */
        .metric-card {
            background: white;
            border: 1px solid rgba(226, 232, 240, 0.8);
            border-radius: 16px;
            padding: 1.8rem;
            text-align: center;
            box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05), 0 2px 4px -1px rgba(0,0,0,0.03);
            transition: all 0.3s cubic-bezier(0.4, 0, 0.2, 1);
            position: relative;
            overflow: hidden;
        }
        .metric-card::before {
            content: '';
            position: absolute;
            top: 0; left: 0; right: 0; height: 4px;
            background: linear-gradient(90deg, #0ea5e9, #10b981);
            opacity: 0;
            transition: opacity 0.3s ease;
        }
        .metric-card:hover {
            transform: translateY(-5px);
            box-shadow: 0 20px 25px -5px rgba(0,0,0,0.1), 0 10px 10px -5px rgba(0,0,0,0.04);
        }
        .metric-card:hover::before { opacity: 1; }
        .metric-card h3 { margin: 0; font-size: 2.8rem; font-weight: 700; line-height: 1.2; }
        .metric-card p  { margin: 0.5rem 0 0 0; font-size: 1rem; color: #64748b; font-weight: 500; }

        /* Risk Cards */
        .risk-card {
            background: white;
            border-radius: 16px;
            padding: 1.5rem;
            margin: 0.8rem 0;
            box-shadow: 0 4px 6px -1px rgba(0,0,0,0.05);
            border: 1px solid #e2e8f0;
            position: relative;
            overflow: hidden;
            transition: all 0.3s ease;
        }
        .risk-card:hover { box-shadow: 0 10px 15px -3px rgba(0,0,0,0.1); }
        .risk-card::before { content: ''; position: absolute; left: 0; top: 0; bottom: 0; width: 6px; }
        .risk-high::before { background: #ef4444; }
        .risk-mod::before  { background: #f59e0b; }
        .risk-low::before  { background: #22c55e; }

        .risk-card h4 { margin-top: 0; font-family: 'Outfit', sans-serif; font-size: 1.2rem; color: #0f172a; }
        .risk-card p { margin: 0.4rem 0; font-size: 0.95rem; color: #475569; }
        .risk-card strong { color: #1e293b; font-weight: 600; }

        .agent-pill {
            display: inline-flex;
            align-items: center;
            background: linear-gradient(135deg, #f8fafc, #f1f5f9);
            border: 1px solid #e2e8f0;
            border-radius: 20px;
            padding: 0.3rem 0.8rem;
            font-size: 0.85rem;
            font-weight: 600;
            margin: 0.2rem;
            color: #334155;
            box-shadow: 0 1px 2px rgba(0,0,0,0.05);
        }

        /* Button overrides */
        [data-testid="baseButton-primary"] {
            background: linear-gradient(135deg, #0d9488, #0f766e) !important;
            border: none !important;
            box-shadow: 0 4px 14px 0 rgba(13, 148, 136, 0.39) !important;
            font-weight: 600 !important;
            border-radius: 10px !important;
            transition: all 0.3s ease !important;
        }
        [data-testid="baseButton-primary"]:hover {
            transform: translateY(-2px) !important;
            box-shadow: 0 6px 20px rgba(13, 148, 136, 0.5) !important;
        }
        
    </style>
    """, unsafe_allow_html=True)

    # ── Header ────────────────────────────────────────────────────────────────
    st.markdown("""
    <div class="main-header">
        <div class="header-content">
            <h1>🏥 MedFlow AI</h1>
            <p>Autonomous Clinical Workflow Intelligence with Explainable AI</p>
            <span class="arch-badge">⚡ A2A + MCP Architecture &nbsp;·&nbsp; SSE Transport &nbsp;·&nbsp; 5 Independent Agents</span>
        </div>
    </div>
    """, unsafe_allow_html=True)

    # ── Agent Status ────────────────────────────────────────────────────────
    st.markdown("### 🤖 Agent Status")
    _show_agent_status()
    st.markdown("---")

    # ── Upload Section ────────────────────────────────────────────────────────
    st.markdown("### 📁 Upload Patient Data")
    st.markdown("Upload one or more files to begin analysis.")
    
    upload_col1, upload_col2, upload_col3 = st.columns(3)
    with upload_col1:
        pdf_file   = st.file_uploader("📄 Medical Report (PDF)", type=["pdf"], key="pdf")
    with upload_col2:
        excel_file = st.file_uploader("📊 Lab Results (Excel)", type=["xlsx", "xls"], key="excel")
    with upload_col3:
        notes_text = st.text_area(
            "📝 Doctor's Notes (optional)", height=120, key="notes",
            placeholder="Enter clinical observations..."
        )

    st.markdown("<br>", unsafe_allow_html=True)
    run_cols = st.columns([1, 2, 1])
    with run_cols[1]:
        run_button = st.button(
            "🚀 Run MedFlow AI Analysis",
            use_container_width=True,
            type="primary",
        )
    st.markdown("---")

    # ── Main area ─────────────────────────────────────────────────────────────
    if not run_button:
        _show_landing()
        # Still show log viewer on landing page
        _show_live_agent_logs()
        return

    if not pdf_file and not excel_file and not notes_text:
        st.error("⚠️ Please upload at least one file or enter doctor's notes.")
        return

    # Save uploaded files to temp dir
    input_files = {}
    temp_dir = tempfile.mkdtemp()

    if pdf_file:
        pdf_path = os.path.join(temp_dir, "uploaded_report.pdf")
        with open(pdf_path, "wb") as f:
            f.write(pdf_file.getbuffer())
        input_files["pdf"] = pdf_path

    if excel_file:
        excel_path = os.path.join(temp_dir, "uploaded_labs.xlsx")
        with open(excel_path, "wb") as f:
            f.write(excel_file.getbuffer())
        input_files["excel"] = excel_path

    if notes_text.strip():
        input_files["notes"] = notes_text.strip()

    # Show input summary
    cols = st.columns(3)
    with cols[0]:
        st.markdown(f"{'✅' if 'pdf' in input_files else '➖'} **PDF Report**")
    with cols[1]:
        st.markdown(f"{'✅' if 'excel' in input_files else '➖'} **Lab Results**")
    with cols[2]:
        st.markdown(f"{'✅' if 'notes' in input_files else '➖'} **Doctor Notes**")

    st.markdown("---")
    _run_analysis(input_files)

    # ── Live agent logs (FIX 11) — below main analysis output ─────────────────
    st.markdown("---")
    _show_live_agent_logs()


# ── Agent status sidebar widget ───────────────────────────────────────────────

def _show_agent_status():
    """Show which MCP agent servers are reachable via TCP socket check."""
    import socket
    agents = [
        ("🧠 Planner",          8001),
        ("📄 Medical Reader",   8002),
        ("📊 Lab Analyzer",     8003),
        ("🚨 Risk Detector",    8004),
        ("📝 Report Generator", 8005),
    ]
    html_status = '<div style="display: flex; gap: 10px; flex-wrap: wrap; margin-bottom: 20px;">'
    for name, port in agents:
        sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
        sock.settimeout(0.5)
        try:
            result = sock.connect_ex(("127.0.0.1", port))
            color = "#22c55e" if result == 0 else "#ef4444"
        except Exception:
            color = "#ef4444"
        finally:
            sock.close()
        html_status += f'<span class="agent-pill" style="border-left: 4px solid {color};">{name} (:{port})</span>'
    html_status += '</div>'
    st.markdown(html_status, unsafe_allow_html=True)


# ── Live agent logs viewer (FIX 11) ───────────────────────────────────────────

def _show_live_agent_logs():
    """
    Display the last 20 lines of each agent's log file in a collapsible expander.
    A Refresh button triggers st.rerun() to reload the latest log content.
    """
    st.markdown("### 📋 Live Agent Logs")

    if st.button("🔄 Refresh logs", key="refresh_logs_btn"):
        st.rerun()

    with st.expander("Live agent logs", expanded=True):
        cols = st.columns(len(AGENT_LOG_FILES))

        for col, (agent_label, agent_id) in zip(cols, AGENT_LOG_FILES):
            log_path = os.path.join(LOGS_DIR, f"{agent_id}.log")
            with col:
                st.caption(agent_label)
                if not os.path.exists(log_path):
                    st.caption("not started")
                else:
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                            lines = f.readlines()
                        last_20 = "".join(lines[-20:]) if lines else "(empty log)"
                        st.code(last_20, language=None)
                    except Exception as exc:
                        st.caption(f"error reading log: {exc}")


# ── Analysis runner ───────────────────────────────────────────────────────────

def _run_analysis(input_files: dict):
    """Call run_analysis_sync() and display results in real-time."""
    from main import run_analysis_sync

    log_container = st.container()
    log_container.markdown("### 🔄 Execution Timeline")
    log_placeholder = log_container.empty()

    progress_bar = st.progress(0, text="Submitting to A2A message bus...")
    displayed_logs: list = []

    with st.spinner("MedFlow AI agents are processing…"):
        final_result = run_analysis_sync(input_files)

    progress_bar.progress(1.0, text="✅ Analysis complete!")

    for entry in final_result.get("execution_log", []):
        if entry not in displayed_logs:
            displayed_logs.append(entry)

    log_html = ""
    for entry in displayed_logs:
        css_class = _get_log_class(entry)
        log_html += f'<div class="log-entry {css_class}">{html.escape(entry)}</div>'
    log_placeholder.markdown(log_html, unsafe_allow_html=True)

    st.session_state["final_result"] = final_result

    st.markdown("---")

    # ── Results Tabs ──────────────────────────────────────────────────────────
    tab_report, tab_risks, tab_labs, tab_patient, tab_planner, tab_chat = st.tabs([
        "📝 Clinical Report",
        "🚨 Risk Assessment",
        "📊 Lab Results",
        "👤 Patient Data",
        "🧠 Planner DAG",
        "💬 Q&A Chat",
    ])

    with tab_report:
        report = final_result.get("final_report", "")
        if report:
            st.markdown(report)
        else:
            st.info("No report generated.")

    with tab_risks:
        _display_risks(final_result.get("risks", []))

    with tab_labs:
        _display_labs(final_result.get("lab_results", {}))

    with tab_patient:
        _display_patient(final_result.get("patient_data", {}))

    with tab_planner:
        _display_planner(final_result.get("tasks", []))

    with tab_chat:
        _display_interactive_chat()

    # ── Warnings ──────────────────────────────────────────────────────────────
    for w in final_result.get("warnings", []):
        st.warning(w)


# ── Log class mapper ──────────────────────────────────────────────────────────

def _get_log_class(entry: str) -> str:
    if "Orchestrator" in entry or "DAG" in entry or "Batch" in entry or "corr=" in entry:
        return "log-orch"
    if "Planner" in entry or "plan" in entry.lower():
        return "log-planner"
    if "medical_reader" in entry or "MedicalReader" in entry or "PDF" in entry:
        return "log-reader"
    if "lab_analyzer" in entry or "LabAnalyzer" in entry or "lab_analysis" in entry:
        return "log-lab"
    if "risk_detector" in entry or "RiskDetector" in entry or "risk_detection" in entry:
        return "log-risk"
    if "report_generator" in entry or "ReportGenerator" in entry or "report_generation" in entry:
        return "log-report"
    if "⚠️" in entry or "failed" in entry.lower():
        return "log-warning"
    if "✅" in entry or "complete" in entry.lower():
        return "log-success"
    return ""


# ── Landing page ──────────────────────────────────────────────────────────────

def _show_landing():
    st.markdown("### 👋 Welcome to MedFlow AI")
    st.markdown("""
    Upload patient files using the **sidebar** and click **Run Analysis** to begin.

    **What this system does (A2A + MCP Architecture):**
    1. 🔍 **Discovers Agents** — Registry resolves capabilities to live MCP servers
    2. 🗺️ **Plans** — Planner generates a capability-based Task DAG (no hardcoded names)
    3. 📄 **Reads** — Medical Reader MCP server extracts structured data from PDFs
    4. 📊 **Analyzes** — Lab Analyzer MCP server checks values against reference ranges
    5. 🚨 **Detects Risks** — Risk Detector MCP server flags conditions with confidence scores
    6. 📝 **Reports** — Report Generator MCP server synthesises a Markdown clinical summary
    """)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        <div class="metric-card">
            <h3 style="font-size: 3rem; margin-bottom: -10px;">🤖</h3>
            <h3 style="font-size: 1.4rem; color: #0f172a; margin-top: 10px;">5 Independent Servers</h3>
            <p>MCP agents running on parallel TCP ports</p>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown("""
        <div class="metric-card">
            <h3 style="font-size: 3rem; margin-bottom: -10px;">🔄</h3>
            <h3 style="font-size: 1.4rem; color: #0f172a; margin-top: 10px;">Capability Routing</h3>
            <p>Decoupled DAG planning via Agent Registry</p>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown("""
        <div class="metric-card">
            <h3 style="font-size: 3rem; margin-bottom: -10px;">💡</h3>
            <h3 style="font-size: 1.4rem; color: #0f172a; margin-top: 10px;">Explainable AI</h3>
            <p>Actionable insights with confidence scores</p>
        </div>
        """, unsafe_allow_html=True)




# ── Risk display ──────────────────────────────────────────────────────────────

def _display_risks(risks: list):
    if not risks:
        st.success("✅ No significant clinical risks detected.")
        return

    for risk in risks:
        conf = risk.get("confidence", 0)
        css  = "risk-high" if conf >= 0.7 else "risk-mod" if conf >= 0.4 else "risk-low"
        emoji = "🔴" if conf >= 0.7 else "🟡" if conf >= 0.4 else "🟢"
        severity = risk.get("severity", "unknown").upper()

        safe_risk        = html.escape(str(risk.get("risk", "Unknown Risk")))
        safe_exp         = html.escape(str(risk.get("explanation", "N/A")))
        safe_conf_reason = html.escape(str(risk.get("confidence_reason", "N/A")))
        safe_rec         = html.escape(str(risk.get("recommendation", "N/A")))

        st.markdown(f"""
        <div class="risk-card {css}">
            <h4>{emoji} {safe_risk} — {conf:.0%} Confidence</h4>
            <p><strong>Severity:</strong> {severity}</p>
            <p><strong>Explanation:</strong> {safe_exp}</p>
            <p><strong>Why this confidence?</strong> {safe_conf_reason}</p>
            <p><strong>Recommendation:</strong> {safe_rec}</p>
        </div>
        """, unsafe_allow_html=True)

        indicators = risk.get("indicators", [])
        if indicators:
            with st.expander(f"📋 Evidence for {risk.get('risk', '')}"):
                for ind in indicators:
                    strength_emoji = {"strong": "💪", "moderate": "👍", "weak": "🤏"}.get(
                        ind.get("strength", ""), "❓"
                    )
                    st.markdown(
                        f"- {strength_emoji} **{ind.get('type', '')}**: {ind.get('detail', '')}"
                    )


# ── Lab results display ───────────────────────────────────────────────────────

def _display_labs(lab_results: dict):
    if not lab_results or lab_results.get("status") != "success":
        st.info("No lab data available for display.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("🔴 Critical", len(lab_results.get("critical", [])))
    with col2:
        st.metric("🟡 Abnormal", len(lab_results.get("abnormal", [])))
    with col3:
        st.metric("🟢 Normal", len(lab_results.get("normal", [])))

    if lab_results.get("critical"):
        st.markdown("#### 🔴 Critical Values")
        for item in lab_results["critical"]:
            st.error(
                f"**{item['test']}**: {item['value']} {item.get('unit', '')} "
                f"(Normal: {item.get('normal_range', '?')}) — {item['status']}"
            )

    if lab_results.get("abnormal"):
        st.markdown("#### 🟡 Abnormal Values")
        for item in lab_results["abnormal"]:
            st.warning(
                f"**{item['test']}**: {item['value']} {item.get('unit', '')} "
                f"(Normal: {item.get('normal_range', '?')}) — {item['status']}"
            )

    if lab_results.get("normal"):
        with st.expander("🟢 Normal Values"):
            for item in lab_results["normal"]:
                st.markdown(f"- {item.get('test', '?')}: {item.get('value', '?')} {item.get('unit', '')}")


# ── Patient data display ──────────────────────────────────────────────────────

def _display_patient(patient_data: dict):
    if not patient_data or patient_data.get("status") != "success":
        st.info("No patient data available. Upload a PDF report.")
        return

    col1, col2, col3, col4 = st.columns(4)
    with col1:
        st.metric("Patient Name", patient_data.get("patient_name", "N/A"))
    with col2:
        st.metric("Patient ID", patient_data.get("patient_id", "N/A"))
    with col3:
        st.metric("Age", patient_data.get("age", "N/A"))
    with col4:
        st.metric("Sex", str(patient_data.get("sex", "N/A")).capitalize())

    if patient_data.get("chief_complaint"):
        st.markdown(f"**Chief Complaint:** {patient_data['chief_complaint']}")

    if patient_data.get("symptoms"):
        st.markdown("#### Symptoms")
        for s in patient_data["symptoms"]:
            sev = s.get("severity", "unknown")
            emoji = {"severe": "🔴", "moderate": "🟡", "mild": "🟢"}.get(sev, "⚪")
            st.markdown(f"- {emoji} {s.get('symptom', '?')} ({sev})")

    if patient_data.get("vital_signs"):
        st.markdown("#### Vital Signs")
        for key, val in patient_data["vital_signs"].items():
            if val:
                st.markdown(f"- **{key.replace('_', ' ').title()}**: {val}")

    if patient_data.get("current_medications"):
        st.markdown("#### Current Medications")
        for med in patient_data["current_medications"]:
            st.markdown(
                f"- {med.get('drug', '?')} — {med.get('dosage', '')} {med.get('frequency', '')}"
            )


# ── Planner DAG display ───────────────────────────────────────────────────────

def _display_planner(tasks: list):
    if not tasks:
        st.info("No tasks were generated by the Planner.")
        return

    st.markdown("#### 🗺️ Capability-Based Task DAG")
    st.markdown(
        "The Planner resolved **capability requirements** — no agent names are hardcoded:"
    )

    for i, task in enumerate(tasks):
        agent_label = task.get("agent", "unknown").replace("_", " ").title()
        st.markdown(f"""
        <div class="metric-card" style="text-align: left; margin-bottom: 0.5rem;">
            <strong>Task {task.get('priority', i+1)}:</strong>
            <span class="agent-pill">⚙️ {agent_label}</span><br>
            <span style="color: #64748b; font-size: 0.88rem;">
                💬 {task.get('reason', 'No reason provided')}
            </span>
        </div>
        """, unsafe_allow_html=True)


# ── Interactive Q&A chat ──────────────────────────────────────────────────────

def _display_interactive_chat():
    st.markdown("#### 💬 Ask MedFlow AI")
    st.markdown("Have a specific question about the patient? Ask below.")

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_query := st.chat_input("Ask a question about the findings..."):
        with st.chat_message("user"):
            st.markdown(user_query)
        st.session_state.chat_history.append({"role": "user", "content": user_query})

        with st.chat_message("assistant"):
            with st.spinner("Analyzing patient data..."):
                from agents.chat_node import chat_with_data_node

                history_str = "\n".join([
                    f"{m['role'].upper()}: {m['content']}"
                    for m in st.session_state.chat_history[:-1]
                ])
                state    = st.session_state.get("final_result", {})
                response = chat_with_data_node(state, user_query, history_str)
                st.markdown(response)

        st.session_state.chat_history.append({"role": "assistant", "content": response})


if __name__ == "__main__":
    main()
