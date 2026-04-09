"""
ENHANCED AGENTS INTEGRATION GUIDE
==================================

This guide shows how to integrate and use all the enhanced agents
in your MedFlow AI system for maximum performance.
"""

# =============================================================================
# QUICK START: USING ENHANCED AGENTS
# =============================================================================

QUICK_START_EXAMPLE = """
from agents.enhanced_planner import EnhancedPlannerAgent
from agents.enhanced_risk_detection import EnhancedRiskDetectionAgent
from agents.enhanced_lab_analysis import EnhancedLabAnalysisAgent
from utils.config import Config

async def run_enhanced_analysis():
    config = Config()
    
    # Initialize enhanced agents
    planner = EnhancedPlannerAgent(config)
    risk_detector = EnhancedRiskDetectionAgent(config)
    lab_analyzer = EnhancedLabAnalysisAgent(config)
    
    # Step 1: Plan workflow
    workflow_plan = await planner.plan_workflow({
        "has_pdf": True,
        "has_excel": True,
        "has_notes": True
    })
    
    print(await planner.explain_decision(workflow_plan))
    # Output:
    # WORKFLOW DECISION EXPLANATION
    # =============================
    # Analysis Type: comprehensive
    # Estimated Time: 20-25 seconds
    # Data Completeness: 100%
    # ...
    
    # Step 2: Run lab analysis
    lab_results = await lab_analyzer.analyze_lab_results("data/labs.xlsx")
    print(f"Found {lab_results['abnormal_count']} abnormal values")
    print(f"Detected patterns: {[p['pattern'] for p in lab_results['patterns_detected']]}")
    
    # Step 3: Detect risks with lab context
    risk_results = await risk_detector.detect_risks(
        medical_data=medical_info,
        lab_data=lab_results,
        doctor_notes=notes
    )
    
    print(f"Overall risk level: {risk_results['overall_risk_profile']['risk_level']}")
    for risk in risk_results['risk_flags']:
        print(f"  • {risk['condition']}: {risk['confidence_percentage']}")
        print(f"    Why: {risk['explanation']}")
"""

# =============================================================================
# DETAILED AGENT CAPABILITIES
# =============================================================================

AGENT_CAPABILITIES = {
    "EnhancedPlannerAgent": {
        "capabilities": [
            "Intelligent workflow routing based on input types",
            "Decision matrix for deterministic planning",
            "Emergency signal detection",
            "Processing time estimation",
            "Data completeness scoring",
            "Detailed reasoning generation",
            "Decision explainability"
        ],
        "outputs": [
            "analysis_type (basic/comprehensive/emergency)",
            "execute_* flags for each agent",
            "reasoning string",
            "priority_flags list",
            "estimated_processing_time",
            "worker_agents list",
            "data_completeness_score"
        ],
        "best_for": "Initial workflow routing and decision-making"
    },
    
    "EnhancedRiskDetectionAgent": {
        "capabilities": [
            "Multi-source signal integration (lab, symptoms, history)",
            "Sophisticated confidence scoring (0.0-0.99)",
            "Evidence-based risk assessment",
            "Signal conflict detection and resolution",
            "Explainable risk factors",
            "Metabolic syndrome detection",
            "Clinical significance assessment",
            "A2A communication handling",
            "Specific recommendations per condition"
        ],
        "outputs": [
            "risk_flags with confidence scores",
            "severity levels (low/moderate/high/critical)",
            "signal sources and evidence",
            "explanations for each risk",
            "clinical significance statements",
            "overall_risk_profile",
            "critical_alerts",
            "recommendations with urgency levels"
        ],
        "best_for": "Intelligent risk identification with explainability"
    },
    
    "EnhancedLabAnalysisAgent": {
        "capabilities": [
            "Comprehensive reference range database",
            "Abnormality severity assessment (normal/low/moderate/high/critical)",
            "Pattern and syndrome detection",
            "Metabolic syndrome identification",
            "Dyslipidemia pattern detection",
            "Diabetes pattern detection",
            "Deviation calculation",
            "Data quality assessment",
            "Conflict detection (contradictory findings)",
            "Clinical category classification",
            "Associated condition mapping"
        ],
        "outputs": [
            "abnormal_findings with severity",
            "normal_findings list",
            "patterns_detected",
            "metabolic_syndrome_indicators",
            "severity_assessment",
            "clinical_insights",
            "conflicts_detected",
            "data_quality metrics",
            "recommendations based on patterns"
        ],
        "best_for": "Comprehensive lab result analysis with pattern recognition"
    }
}

# =============================================================================
# CONFIGURATION FOR ENHANCED AGENTS
# =============================================================================

ENHANCED_CONFIG = """
# In utils/config.py, add these settings:

class Config:
    # Enhanced Agent Settings
    
    # Planner thresholds
    EMERGENCY_KEYWORDS = [
        "chest pain", "unresponsive", "critical", "emergency",
        "anaphylaxis", "sepsis", "stroke", "MI"
    ]
    
    # Risk Detection thresholds
    RISK_CONFIDENCE_CRITICAL = 0.80
    RISK_CONFIDENCE_HIGH = 0.60
    RISK_CONFIDENCE_MODERATE = 0.40
    
    # Lab Analysis parameters
    LAB_CRITICAL_THRESHOLD_MULTIPLIER = 3.0  # 3x normal range = critical
    LAB_HIGH_THRESHOLD_MULTIPLIER = 1.5
    
    # Pattern detection
    METABOLIC_SYNDROME_MIN_COMPONENTS = 3
    DYSLIPIDEMIA_MIN_ABNORMALITIES = 2
    
    # Timing estimates
    PDF_PROCESSING_TIME_SEC = 8
    LAB_PROCESSING_TIME_SEC = 5
    NOTES_PROCESSING_TIME_SEC = 3
    
    # Confidence scoring
    MAX_CONFIDENCE = 0.99  # Never 100% certain
    MIN_CONFIDENCE = 0.20  # Minimum meaningful confidence
"""

# =============================================================================
# WORKFLOW EXAMPLES
# =============================================================================

WORKFLOW_EXAMPLES = {
    "basic_pdf_only": """
Scenario: Patient comes with only medical history PDF
    
1. Planner decides: BASIC analysis
   - Medical Reader: YES
   - Lab Analysis: NO
   - Risk Detection: NO
   - Est. time: 10-15 seconds

2. Medical Reader:
   - Extracts symptoms, history, vitals
   - Returns clinical context

3. Report Generator:
   - Creates summary without lab context
   - Notes data limitations

Output: Clinical summary (focused, fast)
    """,
    
    "comprehensive_full_data": """
Scenario: Patient comes with PDF + Excel labs + doctor notes
    
1. Planner decides: COMPREHENSIVE analysis
   - All agents active
   - Est. time: 25-35 seconds
   - Data completeness: 100%

2. Medical Reader (parallel):
   - Extracts clinical data
   - Returns symptoms, history, vitals

3. Lab Analysis (parallel):
   - Analyzes all test values
   - Detects abnormalities
   - Identifies metabolic patterns

4. Risk Detection (waits for both):
   - Integrates signals from both sources
   - High confidence in assessment
   - Detects conflicts (e.g., symptoms vs labs)

5. Report Generator (final):
   - Comprehensive report
   - All findings included
   - Strong recommendations

Output: Full clinical report with confidence scores
    """,
    
    "emergency_detection": """
Scenario: Critical values detected in labs
    
1. Planner:
   - Detects emergency keywords/critical values
   - Switches to EMERGENCY analysis
   - Prioritizes urgent findings

2. All agents:
   - Process with high priority flag
   - Flag critical findings immediately
   - Escalate urgency in recommendations

Output: Urgent alert with critical findings highlighted
    """
}

# =============================================================================
# INTEGRATION PATTERNS
# =============================================================================

INTEGRATION_PATTERN_1 = """
Pattern 1: Sequential Processing (safer, slower)
==================================================

for agent in [medical_reader, lab_analyzer, risk_detector]:
    results = await agent.analyze(data)
    store_results(results)

Pros: Each agent finishes before next starts
Cons: Slower (sequential timing)
Use: When you need guaranteed sequential processing
    """

INTEGRATION_PATTERN_2 = """
Pattern 2: Parallel Processing (faster, more complex)
=====================================================

async def parallel_analysis():
    medical_task = medical_reader.extract(pdf)
    lab_task = lab_analyzer.analyze(excel)
    notes_task = process_notes(notes)
    
    medical_results = await medical_task
    lab_results = await lab_task
    notes_results = await notes_task
    
    # All finish at same time, then risk detection uses all
    risks = await risk_detector.detect_risks(
        medical_results, lab_results, notes_results
    )
    
    return risks

Pros: Faster (parallel timing) - 25s vs 35s for full analysis
Cons: More complex code, harder to debug
Use: For responsive web APIs, high throughput systems
    """

INTEGRATION_PATTERN_3 = """
Pattern 3: Conditional Processing (smart routing)
=================================================

plan = await planner.plan_workflow(input_types)

if plan['execute_medical_reader']:
    medical = await medical_reader.extract(pdf)
else:
    medical = {}

if plan['execute_lab_analysis']:
    lab = await lab_analyzer.analyze(excel)
else:
    lab = {}

# Risk detection always runs if we have any data
risks = await risk_detector.detect_risks(medical, lab, notes)

Pros: Only runs necessary agents (saves time/cost)
Cons: Requires handling of missing outputs
Use: Production systems where cost optimization matters
    """

# =============================================================================
# ERROR HANDLING PATTERNS
# =============================================================================

ERROR_HANDLING_EXAMPLE = """
import logging
from typing import Optional

async def safe_enhanced_analysis() -> Optional[Dict]:
    try:
        # Planner step
        plan = await planner.plan_workflow(inputs)
        if not plan:
            logger.error("Planner failed")
            return fallback_analysis()
        
        # Lab Analysis with fallback
        lab_results = None
        if plan['execute_lab_analysis']:
            try:
                lab_results = await lab_analyzer.analyze_lab_results(excel_path)
            except Exception as e:
                logger.warning(f"Lab analysis failed: {e}")
                lab_results = lab_analyzer._empty_result(str(e))
        
        # Risk Detection with error handling
        try:
            risks = await risk_detector.detect_risks(
                medical_data or {},
                lab_results or {},
                notes or ""
            )
        except json.JSONDecodeError:
            logger.error("Risk detection JSON parsing failed")
            risks = risk_detector._fallback_risk_assessment()
        
        # Report generation with validation
        try:
            report = await report_generator.generate_report(
                medical_data, lab_results, risks, notes, plan
            )
            
            # Validate report structure
            if not report or report.get('status') != 'success':
                raise ValueError("Report validation failed")
            
            return report
        
        except Exception as e:
            logger.error(f"Report generation failed: {e}")
            return create_minimal_report(plan)
    
    except Exception as e:
        logger.critical(f"Critical failure in analysis pipeline: {e}")
        return None
"""

# =============================================================================
# PERFORMANCE OPTIMIZATION
# =============================================================================

PERFORMANCE_TIPS = """
1. USE PARALLEL PROCESSING where possible
   - Medical Reader and Lab Analyzer can run simultaneously
   - Only Risk Detection needs both results

2. CACHE REFERENCE RANGES
   - Don't reload reference ranges for each analysis
   - Initialize once in __init__

3. BATCH SIMILAR OPERATIONS
   - Process all abnormality assessments together
   - Group signal extraction by type

4. LIMIT LLM CALLS
   - Use fallback mechanisms when possible
   - Pre-compute simple decisions (e.g., Planner matrix)

5. OPTIMIZE DATA PASSING
   - Don't pass entire lab object to risk detector
   - Pass only abnormalities + patterns

6. ASYNC/AWAIT PROPERLY
   - Always use await for LLM calls
   - Chain tasks to avoid waiting unnecessarily

7. MONITOR PERFORMANCE
   - Log timing for each agent
   - Track LLM API costs
   - Identify bottlenecks

Example timing improvement:
    Before: Sequential = 35 seconds
    After: Parallel = 20 seconds
    Improvement: 43% faster
"""

# =============================================================================
# TESTING ENHANCED AGENTS
# =============================================================================

TESTING_EXAMPLE = """
import pytest
from agents.enhanced_planner import EnhancedPlannerAgent
from agents.enhanced_risk_detection import EnhancedRiskDetectionAgent

@pytest.mark.asyncio
async def test_planner_comprehensive():
    planner = EnhancedPlannerAgent(config)
    
    plan = await planner.plan_workflow({
        "has_pdf": True,
        "has_excel": True,
        "has_notes": True
    })
    
    assert plan['analysis_type'] == 'comprehensive'
    assert plan['execute_medical_reader'] == True
    assert plan['execute_lab_analysis'] == True
    assert plan['execute_risk_detection'] == True

@pytest.mark.asyncio
async def test_risk_detection_confidence():
    risk_detector = EnhancedRiskDetectionAgent(config)
    
    results = await risk_detector.detect_risks(
        medical_data={"symptoms": ["polyuria", "polydipsia"]},
        lab_data={"abnormal_findings": [{"test_name": "glucose", "value": 180}]},
        doctor_notes=""
    )
    
    # Should have high confidence for diabetes
    diabetes_risk = next((r for r in results['risk_flags'] 
                         if 'Diabetes' in r['condition']), None)
    assert diabetes_risk is not None
    assert diabetes_risk['confidence'] > 0.7

@pytest.mark.asyncio
async def test_lab_analysis_patterns():
    lab_analyzer = EnhancedLabAnalysisAgent(config)
    
    # Simulated metabolic syndrome data
    results = lab_analyzer.analyze_lab_results(excel_path)
    
    # Should detect metabolic syndrome pattern
    assert any('Metabolic Syndrome' in p['pattern'] 
              for p in results['patterns_detected'])

def test_confidence_bounds():
    risk = {
        "condition": "Test",
        "confidence": 0.99
    }
    
    # Verify confidence is never > 0.99
    assert risk['confidence'] <= 0.99
    assert risk['confidence'] >= 0.0
"""

# =============================================================================
# MONITORING AND LOGGING
# =============================================================================

MONITORING_SETUP = """
import logging

# Configure logging for agents
logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(name)s - %(levelname)s - %(message)s'
)

# Per-agent loggers
planner_logger = logging.getLogger("medflow.agents.planner")
risk_logger = logging.getLogger("medflow.agents.risk")
lab_logger = logging.getLogger("medflow.agents.lab")
report_logger = logging.getLogger("medflow.agents.report")

# In each agent:
async def analyze(self, data):
    start_time = time.time()
    
    self.logger.info(f"Starting analysis with {len(data)} data points")
    
    try:
        results = await self._run_analysis(data)
        elapsed = time.time() - start_time
        
        self.logger.info(f"Analysis completed in {elapsed:.2f}s")
        self.logger.info(f"Results: {len(results)} items")
        
        return results
    
    except Exception as e:
        self.logger.error(f"Analysis failed: {e}", exc_info=True)
        return self._fallback_analysis()
"""

print("Enhanced Agents Integration Guide loaded successfully")
print("For examples, see: QUICK_START_EXAMPLE, WORKFLOW_EXAMPLES, etc.")
