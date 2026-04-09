"""
MedFlow AI - Streamlit Demo UI
================================
Beautiful, real-time clinical workflow visualization.
Shows: file uploads → planner reasoning → agent execution → final report.
"""

import streamlit as st
import tempfile
import os
import time
import html

# Must be first Streamlit call
st.set_page_config(
    page_title="MedFlow AI",
    page_icon="🏥",
    layout="wide",
    initial_sidebar_state="expanded",
)


def main():
    # ── Custom CSS ──
    st.markdown("""
    <style>
        @import url('https://fonts.googleapis.com/css2?family=Inter:wght@300;400;500;600;700&display=swap');

        .stApp {
            font-family: 'Inter', sans-serif;
        }
        .main-header {
            background: linear-gradient(135deg, #0f172a 0%, #1e3a5f 50%, #0d9488 100%);
            padding: 2rem 2.5rem;
            border-radius: 16px;
            margin-bottom: 2rem;
            color: white;
        }
        .main-header h1 {
            margin: 0;
            font-size: 2.2rem;
            font-weight: 700;
        }
        .main-header p {
            margin: 0.5rem 0 0 0;
            opacity: 0.85;
            font-size: 1.05rem;
        }
        .log-entry {
            padding: 0.5rem 1rem;
            margin: 0.3rem 0;
            border-radius: 8px;
            font-size: 0.92rem;
            border-left: 4px solid;
        }
        .log-planner { background: #eef2ff; border-color: #6366f1; color: #312e81; }
        .log-reader  { background: #ecfdf5; border-color: #10b981; color: #064e3b; }
        .log-lab     { background: #fff7ed; border-color: #f59e0b; color: #78350f; }
        .log-risk    { background: #fef2f2; border-color: #ef4444; color: #7f1d1d; }
        .log-report  { background: #f0f9ff; border-color: #0ea5e9; color: #0c4a6e; }
        .log-warning { background: #fefce8; border-color: #eab308; color: #713f12; }
        .log-success { background: #f0fdf4; border-color: #22c55e; color: #14532d; }

        .metric-card {
            background: white;
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 1.2rem;
            text-align: center;
            box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        }
        .metric-card h3 { margin: 0; font-size: 1.8rem; font-weight: 700; }
        .metric-card p  { margin: 0.3rem 0 0 0; font-size: 0.85rem; color: #64748b; }

        .risk-card {
            border: 1px solid #e2e8f0;
            border-radius: 12px;
            padding: 1.2rem;
            margin: 0.6rem 0;
            background: white;
            box-shadow: 0 1px 3px rgba(0,0,0,0.06);
        }
        .risk-high   { border-left: 5px solid #ef4444; }
        .risk-mod    { border-left: 5px solid #f59e0b; }
        .risk-low    { border-left: 5px solid #22c55e; }
    </style>
    """, unsafe_allow_html=True)

    # ── Header ──
    st.markdown("""
    <div class="main-header">
        <h1>🏥 MedFlow AI</h1>
        <p>Autonomous Clinical Workflow Intelligence System — Multi-Agent Analysis with Explainable AI</p>
    </div>
    """, unsafe_allow_html=True)

    # ── Sidebar: File Uploads ──
    with st.sidebar:
        st.markdown("## 📁 Upload Patient Data")
        st.markdown("Upload one or more files to begin analysis.")

        pdf_file = st.file_uploader("📄 Medical Report (PDF)", type=["pdf"], key="pdf")
        excel_file = st.file_uploader("📊 Lab Results (Excel)", type=["xlsx", "xls"], key="excel")
        notes_text = st.text_area("📝 Doctor's Notes (optional)", height=120, key="notes",
                                   placeholder="Enter clinical observations...")

        st.markdown("---")
        run_button = st.button("🚀 Run MedFlow AI Analysis", use_container_width=True, type="primary")

        st.markdown("---")
        st.markdown("### 🧪 Demo Scenarios")
        st.markdown("""
        **Scenario 1**: Normal patient → no risks  
        **Scenario 2**: Abnormal glucose → diabetes risk  
        **Scenario 3**: PDF only → adaptive behavior  
        """)

    # ── Main Area ──
    if not run_button:
        _show_landing()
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

    # Show what was uploaded
    cols = st.columns(3)
    with cols[0]:
        st.markdown(f"{'✅' if 'pdf' in input_files else '➖'} **PDF Report**")
    with cols[1]:
        st.markdown(f"{'✅' if 'excel' in input_files else '➖'} **Lab Results**")
    with cols[2]:
        st.markdown(f"{'✅' if 'notes' in input_files else '➖'} **Doctor Notes**")

    st.markdown("---")

    # ── Run the graph ──
    _run_analysis(input_files)


def _show_landing():
    """Display landing page when no analysis has been run."""
    st.markdown("### 👋 Welcome to MedFlow AI")
    st.markdown("""
    Upload patient files using the **sidebar** and click **Run Analysis** to begin.

    **What this system does:**
    1. 🧠 **Plans** — An AI Planner dynamically decides which agents to activate
    2. 📄 **Reads** — Extracts medical data from PDF reports
    3. 📊 **Analyzes** — Checks lab values against clinical reference ranges
    4. 🚨 **Detects Risks** — Identifies conditions like diabetes, hypertension with confidence scores
    5. 📝 **Reports** — Generates a comprehensive clinical summary with recommendations
    """)

    col1, col2, col3 = st.columns(3)
    with col1:
        st.markdown("""
        <div class="metric-card">
            <h3>🤖</h3>
            <p>5 AI Agents</p>
        </div>
        """, unsafe_allow_html=True)
    with col2:
        st.markdown("""
        <div class="metric-card">
            <h3>🔄</h3>
            <p>Dynamic Routing</p>
        </div>
        """, unsafe_allow_html=True)
    with col3:
        st.markdown("""
        <div class="metric-card">
            <h3>💡</h3>
            <p>Explainable AI</p>
        </div>
        """, unsafe_allow_html=True)


def _run_analysis(input_files: dict):
    """Execute the LangGraph workflow and display results in real-time."""
    from core.graph import medflow_graph

    initial_state = {
        "input_files": input_files,
        "tasks": [],
        "patient_data": {},
        "lab_results": {},
        "findings": [],
        "risks": [],
        "execution_log": [],
        "warnings": [],
        "final_report": "",
    }

    # Live execution log
    log_container = st.container()
    log_container.markdown("### 🔄 Execution Timeline")
    log_placeholder = log_container.empty()

    progress_bar = st.progress(0, text="Starting MedFlow AI...")

    # Run the graph — collect cumulative state from stream (avoids double-invocation)
    displayed_logs = []
    step_count = 0
    total_steps = 5  # approximate

    # Accumulated final state — merge each node's partial output as we stream
    final_result = {**initial_state}

    def _merge(base: dict, update: dict):
        """Merge a node's partial output into the running state."""
        for k, v in update.items():
            if isinstance(v, list) and isinstance(base.get(k), list):
                base[k] = base[k] + v
            elif isinstance(v, dict) and isinstance(base.get(k), dict):
                base[k] = {**base[k], **v}
            else:
                base[k] = v

    config = {"configurable": {"thread_id": "hackathon_session_1"}}

    try:
        for step_output in medflow_graph.stream(initial_state, config=config, stream_mode="updates"):
            step_count += 1
            progress = min(step_count / total_steps, 0.95)
            progress_bar.progress(progress, text=f"Processing step {step_count}...")

            for node_name, node_output in step_output.items():
                if isinstance(node_output, dict):
                    # Merge into running final state (no second invoke needed)
                    _merge(final_result, node_output)

                    # Collect new logs & warnings for live display (deduplicated)
                    new_logs = node_output.get("execution_log", [])
                    new_warnings = node_output.get("warnings", [])

                    for log_entry in new_logs:
                        if log_entry not in displayed_logs:
                            displayed_logs.append(log_entry)
                    for warn in new_warnings:
                        warn_entry = f"⚠️ {warn}"
                        if warn_entry not in displayed_logs:
                            displayed_logs.append(warn_entry)

                    # Update live log display
                    log_html = ""
                    for entry in displayed_logs:
                        css_class = _get_log_class(entry)
                        log_html += f'<div class="log-entry {css_class}">{entry}</div>'
                    log_placeholder.markdown(log_html, unsafe_allow_html=True)

                    time.sleep(0.3)  # Brief pause for visual effect

        progress_bar.progress(1.0, text="✅ Analysis complete!")

    except Exception as e:
        st.error(f"❌ Pipeline error: {str(e)}")
        st.exception(e)
        return

    # Save the final result to session state so we can use it in the interactive chat
    st.session_state['final_result'] = final_result

    st.markdown("---")

    # ── Results Tabs ──
    tab_report, tab_risks, tab_labs, tab_patient, tab_planner, tab_chat = st.tabs([
        "📝 Clinical Report", "🚨 Risk Assessment", "📊 Lab Results", "👤 Patient Data", "🧠 Planner", "💬 Q&A Chat"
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

    # ── Warnings ──
    all_warnings = final_result.get("warnings", [])
    if all_warnings:
        st.markdown("### ⚠️ Data Limitations & Warnings")
        for w in all_warnings:
            st.warning(w)


def _get_log_class(entry: str) -> str:
    """Map log entries to CSS classes for styling."""
    if "Planner" in entry:
        return "log-planner"
    if "Reader" in entry:
        return "log-reader"
    if "Lab" in entry:
        return "log-lab"
    if "Risk" in entry:
        return "log-risk"
    if "Report" in entry:
        return "log-report"
    if "⚠️" in entry:
        return "log-warning"
    if "✅" in entry:
        return "log-success"
    return ""


def _display_risks(risks: list):
    """Display risk cards with confidence and explanations."""
    if not risks:
        st.success("✅ No significant clinical risks detected.")
        return

    for risk in risks:
        conf = risk.get("confidence", 0)
        if conf >= 0.7:
            css = "risk-high"
            emoji = "🔴"
        elif conf >= 0.4:
            css = "risk-mod"
            emoji = "🟡"
        else:
            css = "risk-low"
            emoji = "🟢"

        severity = risk.get("severity", "unknown").upper()
        
        # Escape LLM output to prevent XSS
        safe_risk = html.escape(str(risk.get('risk', 'Unknown Risk')))
        safe_explanation = html.escape(str(risk.get('explanation', 'N/A')))
        safe_confidence_reason = html.escape(str(risk.get('confidence_reason', 'N/A')))
        safe_recommendation = html.escape(str(risk.get('recommendation', 'N/A')))

        st.markdown(f"""
        <div class="risk-card {css}">
            <h4>{emoji} {safe_risk} — {conf:.0%} Confidence</h4>
            <p><strong>Severity:</strong> {severity}</p>
            <p><strong>Explanation:</strong> {safe_explanation}</p>
            <p><strong>Why this confidence?</strong> {safe_confidence_reason}</p>
            <p><strong>Recommendation:</strong> {safe_recommendation}</p>
        </div>
        """, unsafe_allow_html=True)

        # Show indicators if present
        indicators = risk.get("indicators", [])
        if indicators:
            with st.expander(f"📋 Evidence for {risk.get('risk', '')}"):
                for ind in indicators:
                    strength_emoji = {"strong": "💪", "moderate": "👍", "weak": "🤏"}.get(
                        ind.get("strength", ""), "❓")
                    st.markdown(f"- {strength_emoji} **{ind.get('type', '')}**: {ind.get('detail', '')}")


def _display_labs(lab_results: dict):
    """Display lab results in a structured format."""
    if not lab_results or lab_results.get("status") != "success":
        st.info("No lab data available for display.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        n_crit = len(lab_results.get("critical", []))
        st.metric("🔴 Critical", n_crit)
    with col2:
        n_abn = len(lab_results.get("abnormal", []))
        st.metric("🟡 Abnormal", n_abn)
    with col3:
        n_norm = len(lab_results.get("normal", []))
        st.metric("🟢 Normal", n_norm)

    if lab_results.get("critical"):
        st.markdown("#### 🔴 Critical Values")
        for item in lab_results["critical"]:
            st.error(f"**{item['test']}**: {item['value']} {item.get('unit', '')} "
                     f"(Normal: {item.get('normal_range', '?')}) — {item['status']}")

    if lab_results.get("abnormal"):
        st.markdown("#### 🟡 Abnormal Values")
        for item in lab_results["abnormal"]:
            st.warning(f"**{item['test']}**: {item['value']} {item.get('unit', '')} "
                       f"(Normal: {item.get('normal_range', '?')}) — {item['status']}")

    if lab_results.get("normal"):
        with st.expander("🟢 Normal Values"):
            for item in lab_results["normal"]:
                st.markdown(f"- {item.get('test', '?')}: {item.get('value', '?')} {item.get('unit', '')}")


def _display_patient(patient_data: dict):
    """Display patient data extracted from PDF."""
    if not patient_data or patient_data.get("status") != "success":
        st.info("No patient data available. Upload a PDF report.")
        return

    col1, col2, col3 = st.columns(3)
    with col1:
        st.metric("Patient ID", patient_data.get("patient_id", "N/A"))
    with col2:
        st.metric("Age", patient_data.get("age", "N/A"))
    with col3:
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
        vitals = patient_data["vital_signs"]
        for key, val in vitals.items():
            if val:
                st.markdown(f"- **{key.replace('_', ' ').title()}**: {val}")

    if patient_data.get("current_medications"):
        st.markdown("#### Current Medications")
        for med in patient_data["current_medications"]:
            st.markdown(f"- {med.get('drug', '?')} — {med.get('dosage', '')} {med.get('frequency', '')}")


def _display_planner(tasks: list):
    """Display the Planner's reasoning and task scheduling."""
    if not tasks:
        st.info("No tasks were scheduled by the Planner.")
        return

    st.markdown("#### 🧠 Dynamic Workflow Plan")
    st.markdown("The Planner AI analyzed available inputs and created this execution plan:")

    for i, task in enumerate(tasks):
        st.markdown(f"""
        <div class="metric-card" style="text-align: left; margin-bottom: 0.5rem;">
            <strong>Step {task.get('priority', i+1)}:</strong> {task.get('agent', 'unknown').replace('_', ' ').title()}<br>
            <span style="color: #64748b; font-size: 0.88rem;">💬 {task.get('reason', 'No reason provided')}</span>
        </div>
        """, unsafe_allow_html=True)


def _display_interactive_chat():
    """Display an interactive Q&A chat for the doctor to query the AI."""
    st.markdown("#### 💬 Ask MedFlow AI")
    st.markdown("Have a specific question about the patient? Ask below.")

    # Initialize chat history in session state if not present
    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    # Display previous messages
    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    # Chat input
    if user_query := st.chat_input("Ask a question about the findings..."):
        # Display user question
        with st.chat_message("user"):
            st.markdown(user_query)
        st.session_state.chat_history.append({"role": "user", "content": user_query})

        # Display AI response
        with st.chat_message("assistant"):
            with st.spinner("Analyzing patient data..."):
                from agents.chat_node import chat_with_data_node
                
                # Format history for prompt
                history_str = "\\n".join([f"{m['role'].upper()}: {m['content']}" for m in st.session_state.chat_history[:-1]])
                
                # We pull the loaded state from session_state
                state = st.session_state.get('final_result', {})
                response = chat_with_data_node(state, user_query, history_str)
                st.markdown(response)
        
        st.session_state.chat_history.append({"role": "assistant", "content": response})


if __name__ == "__main__":
    main()
