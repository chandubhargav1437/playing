"""
MedFlow AI - Streamlit UI (A2A + MCP Edition)
===============================================
Premium HCI-compliant clinical intelligence interface.
- Fitts's Law: Large, well-spaced interactive targets
- Hick's Law: Minimal choices per screen, progressive disclosure
- Miller's Law: Information chunked into digestible cards
- Gestalt Principles: Proximity, similarity, visual hierarchy
- Aesthetic-Usability Effect: Premium dark clinical design

Prerequisite: Run `python main.py` in a separate terminal first to start
all 5 MCP agent servers, then launch this with `streamlit run app.py`.
"""

import html
import os
import tempfile
import time

import streamlit as st

st.set_page_config(
    page_title="MedFlow AI — Clinical Intelligence",
    page_icon="assets/favicon.ico" if os.path.exists("assets/favicon.ico") else "M",
    layout="wide",
    initial_sidebar_state="expanded",
)

PROJECT_ROOT = os.path.dirname(os.path.abspath(__file__))
LOGS_DIR = os.path.join(PROJECT_ROOT, "logs")

AGENT_LOG_FILES = [
    ("Planner",          "planner"),
    ("Medical Reader",   "medical_reader"),
    ("Lab Analyzer",     "lab_analyzer"),
    ("Risk Detector",    "risk_detector"),
    ("Report Generator", "report_generator"),
]

AGENTS = [
    ("Planner",          8001, "DAG Planning"),
    ("Medical Reader",   8002, "PDF Extraction"),
    ("Lab Analyzer",     8003, "Lab Analysis"),
    ("Risk Detector",    8004, "Risk Detection"),
    ("Report Generator", 8005, "Clinical Reports"),
]


# ─────────────────────────────────────────────────────────────────────────────
# CSS
# ─────────────────────────────────────────────────────────────────────────────

def _inject_css():
    st.markdown("""
<style>
@import url('https://fonts.googleapis.com/css2?family=Inter:ital,opsz,wght@0,14..32,300;0,14..32,400;0,14..32,500;0,14..32,600;0,14..32,700;0,14..32,800&display=swap');

/* Design Tokens */
:root {
    --bg:        #f0f4f8;
    --surface:   #ffffff;
    --surface-2: #f8fafc;
    --border:    rgba(15,23,42,0.08);
    --border-md: rgba(15,23,42,0.12);
    --txt-1:     #0f172a;
    --txt-2:     #334155;
    --txt-3:     #64748b;
    --txt-4:     #94a3b8;
    --accent-lt: #e0f2fe;
    --shadow-sm: 0 1px 3px rgba(0,0,0,0.06), 0 1px 2px rgba(0,0,0,0.04);
    --shadow-md: 0 4px 12px rgba(0,0,0,0.08), 0 2px 4px rgba(0,0,0,0.04);
}

*, *::before, *::after { box-sizing: border-box; }

.stApp {
    font-family: 'Inter', -apple-system, BlinkMacSystemFont, sans-serif;
    background: var(--bg);
    color: var(--txt-1);
}

header[data-testid="stHeader"] { display: none !important; }

section[data-testid="stSidebar"] {
    background: var(--surface) !important;
    border-right: 1px solid var(--border-md) !important;
    box-shadow: var(--shadow-sm) !important;
}
section[data-testid="stSidebar"] > div { background: transparent !important; }

.main .block-container { padding: 0 2rem 3rem 2rem !important; max-width: 1400px; }

h1,h2,h3,h4,h5,h6 {
    font-family: 'Inter', sans-serif !important;
    color: var(--txt-1) !important;
    letter-spacing: -0.02em;
}

/* Hero - keeps deep blue so it pops on light bg */
.hero-wrap {
    position: relative; padding: 2.8rem 3rem; border-radius: 16px;
    margin: 1.5rem 0 2rem 0; overflow: hidden;
    background: linear-gradient(135deg, #0c4a6e 0%, #075985 35%, #0369a1 65%, #0284c7 100%);
    box-shadow: 0 8px 32px rgba(8,145,178,0.25), 0 2px 8px rgba(0,0,0,0.08);
}
.hero-wrap::before {
    content: ''; position: absolute; top: -40%; right: -10%;
    width: 500px; height: 500px;
    background: radial-gradient(circle, rgba(255,255,255,0.07) 0%, transparent 70%);
    pointer-events: none;
}
.hero-wrap::after {
    content: ''; position: absolute; bottom: -40%; left: 5%;
    width: 350px; height: 350px;
    background: radial-gradient(circle, rgba(165,180,252,0.1) 0%, transparent 70%);
    pointer-events: none;
}
.hero-brand { font-size: 0.68rem; font-weight: 700; letter-spacing: 0.2em; text-transform: uppercase; color: rgba(255,255,255,0.7); margin-bottom: 0.6rem; }
.hero-title { font-size: 2.8rem !important; font-weight: 800 !important; color: #ffffff !important; line-height: 1.1; margin: 0 0 0.7rem 0; text-shadow: 0 2px 12px rgba(0,0,0,0.15); }
.hero-sub   { font-size: 1.05rem; color: rgba(255,255,255,0.82); font-weight: 400; margin: 0 0 1.5rem 0; line-height: 1.65; }
.hero-badges { display: flex; gap: 0.6rem; flex-wrap: wrap; }
.hero-badge { display: inline-flex; align-items: center; padding: 0.28rem 0.8rem; border-radius: 100px; font-size: 0.71rem; font-weight: 600; letter-spacing: 0.05em; text-transform: uppercase; border: 1px solid; }
.badge-cyan   { background: rgba(255,255,255,0.15); border-color: rgba(255,255,255,0.35); color: #ffffff; }
.badge-indigo { background: rgba(165,180,252,0.2);  border-color: rgba(165,180,252,0.4);  color: #e0e7ff; }
.badge-green  { background: rgba(110,231,183,0.15); border-color: rgba(110,231,183,0.35); color: #d1fae5; }

/* Sidebar */
.sidebar-logo { padding: 1.5rem 0 0.8rem 0; text-align: center; border-bottom: 1px solid var(--border); margin-bottom: 1.5rem; }
.sidebar-logo .logo-text { font-size: 1.25rem; font-weight: 800; letter-spacing: -0.02em; background: linear-gradient(135deg, #0891b2, #4f46e5); -webkit-background-clip: text; -webkit-text-fill-color: transparent; background-clip: text; }
.sidebar-logo .logo-sub  { font-size: 0.63rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--txt-3); margin-top: 0.25rem; }
.sidebar-section-label { font-size: 0.63rem; font-weight: 700; letter-spacing: 0.14em; text-transform: uppercase; color: var(--txt-4); margin: 1.5rem 0 0.7rem 0; padding-left: 0.25rem; }

.agent-row { display: flex; align-items: center; justify-content: space-between; padding: 0.6rem 0.8rem; border-radius: 8px; margin-bottom: 0.35rem; background: var(--surface-2); border: 1px solid var(--border); transition: all 0.18s; }
.agent-row:hover { background: var(--accent-lt); border-color: rgba(8,145,178,0.2); }
.agent-info { display: flex; flex-direction: column; gap: 0.1rem; }
.agent-name { font-size: 0.82rem; font-weight: 600; color: var(--txt-1); }
.agent-cap  { font-size: 0.67rem; color: var(--txt-3); letter-spacing: 0.02em; }
.agent-dot  { width: 8px; height: 8px; border-radius: 50%; flex-shrink: 0; }
.dot-online  { background: #10b981; box-shadow: 0 0 0 3px rgba(16,185,129,0.2); }
.dot-offline { background: #cbd5e1; }

/* KPI Cards */
.kpi-card { background: var(--surface); border: 1px solid var(--border); border-radius: 12px; padding: 1.4rem 1.6rem; position: relative; overflow: hidden; box-shadow: var(--shadow-sm); transition: all 0.22s cubic-bezier(0.4,0,0.2,1); }
.kpi-card:hover { border-color: rgba(8,145,178,0.3); box-shadow: 0 6px 20px rgba(8,145,178,0.12); transform: translateY(-2px); }
.kpi-card::before { content: ''; position: absolute; top: 0; left: 0; right: 0; height: 3px; background: linear-gradient(90deg, #0891b2, #4f46e5); opacity: 0; transition: opacity 0.22s; }
.kpi-card:hover::before { opacity: 1; }
.kpi-icon { width: 40px; height: 40px; border-radius: 10px; display: flex; align-items: center; justify-content: center; font-size: 1.1rem; margin-bottom: 0.9rem; }
.kpi-icon-cyan   { background: #e0f2fe; }
.kpi-icon-indigo { background: #eef2ff; }
.kpi-icon-green  { background: #ecfdf5; }
.kpi-value { font-size: 2rem; font-weight: 800; color: var(--txt-1); line-height: 1; margin-bottom: 0.25rem; }
.kpi-label { font-size: 0.82rem; color: var(--txt-3); font-weight: 500; }

/* Timeline */
.timeline-wrap { background: #f8fafc; border: 1px solid var(--border-md); border-radius: 12px; padding: 1.2rem; max-height: 340px; overflow-y: auto; scrollbar-width: thin; scrollbar-color: #cbd5e1 transparent; }
.timeline-wrap::-webkit-scrollbar { width: 4px; }
.timeline-wrap::-webkit-scrollbar-track { background: transparent; }
.timeline-wrap::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 4px; }
.tl-entry { display: flex; align-items: flex-start; gap: 0.75rem; padding: 0.45rem 0.6rem; border-radius: 6px; margin-bottom: 0.25rem; font-family: 'SF Mono', 'Fira Code', 'Monaco', monospace; font-size: 0.77rem; line-height: 1.55; border-left: 3px solid transparent; transition: background 0.12s; }
.tl-entry:hover { background: rgba(0,0,0,0.025); }
.tl-dot { width: 6px; height: 6px; border-radius: 50%; margin-top: 6px; flex-shrink: 0; }
.tl-orch    { border-left-color: #6366f1; color: #4338ca; }
.tl-planner { border-left-color: #7c3aed; color: #5b21b6; }
.tl-reader  { border-left-color: #0891b2; color: #0e7490; }
.tl-lab     { border-left-color: #d97706; color: #b45309; }
.tl-risk    { border-left-color: #e11d48; color: #be123c; }
.tl-report  { border-left-color: #059669; color: #047857; }
.tl-warn    { border-left-color: #d97706; color: #b45309; background: rgba(217,119,6,0.05); }
.tl-ok      { border-left-color: #059669; color: #047857; }
.tl-err     { border-left-color: #dc2626; color: #991b1b; background: rgba(220,38,38,0.05); }
.dot-orch    { background: #6366f1; }
.dot-planner { background: #7c3aed; }
.dot-reader  { background: #0891b2; }
.dot-lab     { background: #d97706; }
.dot-risk    { background: #e11d48; }
.dot-report  { background: #059669; }
.dot-warn    { background: #d97706; }
.dot-ok      { background: #059669; }
.dot-err     { background: #dc2626; }

/* Risk Cards */
.risk-card  { border-radius: 12px; padding: 1.4rem 1.6rem; margin-bottom: 1rem; border: 1px solid; box-shadow: var(--shadow-sm); }
.risk-critical { background: linear-gradient(135deg, #fef2f2, #fff8f8); border-color: rgba(220,38,38,0.2); }
.risk-high     { background: linear-gradient(135deg, #fff7ed, #fffcf8); border-color: rgba(234,88,12,0.2); }
.risk-moderate { background: linear-gradient(135deg, #fffbeb, #fffef8); border-color: rgba(217,119,6,0.18); }
.risk-low      { background: linear-gradient(135deg, #f0fdf4, #f8fef9); border-color: rgba(5,150,105,0.18); }
.risk-title  { font-size: 1.05rem; font-weight: 700; color: var(--txt-1); margin: 0 0 0.5rem 0; display: flex; align-items: center; gap: 0.6rem; }
.risk-badge  { font-size: 0.63rem; font-weight: 800; letter-spacing: 0.09em; text-transform: uppercase; padding: 0.2rem 0.55rem; border-radius: 4px; }
.badge-critical { background: #fecdd3; color: #9f1239; border: 1px solid #fda4af; }
.badge-high     { background: #fed7aa; color: #9a3412; border: 1px solid #fdba74; }
.badge-moderate { background: #fde68a; color: #78350f; border: 1px solid #fcd34d; }
.badge-low      { background: #bbf7d0; color: #14532d; border: 1px solid #86efac; }
.risk-conf-bar-wrap { display: flex; align-items: center; gap: 0.75rem; margin: 0.8rem 0; }
.risk-conf-bar  { flex: 1; height: 5px; background: rgba(0,0,0,0.07); border-radius: 4px; overflow: hidden; }
.risk-conf-fill { height: 100%; border-radius: 4px; transition: width 0.8s cubic-bezier(0.4,0,0.2,1); }
.fill-critical  { background: linear-gradient(90deg, #dc2626, #ef4444); }
.fill-high      { background: linear-gradient(90deg, #ea580c, #f97316); }
.fill-moderate  { background: linear-gradient(90deg, #d97706, #f59e0b); }
.fill-low       { background: linear-gradient(90deg, #059669, #10b981); }
.risk-conf-pct { font-size: 0.8rem; font-weight: 700; color: var(--txt-3); min-width: 36px; text-align: right; }
.risk-field        { font-size: 0.85rem; color: var(--txt-2); margin: 0.35rem 0; line-height: 1.6; }
.risk-field strong { color: var(--txt-1); font-weight: 600; }

/* Lab Results */
.lab-counter-row { display: flex; gap: 1rem; margin-bottom: 1.5rem; }
.lab-counter     { flex: 1; padding: 1rem 1.2rem; border-radius: 10px; text-align: center; border: 1px solid; box-shadow: var(--shadow-sm); }
.lab-critical-c  { background: #fef2f2; border-color: rgba(220,38,38,0.2); }
.lab-abnormal-c  { background: #fffbeb; border-color: rgba(217,119,6,0.2); }
.lab-normal-c    { background: #f0fdf4; border-color: rgba(5,150,105,0.2); }
.lab-counter-num { font-size: 2rem; font-weight: 800; line-height: 1; }
.lab-counter-lbl { font-size: 0.7rem; text-transform: uppercase; letter-spacing: 0.09em; margin-top: 0.2rem; font-weight: 600; }
.lc-critical { color: #dc2626; }
.lc-abnormal { color: #d97706; }
.lc-normal   { color: #059669; }
.lab-item { display: flex; align-items: center; justify-content: space-between; padding: 0.7rem 1rem; border-radius: 8px; margin-bottom: 0.35rem; border: 1px solid var(--border); background: var(--surface); font-size: 0.85rem; box-shadow: var(--shadow-sm); }
.lab-item-name { font-weight: 600; color: var(--txt-1); }
.lab-item-val  { color: var(--txt-3); font-family: monospace; font-size: 0.82rem; }
.lab-item-status { font-size: 0.67rem; font-weight: 700; letter-spacing: 0.07em; text-transform: uppercase; padding: 0.18rem 0.55rem; border-radius: 4px; }
.status-critical { background: #fecdd3; color: #9f1239; border: 1px solid #fda4af; }
.status-abnormal { background: #fde68a; color: #78350f; border: 1px solid #fcd34d; }
.status-normal   { background: #bbf7d0; color: #14532d; border: 1px solid #86efac; }

/* Patient Grid */
.patient-grid { display: grid; grid-template-columns: repeat(4, 1fr); gap: 0.75rem; margin: 1rem 0; }
.patient-field { background: var(--surface-2); border: 1px solid var(--border); border-radius: 8px; padding: 0.8rem 1rem; }
.patient-field-label { font-size: 0.67rem; text-transform: uppercase; letter-spacing: 0.1em; color: var(--txt-3); margin-bottom: 0.3rem; font-weight: 600; }
.patient-field-value { font-size: 1rem; font-weight: 700; color: var(--txt-1); }

/* Tabs */
button[data-baseweb="tab"]                         { font-size: 0.82rem !important; font-weight: 500 !important; color: var(--txt-3) !important; background: transparent !important; border: none !important; padding: 0.6rem 1.1rem !important; border-radius: 6px !important; transition: all 0.15s; }
button[data-baseweb="tab"]:hover                   { color: var(--txt-1) !important; background: rgba(0,0,0,0.04) !important; }
button[aria-selected="true"][data-baseweb="tab"]   { color: #0891b2 !important; background: #e0f2fe !important; font-weight: 600 !important; }
div[data-baseweb="tab-list"]                       { background: transparent !important; border-bottom: 1px solid var(--border-md) !important; gap: 0.2rem !important; margin-bottom: 1.5rem !important; }
div[data-baseweb="tab-highlight"]                  { background: #0891b2 !important; height: 2px !important; }
div[data-baseweb="tab-border"]                     { display: none !important; }

/* File Uploader */
[data-testid="stFileUploader"] > div       { background: #f0f9ff !important; border: 1.5px dashed rgba(8,145,178,0.35) !important; border-radius: 10px !important; transition: all 0.2s; }
[data-testid="stFileUploader"] > div:hover { border-color: #0891b2 !important; background: #e0f2fe !important; }

/* Textarea */
textarea       { background: #f8fafc !important; border: 1px solid var(--border-md) !important; border-radius: 8px !important; color: var(--txt-1) !important; font-size: 0.88rem !important; }
textarea:focus { border-color: #0891b2 !important; box-shadow: 0 0 0 3px rgba(8,145,178,0.1) !important; }

/* Buttons */
[data-testid="baseButton-primary"]        { background: linear-gradient(135deg, #0891b2, #0e7490) !important; color: white !important; border: none !important; border-radius: 8px !important; font-weight: 600 !important; font-size: 0.9rem !important; box-shadow: 0 4px 14px rgba(8,145,178,0.3) !important; transition: all 0.2s cubic-bezier(0.4,0,0.2,1) !important; }
[data-testid="baseButton-primary"]:hover  { background: linear-gradient(135deg, #0e7490, #155e75) !important; box-shadow: 0 6px 20px rgba(8,145,178,0.4) !important; transform: translateY(-1px) !important; }
[data-testid="baseButton-secondary"]      { background: white !important; border: 1px solid var(--border-md) !important; color: var(--txt-2) !important; border-radius: 8px !important; font-size: 0.83rem !important; box-shadow: var(--shadow-sm) !important; }
[data-testid="baseButton-secondary"]:hover { background: var(--surface-2) !important; color: var(--txt-1) !important; }
[data-testid="baseButton-secondary"] span,
[data-testid="baseButton-secondary"] p   { color: var(--txt-2) !important; }

hr { border-color: var(--border) !important; margin: 1.5rem 0 !important; }

/* Metrics */
[data-testid="stMetric"]       { background: var(--surface); border: 1px solid var(--border); border-radius: 10px; padding: 0.9rem 1rem; box-shadow: var(--shadow-sm); }
[data-testid="stMetricLabel"]  { color: var(--txt-3) !important; font-size: 0.78rem !important; text-transform: uppercase; letter-spacing: 0.08em; font-weight: 600 !important; }
[data-testid="stMetricValue"]  { color: var(--txt-1) !important; font-size: 1.5rem !important; font-weight: 700 !important; }
[data-testid="stMetricDelta"]  { color: var(--txt-3) !important; }

/* Expander */
[data-testid="stExpander"]             { border: 1px solid var(--border) !important; border-radius: 10px !important; background: var(--surface) !important; box-shadow: var(--shadow-sm) !important; }
[data-testid="stExpander"] summary p,
[data-testid="stExpander"] summary span { color: var(--txt-1) !important; font-weight: 600 !important; }

.stCodeBlock { background: #f1f5f9 !important; border: 1px solid var(--border-md) !important; border-radius: 8px !important; }

[data-testid="stSpinner"] p { color: #0891b2 !important; }
[data-testid="stAlert"]     { border-radius: 8px !important; border: 1px solid !important; }
[data-testid="stAlert"] p   { font-size: 0.88rem !important; }

[data-testid="stWidgetLabel"] p, label[data-testid="stWidgetLabel"] p,
.stFileUploader label p, label p { color: var(--txt-2) !important; font-size: 0.84rem !important; font-weight: 500 !important; }

::-webkit-scrollbar       { width: 5px; height: 5px; }
::-webkit-scrollbar-track { background: #f1f5f9; }
::-webkit-scrollbar-thumb { background: #cbd5e1; border-radius: 4px; }
::-webkit-scrollbar-thumb:hover { background: #94a3b8; }

/* Pipeline Cards */
.pipeline-step { display: flex; align-items: flex-start; gap: 1rem; padding: 0.9rem 1.1rem; background: var(--surface); border: 1px solid var(--border); border-radius: 10px; margin-bottom: 0.5rem; box-shadow: var(--shadow-sm); transition: all 0.18s; }
.pipeline-step:hover { border-color: rgba(8,145,178,0.25); box-shadow: 0 3px 10px rgba(8,145,178,0.08); }
.pipeline-num  { width: 28px; height: 28px; background: linear-gradient(135deg, #0891b2, #4f46e5); border-radius: 50%; display: flex; align-items: center; justify-content: center; font-size: 0.72rem; font-weight: 800; color: white; flex-shrink: 0; }
.pipeline-cap  { font-size: 0.8rem; font-weight: 700; color: #0891b2; text-transform: uppercase; letter-spacing: 0.07em; }
.pipeline-desc { font-size: 0.84rem; color: var(--txt-2); margin-top: 0.15rem; }

/* Section Titles */
.section-title { font-size: 1rem; font-weight: 700; color: var(--txt-1); letter-spacing: -0.01em; margin: 0 0 0.25rem 0; display: flex; align-items: center; gap: 0.5rem; }
.section-title::before { content: ''; display: inline-block; width: 3px; height: 1em; background: linear-gradient(180deg, #0891b2, #4f46e5); border-radius: 4px; }
.section-sub { font-size: 0.83rem; color: var(--txt-3); margin-bottom: 1.2rem; }

/* Chips */
.input-status-row { display: flex; gap: 0.75rem; margin: 0.75rem 0 1.2rem 0; flex-wrap: wrap; }
.input-chip { display: inline-flex; align-items: center; gap: 0.4rem; padding: 0.3rem 0.7rem; border-radius: 6px; font-size: 0.78rem; font-weight: 600; border: 1px solid; }
.chip-attached { background: #dcfce7; border-color: #86efac; color: #14532d; }
.chip-missing  { background: #f1f5f9; border-color: #e2e8f0; color: var(--txt-3); }

[data-testid="stChatMessage"] { background: var(--surface) !important; border: 1px solid var(--border) !important; border-radius: 10px !important; box-shadow: var(--shadow-sm) !important; }

[data-testid="stProgressBar"] > div > div { background: linear-gradient(90deg, #0891b2, #4f46e5) !important; }

[data-testid="stFileDropzoneInstructions"] p,
[data-testid="stFileDropzoneInstructions"] span,
.stFileUploader p, .stFileUploader span, .stFileUploader small,
[data-testid="stFileUploader"] p, [data-testid="stFileUploader"] small,
[data-testid="stFileUploader"] span { color: var(--txt-3) !important; }
[data-testid="stFileUploader"] section small { color: var(--txt-4) !important; font-size: 0.75rem !important; }

[data-testid="stCaptionContainer"] p, .stCaption p { color: var(--txt-3) !important; font-size: 0.78rem !important; }

section[data-testid="stSidebar"] p,
section[data-testid="stSidebar"] li,
section[data-testid="stSidebar"] .stMarkdown p { color: var(--txt-2) !important; }

.stMarkdown p      { color: var(--txt-1); line-height: 1.75; }
.stMarkdown li     { color: var(--txt-2); }
.stMarkdown strong { color: var(--txt-1); }
.stMarkdown a      { color: #0891b2 !important; text-decoration: none; }
.stMarkdown a:hover { text-decoration: underline; }

[data-testid="stSelectbox"] div[data-baseweb="select"] div,
[data-testid="stTextInput"] input { background: #f8fafc !important; color: var(--txt-1) !important; border-color: var(--border-md) !important; }
[data-testid="stRadio"] label p, [data-testid="stCheckbox"] label p { color: var(--txt-1) !important; }
::placeholder { color: var(--txt-4) !important; opacity: 1 !important; }

[data-testid="stChatInput"] textarea { background: #f8fafc !important; color: var(--txt-1) !important; border: 1px solid var(--border-md) !important; }
[data-testid="stChatInput"] textarea::placeholder { color: var(--txt-4) !important; }
</style>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Sidebar
# ─────────────────────────────────────────────────────────────────────────────

def _render_sidebar():
    with st.sidebar:
        st.markdown("""
        <div class="sidebar-logo">
            <div class="logo-text">MedFlow AI</div>
            <div class="logo-sub">Clinical Intelligence Platform</div>
        </div>
        """, unsafe_allow_html=True)

        st.markdown('<div class="sidebar-section-label">Agent Service Mesh</div>', unsafe_allow_html=True)
        import socket
        all_online = True
        for name, port, cap in AGENTS:
            sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
            sock.settimeout(0.4)
            try:
                online = sock.connect_ex(("127.0.0.1", port)) == 0
            except Exception:
                online = False
            finally:
                sock.close()
            if not online:
                all_online = False
            dot_cls = "dot-online" if online else "dot-offline"
            st.markdown(f"""
            <div class="agent-row">
                <div class="agent-info">
                    <span class="agent-name">{name}</span>
                    <span class="agent-cap">{cap} &nbsp;·&nbsp; :{port}</span>
                </div>
                <div class="agent-dot {dot_cls}"></div>
            </div>
            """, unsafe_allow_html=True)

        if all_online:
            st.success("All 5 agents online", icon=None)
        else:
            st.warning("Some agents offline — run `python main.py`")

        st.markdown("---")
        st.markdown('<div class="sidebar-section-label">Quick Actions</div>', unsafe_allow_html=True)

        if st.button("Refresh Agent Status", use_container_width=True):
            st.rerun()

        if st.button("Clear Idempotency Cache", use_container_width=True):
            import glob
            removed = 0
            for f in glob.glob(os.path.join(PROJECT_ROOT, "cache", "idempotency", "*.json")):
                try:
                    os.remove(f)
                    removed += 1
                except Exception:
                    pass
            st.success(f"Cleared {removed} cached result(s).")

        st.markdown("---")
        st.markdown('<div class="sidebar-section-label">System</div>', unsafe_allow_html=True)
        st.caption("A2A + MCP Architecture")
        st.caption("SQLite Registry · SSE Transport")
        st.caption("Gemini AI Backend")


# ─────────────────────────────────────────────────────────────────────────────
# Hero Header
# ─────────────────────────────────────────────────────────────────────────────

def _render_hero():
    st.markdown("""
    <div class="hero-wrap">
        <div class="hero-brand">Philips Healthcare &nbsp;·&nbsp; Clinical AI Division</div>
        <h1 class="hero-title">MedFlow AI</h1>
        <p class="hero-sub">
            Autonomous multi-agent clinical workflow intelligence.<br>
            Upload patient documents to trigger a full diagnostic pipeline in seconds.
        </p>
        <div class="hero-badges">
            <span class="hero-badge badge-cyan">A2A Architecture</span>
            <span class="hero-badge badge-indigo">MCP Transport</span>
            <span class="hero-badge badge-green">5-Agent Service Mesh</span>
        </div>
    </div>
    """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Landing / Welcome
# ─────────────────────────────────────────────────────────────────────────────

def _show_landing():
    c1, c2, c3 = st.columns(3)
    with c1:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-icon kpi-icon-cyan">
                <span style="font-size:1.3rem;color:#06b6d4;">&#9672;</span>
            </div>
            <div class="kpi-value">5</div>
            <div class="kpi-label">Independent Agent Servers</div>
        </div>
        """, unsafe_allow_html=True)
    with c2:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-icon kpi-icon-indigo">
                <span style="font-size:1.3rem;color:#818cf8;">&#8616;</span>
            </div>
            <div class="kpi-value">DAG</div>
            <div class="kpi-label">Dynamic Execution Planning</div>
        </div>
        """, unsafe_allow_html=True)
    with c3:
        st.markdown("""
        <div class="kpi-card">
            <div class="kpi-icon kpi-icon-green">
                <span style="font-size:1.3rem;color:#10b981;">&#10003;</span>
            </div>
            <div class="kpi-value">PHI</div>
            <div class="kpi-label">Redaction & Audit Logging</div>
        </div>
        """, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)
    st.markdown("""
    <div class="section-title">How It Works</div>
    <div class="section-sub">The autonomous pipeline executes in six stages, resolving agents dynamically from the registry.</div>
    """, unsafe_allow_html=True)

    steps = [
        ("Agent Discovery",     "Registry resolves required capabilities to active MCP microservices."),
        ("Workflow Planning",   "Planner agent generates a dynamic Task DAG — no hardcoded agent names."),
        ("Document Extraction", "Medical Reader extracts structured entities from PDF via OCR or digital text."),
        ("Lab Analysis",        "Lab Analyzer validates all values against standardized CLIA reference ranges."),
        ("Risk Detection",      "Risk Detector flags clinical conditions with confidence-scored evidence."),
        ("Report Generation",   "Report Generator synthesises a physician-grade Markdown clinical summary."),
    ]
    for i, (cap, desc) in enumerate(steps, start=1):
        st.markdown(f"""
        <div class="pipeline-step">
            <div class="pipeline-num">{i}</div>
            <div>
                <div class="pipeline-cap">{cap}</div>
                <div class="pipeline-desc">{desc}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Upload Section
# ─────────────────────────────────────────────────────────────────────────────

def _render_upload():
    st.markdown("""
    <div class="section-title">Clinical Data Input</div>
    <div class="section-sub">Upload patient artifacts. Provide at least one source to begin analysis.</div>
    """, unsafe_allow_html=True)

    col1, col2, col3 = st.columns(3)
    with col1:
        pdf_file = st.file_uploader("Medical Report", type=["pdf"], key="pdf",
                                     help="Digital or scanned PDF. OCR applied automatically to scanned documents.")
    with col2:
        excel_file = st.file_uploader("Laboratory Results", type=["xlsx", "xls"], key="excel",
                                       help="Excel workbook with test_name and value columns.")
    with col3:
        notes_text = st.text_area("Physician Notes", height=118, key="notes",
                                   placeholder="Enter clinical observations, chief complaint, relevant history...")

    st.markdown("<br>", unsafe_allow_html=True)
    _, btn_col, _ = st.columns([1, 2, 1])
    with btn_col:
        run_button = st.button(
            "Run Clinical Analysis",
            use_container_width=True,
            type="primary",
        )

    return pdf_file, excel_file, notes_text, run_button


# ─────────────────────────────────────────────────────────────────────────────
# Execution timeline log classifier
# ─────────────────────────────────────────────────────────────────────────────

def _get_tl_class(entry: str) -> tuple:
    el = entry.lower()
    if "orchestrator" in entry or "dag" in el or "batch" in el or "corr=" in entry or "plan:" in entry or "tasks:" in entry:
        return "tl-orch", "dot-orch"
    if "medical_reader" in entry or "pdf" in el:
        return "tl-reader", "dot-reader"
    if "lab_analyzer" in entry or "lab_analysis" in el:
        return "tl-lab", "dot-lab"
    if "risk_detector" in entry or "risk_detection" in el:
        return "tl-risk", "dot-risk"
    if "report_generator" in entry or "report_generation" in el:
        return "tl-report", "dot-report"
    if "planner" in el:
        return "tl-planner", "dot-planner"
    eu = entry.upper()
    if "[warn]" in eu or "[failed]" in eu or "[error]" in eu or "[blocked]" in eu or "[exception]" in eu:
        return "tl-warn", "dot-warn"
    if "[ok]" in eu or "complete" in el:
        return "tl-ok", "dot-ok"
    return "tl-orch", "dot-orch"


# ─────────────────────────────────────────────────────────────────────────────
# Analysis runner
# ─────────────────────────────────────────────────────────────────────────────

def _run_analysis(input_files: dict):
    from main import run_analysis_sync

    progress_bar = st.progress(0, text="Initializing agent pipeline...")

    with st.spinner("Processing clinical artifacts across 5 agents..."):
        final_result = run_analysis_sync(input_files)

    progress_bar.progress(1.0, text="Pipeline complete.")

    st.session_state["final_result"] = final_result

    # Input summary chips
    chips_html = '<div class="input-status-row">'
    for key, label in [("pdf", "PDF Report"), ("excel", "Lab Results"), ("notes", "Physician Notes")]:
        if key in input_files:
            chips_html += f'<span class="input-chip chip-attached">&#10003; {label}</span>'
        else:
            chips_html += f'<span class="input-chip chip-missing">— {label}</span>'
    chips_html += '</div>'
    st.markdown(chips_html, unsafe_allow_html=True)

    # Execution Timeline
    st.markdown('<div class="section-title">Execution Timeline</div>', unsafe_allow_html=True)
    tl_html = '<div class="timeline-wrap">'
    for entry in final_result.get("execution_log", []):
        cls, dot = _get_tl_class(entry)
        tl_html += f'<div class="tl-entry {cls}"><div class="tl-dot {dot}"></div><span>{html.escape(entry)}</span></div>'
    tl_html += '</div>'
    st.markdown(tl_html, unsafe_allow_html=True)

    st.markdown("<br>", unsafe_allow_html=True)

    # Results tabs
    tab_report, tab_risks, tab_labs, tab_patient, tab_pipeline, tab_perf, tab_chat = st.tabs([
        "Clinical Report",
        "Risk Assessment",
        "Lab Results",
        "Patient Data",
        "Pipeline Plan",
        "Performance",
        "Diagnostic Chat",
    ])

    with tab_report:
        report = final_result.get("final_report", "")
        if report:
            st.markdown(report)
        else:
            st.info("No report generated for this run.")

    with tab_risks:
        _display_risks(final_result.get("risks", []))

    with tab_labs:
        _display_labs(final_result.get("lab_results", {}))

    with tab_patient:
        _display_patient(final_result.get("patient_data", {}))

    with tab_pipeline:
        _display_planner(final_result.get("tasks", []))

    with tab_perf:
        _display_performance(final_result.get("performance", {}))

    with tab_chat:
        _display_chat()

    for w in final_result.get("warnings", []):
        st.warning(w)


# ─────────────────────────────────────────────────────────────────────────────
# Risk Display
# ─────────────────────────────────────────────────────────────────────────────

def _display_risks(risks: list):
    if not risks:
        st.success("No significant clinical risks detected in the provided data.")
        return

    st.markdown(f'<div class="section-sub">{len(risks)} condition(s) evaluated from combined clinical and laboratory findings.</div>', unsafe_allow_html=True)

    for risk in risks:
        conf = risk.get("confidence", 0) or 0
        sev  = str(risk.get("severity", "low")).lower()

        if conf >= 0.7 or sev == "critical":
            card_cls, badge_cls, fill_cls, badge_label = "risk-critical", "badge-critical", "fill-critical", "CRITICAL"
        elif conf >= 0.5 or sev == "high":
            card_cls, badge_cls, fill_cls, badge_label = "risk-high", "badge-high", "fill-high", "HIGH"
        elif conf >= 0.35 or sev == "moderate":
            card_cls, badge_cls, fill_cls, badge_label = "risk-moderate", "badge-moderate", "fill-moderate", "MODERATE"
        else:
            card_cls, badge_cls, fill_cls, badge_label = "risk-low", "badge-low", "fill-low", "LOW"

        safe_risk  = html.escape(str(risk.get("risk", "Unknown Risk")))
        safe_exp   = html.escape(str(risk.get("explanation", "No explanation provided.")))
        safe_cr    = html.escape(str(risk.get("confidence_reason", "—")))
        safe_rec   = html.escape(str(risk.get("recommendation", "Consult specialist.")))
        conf_pct   = f"{conf:.0%}"
        bar_width  = f"{int(conf * 100)}%"

        st.markdown(f"""
        <div class="risk-card {card_cls}">
            <div class="risk-title">
                <span class="risk-badge {badge_cls}">{badge_label}</span>
                {safe_risk}
            </div>
            <div class="risk-conf-bar-wrap">
                <div class="risk-conf-bar">
                    <div class="risk-conf-fill {fill_cls}" style="width:{bar_width}"></div>
                </div>
                <span class="risk-conf-pct">{conf_pct}</span>
            </div>
            <div class="risk-field"><strong>Clinical Basis:</strong> {safe_exp}</div>
            <div class="risk-field"><strong>Confidence Rationale:</strong> {safe_cr}</div>
            <div class="risk-field"><strong>Recommended Action:</strong> {safe_rec}</div>
        </div>
        """, unsafe_allow_html=True)

        indicators = risk.get("indicators", [])
        if indicators:
            with st.expander(f"Evidence — {risk.get('risk', '')}"):
                for ind in indicators:
                    strength = str(ind.get("strength", "unknown")).upper()
                    st.markdown(f"- **[{strength}] {ind.get('type', '')}**: {ind.get('detail', '')}")


# ─────────────────────────────────────────────────────────────────────────────
# Lab Display
# ─────────────────────────────────────────────────────────────────────────────

def _display_labs(lab_results: dict):
    if not lab_results or lab_results.get("status") != "success":
        st.info("No laboratory data available. Upload an Excel file with lab values.")
        return

    n_crit = len(lab_results.get("critical", []))
    n_abn  = len(lab_results.get("abnormal", []))
    n_norm = len(lab_results.get("normal", []))

    st.markdown(f"""
    <div class="lab-counter-row">
        <div class="lab-counter lab-critical-c">
            <div class="lab-counter-num lc-critical">{n_crit}</div>
            <div class="lab-counter-lbl lc-critical">Critical</div>
        </div>
        <div class="lab-counter lab-abnormal-c">
            <div class="lab-counter-num lc-abnormal">{n_abn}</div>
            <div class="lab-counter-lbl lc-abnormal">Abnormal</div>
        </div>
        <div class="lab-counter lab-normal-c">
            <div class="lab-counter-num lc-normal">{n_norm}</div>
            <div class="lab-counter-lbl lc-normal">Normal</div>
        </div>
    </div>
    """, unsafe_allow_html=True)

    def _lab_item(item, status_cls, status_lbl):
        t = html.escape(str(item.get("test", "Unknown")))
        v = html.escape(str(item.get("value", "—")))
        u = html.escape(str(item.get("unit", "")))
        r = html.escape(str(item.get("normal_range", "—")))
        return f"""
        <div class="lab-item">
            <span class="lab-item-name">{t}</span>
            <span class="lab-item-val">{v} {u} &nbsp; (ref: {r})</span>
            <span class="lab-item-status {status_cls}">{status_lbl}</span>
        </div>"""

    if lab_results.get("critical"):
        st.markdown("**Critical Deviations**")
        items_html = "".join(_lab_item(i, "status-critical", "Critical") for i in lab_results["critical"])
        st.markdown(items_html, unsafe_allow_html=True)

    if lab_results.get("abnormal"):
        st.markdown("**Abnormal Variances**")
        items_html = "".join(_lab_item(i, "status-abnormal", "Abnormal") for i in lab_results["abnormal"])
        st.markdown(items_html, unsafe_allow_html=True)

    if lab_results.get("normal"):
        with st.expander(f"Normal Values ({n_norm})"):
            items_html = "".join(_lab_item(i, "status-normal", "Normal") for i in lab_results["normal"])
            st.markdown(items_html, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Patient Data Display
# ─────────────────────────────────────────────────────────────────────────────

def _display_patient(patient_data: dict):
    if not patient_data or patient_data.get("status") not in ["success", "error"]:
        st.info("No patient demographics extracted. Upload a PDF medical report.")
        return

    method = patient_data.get("extraction_method", "")
    if method == "pypdf":
        st.markdown('<span class="input-chip chip-attached">Digital PDF — Text Extraction</span>', unsafe_allow_html=True)
    elif method == "ocr":
        st.warning("Scanned document processed via OCR — verify critical values manually.")
    elif method == "ocr_failed":
        st.error(f"Unreadable document: {patient_data.get('reason', 'Extraction failed.')}")
        return

    st.markdown("<br>", unsafe_allow_html=True)

    fields = [
        ("Patient Name",    patient_data.get("patient_name", "—")),
        ("Patient ID",      patient_data.get("patient_id", "—")),
        ("Age",             patient_data.get("age", "—")),
        ("Sex",             str(patient_data.get("sex", "—")).capitalize()),
    ]
    grid_html = '<div class="patient-grid">'
    for lbl, val in fields:
        grid_html += f"""
        <div class="patient-field">
            <div class="patient-field-label">{html.escape(lbl)}</div>
            <div class="patient-field-value">{html.escape(str(val))}</div>
        </div>"""
    grid_html += "</div>"
    st.markdown(grid_html, unsafe_allow_html=True)

    if patient_data.get("chief_complaint"):
        st.markdown(f"**Primary Indication:** {patient_data['chief_complaint']}")

    col1, col2 = st.columns(2)
    with col1:
        if patient_data.get("vital_signs"):
            st.markdown("**Recorded Vitals**")
            for k, v in patient_data["vital_signs"].items():
                if v:
                    st.markdown(f"- **{k.replace('_', ' ').title()}**: {v}")

    with col2:
        if patient_data.get("symptoms"):
            st.markdown("**Reported Symptoms**")
            for s in patient_data["symptoms"]:
                sev = str(s.get("severity", "unknown")).upper()
                st.markdown(f"- {s.get('symptom', '?')} [{sev}]")

    if patient_data.get("current_medications"):
        st.markdown("**Active Prescriptions**")
        for med in patient_data["current_medications"]:
            st.markdown(f"- {med.get('drug', '?')} — {med.get('dosage', '')} {med.get('frequency', '')}")


# ─────────────────────────────────────────────────────────────────────────────
# Planner DAG Display
# ─────────────────────────────────────────────────────────────────────────────

def _display_planner(tasks: list):
    if not tasks:
        st.info("No pipeline plan was generated.")
        return

    st.markdown('<div class="section-sub">Dynamically resolved execution plan — capabilities only, no hardcoded agent names.</div>', unsafe_allow_html=True)

    for i, task in enumerate(tasks):
        cap   = task.get("agent", "unknown").replace("_", " ").title()
        reason = task.get("reason", "Standard protocol execution.")
        priority = task.get("priority", i + 1)
        st.markdown(f"""
        <div class="pipeline-step">
            <div class="pipeline-num">{priority}</div>
            <div>
                <div class="pipeline-cap">{html.escape(cap)}</div>
                <div class="pipeline-desc">{html.escape(reason)}</div>
            </div>
        </div>
        """, unsafe_allow_html=True)


# ─────────────────────────────────────────────────────────────────────────────
# Performance Telemetry
# ─────────────────────────────────────────────────────────────────────────────

def _display_performance(perf_data: dict):
    if not perf_data:
        st.info("Performance telemetry unavailable.")
        return

    c1, c2, c3 = st.columns(3)
    c1.metric("Wall Clock (s)",     perf_data.get("wall_clock_seconds", 0))
    c2.metric("Compute Time (s)",   perf_data.get("total_compute_seconds", 0))
    c3.metric("Parallelism Gain",   f"{perf_data.get('parallelism_gain_ratio', 1)}x")
    st.caption("Parallelism Gain = Total Node Compute / Elapsed Wall Clock. Values > 1.0 indicate effective async concurrency.")

    try:
        import plotly.express as px
        import pandas as pd

        timeline = perf_data.get("task_timeline", [])
        if not timeline:
            return

        df = pd.DataFrame(timeline)
        start_min = df["started_at"].min()
        df["Start_ms"] = (df["started_at"] - start_min) * 1000
        df["End_ms"]   = df["Start_ms"] + (df["duration_seconds"] * 1000)

        color_map = {
            "completed": "#06b6d4",
            "failed":    "#ef4444",
            "running":   "#f59e0b",
            "pending":   "#334155",
        }

        fig = px.timeline(
            df, x_start="Start_ms", x_end="End_ms", y="agent",
            color="status", hover_name="name",
            color_discrete_map=color_map,
            title="Agent Concurrency Timeline"
        )
        fig.update_yaxes(autorange="reversed")
        fig.update_xaxes(title_text="Elapsed (ms)")
        fig.layout.xaxis.type = "linear"
        fig.data[0].x = df.End_ms - df.Start_ms
        fig.update_layout(
            paper_bgcolor="#060d1a",
            plot_bgcolor="#0b1221",
            font=dict(family="Inter", color="#94a3b8"),
            title_font=dict(size=15, color="#e2e8f0"),
            legend=dict(bgcolor="rgba(0,0,0,0)", font=dict(color="#94a3b8")),
        )
        fig.update_xaxes(gridcolor="rgba(255,255,255,0.04)", zerolinecolor="rgba(255,255,255,0.05)")
        fig.update_yaxes(gridcolor="rgba(255,255,255,0.04)")

        st.plotly_chart(fig, width="stretch")
    except Exception as e:
        st.caption(f"Chart unavailable: {e}")


# ─────────────────────────────────────────────────────────────────────────────
# Diagnostic Chat
# ─────────────────────────────────────────────────────────────────────────────

def _display_chat():
    st.markdown('<div class="section-sub">Ask targeted questions about the patient findings.</div>', unsafe_allow_html=True)

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    for msg in st.session_state.chat_history:
        with st.chat_message(msg["role"]):
            st.markdown(msg["content"])

    if user_query := st.chat_input("Ask about clinical findings, risks, or recommendations..."):
        with st.chat_message("user"):
            st.markdown(user_query)
        st.session_state.chat_history.append({"role": "user", "content": user_query})

        with st.chat_message("assistant"):
            with st.spinner("Analyzing..."):
                from agents.chat_node import chat_with_data_node
                history_str = "\n".join([
                    f"{m['role'].upper()}: {m['content']}"
                    for m in st.session_state.chat_history[:-1]
                ])
                state    = st.session_state.get("final_result", {})
                response = chat_with_data_node(state, user_query, history_str)
                st.markdown(response)

        st.session_state.chat_history.append({"role": "assistant", "content": response})


# ─────────────────────────────────────────────────────────────────────────────
# Live Agent Logs
# ─────────────────────────────────────────────────────────────────────────────

def _show_live_agent_logs():
    st.markdown("---")
    st.markdown('<div class="section-title">Agent Subprocess Logs</div>', unsafe_allow_html=True)
    col_btn, _ = st.columns([1, 5])
    with col_btn:
        if st.button("Refresh Logs", key="refresh_logs_btn"):
            st.rerun()

    with st.expander("Live Terminal Output", expanded=False):
        cols = st.columns(len(AGENT_LOG_FILES))
        for col, (label, agent_id) in zip(cols, AGENT_LOG_FILES):
            log_path = os.path.join(LOGS_DIR, f"{agent_id}.log")
            with col:
                st.markdown(f"**{label}**")
                if not os.path.exists(log_path):
                    st.caption("Not started")
                else:
                    try:
                        with open(log_path, "r", encoding="utf-8", errors="replace") as f:
                            lines = f.readlines()
                        st.code("".join(lines[-18:]) or "(empty)", language=None)
                    except Exception as exc:
                        st.caption(f"Read error: {exc}")


# ─────────────────────────────────────────────────────────────────────────────
# MAIN
# ─────────────────────────────────────────────────────────────────────────────

def main():
    _inject_css()
    _render_sidebar()
    _render_hero()

    st.markdown("---")

    pdf_file, excel_file, notes_text, run_button = _render_upload()

    st.markdown("---")

    if not run_button:
        _show_landing()
        _show_live_agent_logs()
        return

    if not pdf_file and not excel_file and not notes_text:
        st.error("Provide at least one clinical artifact to begin analysis.")
        return

    # Save to temp
    input_files = {}
    temp_dir = tempfile.mkdtemp()

    if pdf_file:
        p = os.path.join(temp_dir, "uploaded_report.pdf")
        with open(p, "wb") as f:
            f.write(pdf_file.getbuffer())
        input_files["pdf"] = p

    if excel_file:
        p = os.path.join(temp_dir, "uploaded_labs.xlsx")
        with open(p, "wb") as f:
            f.write(excel_file.getbuffer())
        input_files["excel"] = p

    if notes_text and notes_text.strip():
        input_files["notes"] = notes_text.strip()

    _run_analysis(input_files)
    _show_live_agent_logs()


if __name__ == "__main__":
    main()
