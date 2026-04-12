"""Script to replace the CSS theme in app.py."""
import re

with open("app.py", "r", encoding="utf-8") as f:
    content = f.read()

NEW_CSS = '''def _inject_css():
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
    """, unsafe_allow_html=True)'''

# Find boundaries using a pattern approach
start_marker = "def _inject_css():"
end_marker = ', unsafe_allow_html=True)\n\n\n'

start_idx = content.index(start_marker)
end_idx = content.index(end_marker, start_idx) + len(end_marker)

new_content = content[:start_idx] + NEW_CSS + "\n\n\n" + content[end_idx:]

with open("app.py", "w", encoding="utf-8") as f:
    f.write(new_content)

print("Done - wrote", len(new_content), "bytes")

# Verify syntax
import ast
ast.parse(new_content)
print("Syntax OK")
