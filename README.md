# MedFlow AI 🏥

**Autonomous Clinical Workflow Intelligence System**  
*Multi-agent AI that dynamically analyzes medical data with explainable reasoning.*

---

## 🚀 Quick Start

### 1. Install dependencies
```bash
pip install -r requirements.txt
```

### 2. Set environment variable
```bash
copy .env.example .env
# Edit .env and add your OpenAI API key
```

### 3. Run the Streamlit app
```bash
streamlit run app.py
```

---

## 🏗️ Architecture

```
                    ┌─────────────┐
          inputs ──▶│   PLANNER   │ (LLM-driven task generation)
                    └──────┬──────┘
                           │ dynamic task list
              ┌────────────┼────────────┐
              ▼            ▼            │
       ┌─────────┐  ┌──────────┐       │
       │ MEDICAL │  │   LAB    │       │
       │ READER  │  │ANALYZER  │       │
       └────┬────┘  └────┬─────┘       │
             └─────┬──────┘            │
                   ▼                   │
            ┌─────────────┐            │
            │    RISK     │◀───────────┘
            │  DETECTOR   │
            └──────┬──────┘
                   ▼
            ┌─────────────┐
            │   REPORT    │
            │  GENERATOR  │
            └─────────────┘
```

All agents share a **ClinicalState** object (A2A communication).

---

## 📁 Folder Structure

```
PHILIPS_HACKATHON/
├── app.py              # Streamlit UI entry point
├── core/
│   ├── state.py        # ClinicalState TypedDict (shared A2A state)
│   ├── graph.py        # LangGraph orchestration + routing
│   └── prompts.py      # Agent prompts (enforce JSON output)
├── agents/
│   ├── nodes.py        # All 5 agent node functions
│   └── tools.py        # PDF parser + pandas lab analyzer
├── data/               # Demo scenario files
│   ├── scenario1_patient_report.pdf   (normal patient)
│   ├── scenario1_normal_labs.xlsx
│   ├── scenario2_patient_report.pdf   (diabetic patient)
│   ├── scenario2_diabetic_labs.xlsx
│   └── scenario3_minimal_labs.xlsx    (missing data demo)
├── requirements.txt
└── .env.example
```

---

## 🧪 Demo Scenarios

| Scenario | Input | Expected Output |
|----------|-------|-----------------|
| **1** — Normal Patient | PDF + Excel (normal values) | No risks detected, clean report |
| **2** — Diabetic Patient | PDF + Excel (high glucose, HbA1c) | Diabetes + Hypertension risks flagged |
| **3** — Missing Data | Excel only (partial CBC) | Adaptive — skips PDF reader, warns about limited analysis |

---

## 🤖 Agent Descriptions

| Agent | Role | Tools Used |
|-------|------|-----------|
| **Planner** | Decides which agents to run + order | LLM (GPT-4o) |
| **Medical Reader** | Extracts patient info from PDF | PyPDF + LLM |
| **Lab Analyzer** | Checks lab values vs reference ranges | Pandas |
| **Risk Detector** | Detects clinical risks + confidence scores | LLM |
| **Report Generator** | Final clinical summary | LLM |

---

## 💡 Key Features

- ✅ **Dynamic Planning** — LLM decides which agents to activate based on input
- ✅ **A2A Communication** — Shared state across all agents
- ✅ **Explainability** — Every risk includes *why* it was flagged
- ✅ **Confidence Scoring** — With *reason* for the score level
- ✅ **Failure Handling** — Warnings for missing/corrupt data
- ✅ **Live Execution Log** — Real-time timeline in Streamlit UI

---

## ⚙️ Environment Variables

```
OPENAI_API_KEY=sk-...
```

---

## 📊 Sample Risk Output

```json
{
  "risk": "Type 2 Diabetes",
  "confidence": 0.82,
  "confidence_reason": "Strong correlation between fasting glucose 185 mg/dL, HbA1c 7.8%, and reported polyuria/polydipsia symptoms",
  "explanation": "Fasting glucose 185 mg/dL (normal <100), HbA1c 7.8% (diabetic threshold >6.5%), with classic triad of symptoms",
  "severity": "high",
  "recommendation": "Refer to endocrinologist; initiate metformin therapy; repeat HbA1c in 3 months",
  "indicators": [
    {"type": "lab", "detail": "Glucose: 185 mg/dL", "strength": "strong"},
    {"type": "lab", "detail": "HbA1c: 7.8%", "strength": "strong"},
    {"type": "symptom", "detail": "Polyuria + Polydipsia", "strength": "moderate"}
  ]
}
```
