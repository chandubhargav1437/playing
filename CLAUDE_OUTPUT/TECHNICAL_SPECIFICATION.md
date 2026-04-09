# MedFlow AI - Technical Specification

## 1. SYSTEM REQUIREMENTS

### Software Requirements
- Python 3.9+
- OpenAI API access (GPT-4)
- LangChain 0.1.0+
- Pandas 2.0.0+
- PyPDF2 4.0.0+

### Hardware Requirements
- Minimum: 2GB RAM
- Recommended: 4GB RAM
- Disk: 500MB for codebase + dependencies

### Network Requirements
- OpenAI API connectivity
- HTTPS/TLS for API calls
- Rate limit handling (60+ requests/minute)

---

## 2. ARCHITECTURE SPECIFICATION

### 2.1 System Layers

```
Layer 4: Report Generation
  └─ Synthesis + Output Formatting

Layer 3: Risk Assessment  
  └─ Signal Integration + Confidence Scoring

Layer 2: Data Analysis
  └─ Lab Processing + Medical Extraction

Layer 1: Input Routing
  └─ Adaptive Workflow Planning
```

### 2.2 Data Flow

```
Inputs (PDF, Excel, Text)
    ↓
Planner Agent (Decide Workflow)
    ↓
    ├─→ Medical Reader (if has PDF)
    ├─→ Lab Analysis (if has Excel)
    └─→ Risk Detection (integrated)
    ↓
Report Generator
    ↓
Output (JSON Report)
```

### 2.3 Agent Specifications

#### Planner Agent
- **Input**: Input availability flags
- **Process**: Decision matrix + LLM reasoning
- **Output**: Workflow plan + priority flags
- **Latency**: <2 seconds
- **Error Rate Target**: <1%

#### Medical Reader Agent
- **Input**: PDF file content
- **Process**: Text extraction + LLM parsing
- **Output**: Clinical data JSON
- **Latency**: 5-10 seconds
- **Extraction Accuracy Target**: >90%

#### Lab Analysis Agent
- **Input**: Lab results (Excel)
- **Process**: Reference range comparison + pattern detection
- **Output**: Abnormalities + patterns JSON
- **Latency**: 3-5 seconds
- **Accuracy Target**: >95%

#### Risk Detection Agent
- **Input**: Medical + Lab data
- **Process**: Signal integration + confidence calculation
- **Output**: Risk flags with confidence
- **Latency**: 5-8 seconds
- **Confidence Calibration**: ±5%

#### Report Generator Agent
- **Input**: All previous outputs
- **Process**: Synthesis + recommendation generation
- **Output**: Complete clinical report JSON
- **Latency**: 3-5 seconds
- **Output Validation**: 100% format compliance

---

## 3. DATA STRUCTURES

### 3.1 Input Specifications

#### Patient PDF Input
```json
{
  "document_type": "clinical_report",
  "file_format": "PDF",
  "content_types": [
    "patient_demographics",
    "chief_complaint",
    "medical_history",
    "current_medications",
    "physical_examination",
    "vital_signs"
  ]
}
```

#### Lab Results Input
```json
{
  "document_type": "lab_results",
  "file_format": "Excel/CSV",
  "fields": [
    "test_name",
    "value",
    "unit",
    "reference_range",
    "date"
  ]
}
```

#### Doctor Notes Input
```json
{
  "document_type": "clinical_notes",
  "file_format": "Text",
  "content_types": [
    "assessment",
    "clinical_impression",
    "observations"
  ]
}
```

### 3.2 Output Specifications

#### Risk Flag Structure
```json
{
  "condition": "string",
  "confidence": "number (0.0-0.99)",
  "severity": "string (low|moderate|high|critical)",
  "indicators": [
    {
      "type": "string (lab|symptom|history|lifestyle)",
      "value": "string",
      "evidence_strength": "string (weak|moderate|strong)"
    }
  ],
  "explanation": "string (1-2 sentences)",
  "clinical_significance": "string",
  "recommendations": ["string"]
}
```

#### Lab Finding Structure
```json
{
  "test_name": "string",
  "value": "number",
  "unit": "string",
  "normal_range": "string",
  "status": "string (HIGH|LOW|NORMAL|CRITICAL)",
  "severity": "string",
  "deviation": "string (percentage)",
  "associated_conditions": ["string"]
}
```

#### Clinical Report Structure
```json
{
  "report_id": "string (MF_YYYYMMDDHHMMSS)",
  "generated_at": "ISO 8601 timestamp",
  "analysis_type": "string (basic|comprehensive|emergency)",
  
  "patient_summary": {
    "patient_id": "string",
    "age": "number",
    "sex": "string (male|female|other)",
    "chief_complaint": "string"
  },
  
  "clinical_findings": {
    "symptoms": ["string"],
    "medical_history": ["string"],
    "medications": ["string"],
    "allergies": ["string"]
  },
  
  "risk_assessment": {
    "overall_risk_level": "string (LOW|MODERATE|HIGH|CRITICAL)",
    "risk_flags": ["risk_flag_object"],
    "critical_alerts": ["alert_object"]
  },
  
  "recommendations": {
    "immediate_actions": ["string"],
    "follow_up_tests": ["string"],
    "specialist_referrals": ["string"],
    "timeframe": "string"
  },
  
  "quality_metrics": {
    "data_completeness": "number (0-100%)",
    "confidence_level": "string",
    "limitations": ["string"]
  }
}
```

---

## 4. ALGORITHMS

### 4.1 Confidence Scoring Algorithm

```
Base Risk: 0.30 (minimum meaningful confidence)

For each signal:
  Signal Contribution = weight × evidence_multiplier
  
  evidence_multiplier:
    weak = 0.5
    moderate = 0.8
    strong = 1.0

Total Contribution = Σ(signal contributions)
Normalized = Total / number_of_signals

Severity Multiplier:
  low = 0.6x
  moderate = 0.8x
  high = 1.0x
  critical = 1.2x (capped at 0.99)

Final Confidence = min(0.99, base_risk + normalized × severity_multiplier)
```

### 4.2 Signal Integration Algorithm

```
For each risk condition:
  
  1. Extract signals from all sources:
     - lab_signals (weight: 0.3-0.4, evidence: strong)
     - symptom_signals (weight: 0.1-0.2, evidence: moderate)
     - history_signals (weight: 0.2-0.3, evidence: strong)
     - lifestyle_signals (weight: 0.1-0.2, evidence: weak)
  
  2. Calculate signal strength:
     - Count signals
     - Assess evidence strength
     - Calculate average weight
  
  3. Detect conflicts:
     - If lab_signals and symptom_signals conflict:
       reduce confidence by 10-15%
     - If multiple sources agree:
       increase confidence by 5-10%
  
  4. Final scoring:
     confidence = base + (weighted_average × evidence_multiplier × adjustment)
```

### 4.3 Pattern Detection Algorithm

```
For Metabolic Syndrome:
  1. Count components present:
     - central_obesity (BMI > 30)
     - elevated_bp (SYS > 130)
     - elevated_glucose (fasting > 110)
     - elevated_triglycerides (> 150)
     - low_hdl (< 40)
  
  2. If components ≥ 3:
     METABOLIC_SYNDROME_DETECTED = TRUE
     confidence = 0.5 + (components × 0.125)

For Dyslipidemia:
  1. Count abnormal lipid values:
     - total_cholesterol_high
     - ldl_high
     - hdl_low
     - triglycerides_high
  
  2. If abnormalities ≥ 2:
     DYSLIPIDEMIA_DETECTED = TRUE
     severity = HIGH (if ≥ 3 abnormalities)
```

---

## 5. REFERENCE RANGES

### Clinical Reference Ranges

| Test | Normal Min | Normal Max | Critical Low | Critical High | Unit |
|------|------------|------------|--------------|---------------|------|
| Glucose (fasting) | 70 | 100 | 40 | 400 | mg/dL |
| HbA1c | 0 | 5.6 | - | 14 | % |
| BP (Systolic) | 90 | 120 | 70 | 180 | mmHg |
| BP (Diastolic) | 60 | 80 | 40 | 120 | mmHg |
| Total Cholesterol | 0 | 200 | - | 400 | mg/dL |
| LDL | 0 | 100 | - | 300 | mg/dL |
| HDL | 40 | 999 | 20 | - | mg/dL |
| Triglycerides | 0 | 150 | - | 500 | mg/dL |
| Creatinine | 0.6 | 1.2 | - | 5 | mg/dL |
| eGFR | 60 | 999 | 15 | - | mL/min |
| Hemoglobin | 13.5 | 17.5 | 7 | 20 | g/dL |
| BMI | 18.5 | 24.9 | - | 50 | kg/m2 |

---

## 6. API SPECIFICATIONS

### 6.1 Planner API

```python
async def plan_workflow(
    available_inputs: Dict[str, bool]
) -> Dict[str, Any]:
    """
    Input:
    {
      "has_pdf": bool,
      "has_excel": bool,
      "has_notes": bool
    }
    
    Output:
    {
      "analysis_type": "basic|comprehensive|emergency",
      "execute_medical_reader": bool,
      "execute_lab_analysis": bool,
      "execute_risk_detection": bool,
      "reasoning": str,
      "priority_flags": [str],
      "estimated_processing_time": str,
      "data_completeness_score": float
    }
    """
```

### 6.2 Medical Reader API

```python
async def extract_clinical_data(
    pdf_path: str
) -> Dict[str, Any]:
    """
    Input: pdf_path (string path to PDF)
    
    Output:
    {
      "status": "success|partial|error",
      "patient_id": str,
      "symptoms": [str],
      "vital_signs": {
        "blood_pressure": str,
        "heart_rate": str,
        ...
      },
      "medical_history": [str],
      "current_medications": [str],
      "allergies": [str],
      "extraction_confidence": float
    }
    """
```

### 6.3 Lab Analysis API

```python
async def analyze_lab_results(
    excel_path: str
) -> Dict[str, Any]:
    """
    Input: excel_path (string path to Excel)
    
    Output:
    {
      "status": "success|error",
      "abnormal_findings": [lab_finding],
      "normal_findings": [lab_finding],
      "patterns_detected": [pattern],
      "severity_assessment": {
        "overall_level": str,
        "critical_findings": int,
        "high_findings": int
      },
      "clinical_insights": str,
      "recommendations": [str]
    }
    """
```

### 6.4 Risk Detection API

```python
async def detect_risks(
    medical_data: Dict[str, Any],
    lab_data: Dict[str, Any],
    doctor_notes: str = ""
) -> Dict[str, Any]:
    """
    Outputs:
    {
      "status": "success|error",
      "risk_flags": [risk_flag],
      "overall_risk_profile": {
        "risk_level": str,
        "total_risks_detected": int,
        "critical_risks": int
      },
      "critical_alerts": [risk_flag],
      "recommendations": [recommendation]
    }
    """
```

---

## 7. ERROR HANDLING

### 7.1 Error Categories

| Error Type | Example | Handling |
|-----------|---------|----------|
| PDF Parse Error | Corrupted PDF | Return empty data + log error |
| Excel Parse Error | Missing columns | Attempt recovery + fallback |
| LLM API Error | Rate limit | Retry with backoff |
| JSON Parse Error | Invalid JSON | Use fallback parsing |
| Validation Error | Bad data | Flag limitation + continue |

### 7.2 Fallback Mechanisms

```
If LLM fails:
  └─ Use pattern matching + keyword extraction

If Lab data unavailable:
  └─ Skip Lab Analysis agent, continue with Medical Reader

If Confidence calculation fails:
  └─ Use baseline confidence (0.5) + manual assessment

If Report generation fails:
  └─ Return intermediate results from other agents
```

---

## 8. PERFORMANCE SPECIFICATIONS

### 8.1 Latency Targets

```
Full Analysis Pipeline:
  ├─ Input: 0-2s (file upload)
  ├─ Planner: <2s
  ├─ Medical Reader: 5-10s (parallel)
  ├─ Lab Analysis: 3-5s (parallel)
  ├─ Risk Detection: 5-8s (waits for both)
  └─ Report Generator: 3-5s
  
  Total: 15-35s (depending on inputs)
```

### 8.2 Throughput Targets

```
- Single patient: 1 analysis per 30-40 seconds
- Batch mode: 60+ analyses per hour
- Concurrent: 5-10 simultaneous analyses (with queuing)
```

### 8.3 Accuracy Targets

```
- Lab abnormality detection: >95%
- Risk condition identification: >80%
- Confidence score calibration: ±5%
- Recommendation appropriateness: >85%
```

---

## 9. SECURITY SPECIFICATIONS

### 9.1 Data Protection

```
- Encryption: TLS 1.2+ for API calls
- PII Handling: Remove/hash sensitive data where possible
- Access Control: API key required
- Audit Logging: All analyses logged with timestamp
```

### 9.2 HIPAA Compliance (Future)

```
Required additions:
- Data encryption at rest
- Access control lists
- Audit trail maintenance
- Business Associate Agreement
- Data retention policies
```

---

## 10. TESTING SPECIFICATIONS

### 10.1 Unit Tests

```
Required coverage:
- Planner decision logic: 100%
- Confidence calculation: 100%
- Pattern detection: 95%
- Reference range comparison: 100%
- Data validation: 95%
```

### 10.2 Integration Tests

```
Test scenarios:
- PDF only analysis
- Excel only analysis
- PDF + Excel analysis
- Data conflicts
- Missing data handling
- Emergency signal detection
```

### 10.3 Clinical Validation

```
Validation approach:
- Compare with clinician assessments (n=100+)
- Sensitivity/specificity analysis
- Confidence calibration testing
- Explainability review
```

---

## 11. DEPLOYMENT SPECIFICATIONS

### 11.1 Deployment Options

```
Option A: Standalone CLI
  └─ python main.py [inputs]

Option B: REST API (Future)
  └─ FastAPI endpoint
  └─ Runs on port 8000
  └─ Async request handling

Option C: Cloud Deployment
  └─ AWS Lambda + API Gateway
  └─ Container: Docker + ECR
  └─ Database: PostgreSQL RDS
```

### 11.2 Configuration Management

```
Environment variables:
- OPENAI_API_KEY
- LOG_LEVEL
- DATABASE_URL (future)
- ENVIRONMENT (dev|prod)

Config files:
- .env (local)
- config.py (defaults)
- reference_ranges.json (clinical)
```

---

## 12. MONITORING & OBSERVABILITY

### 12.1 Metrics to Track

```
- Request latency (by agent)
- Error rates (by type)
- API usage (tokens/month)
- Confidence distribution
- Risk prevalence by condition
```

### 12.2 Logging Standards

```
Format: JSON with timestamps
Levels: DEBUG, INFO, WARNING, ERROR, CRITICAL
Retention: 30 days minimum
```

---

## 13. SCALING SPECIFICATIONS

### 13.1 Horizontal Scaling

```
Current capacity: 5-10 concurrent analyses
Scaled capacity: 100+ concurrent (with load balancer)
Database sharding: By patient_id range
Caching: Lab reference ranges (Redis)
```

### 13.2 Vertical Scaling

```
CPU: 2+ cores recommended (can use 1 for dev)
RAM: 4GB minimum (can use 2GB for dev)
Storage: 100GB+ for historical data
```

---

## APPENDIX: REVISION HISTORY

| Version | Date | Changes |
|---------|------|---------|
| 1.0 | 2024-01-15 | Initial specification |
| 2.0 | 2024-01-20 | Added enhanced agents |
| 2.1 | Current | Complete system specification |

---

**Document Status**: Final ✅
**Last Updated**: 2024-01-20
**Maintained By**: MedFlow AI Development Team
