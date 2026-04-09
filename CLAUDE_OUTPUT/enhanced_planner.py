"""
Enhanced Planner Agent - v2
Using master system prompt with advanced decision logic
"""

import json
import logging
from typing import Dict, Any
from langchain.chat_models import ChatOpenAI
from langchain.prompts import ChatPromptTemplate
from pydantic import BaseModel, Field

logger = logging.getLogger(__name__)


class WorkflowDecision(BaseModel):
    """Structured workflow decision"""
    analysis_type: str = Field(description="basic|comprehensive|emergency")
    execute_medical_reader: bool
    execute_lab_analysis: bool
    execute_risk_detection: bool
    reasoning: str
    priority_flags: list = Field(default_factory=list)
    estimated_processing_time: str = ""


class EnhancedPlannerAgent:
    """
    Enhanced Planner Agent with:
    - Sophisticated decision logic
    - Confidence in decisions
    - Adaptive timing estimates
    - Priority signal detection
    """
    
    def __init__(self, config):
        self.config = config
        self.model = ChatOpenAI(
            model_name="gpt-4",
            temperature=0.2,  # Deterministic
            api_key=config.OPENAI_API_KEY
        )
        
        # Decision rules based on input combinations
        self.decision_matrix = {
            (False, False, False): {"type": "basic", "workers": ["report_generator"]},
            (True, False, False): {"type": "basic", "workers": ["medical_reader", "report_generator"]},
            (False, True, False): {"type": "basic", "workers": ["lab_analysis", "report_generator"]},
            (False, False, True): {"type": "basic", "workers": ["risk_detection", "report_generator"]},
            (True, True, False): {"type": "comprehensive", "workers": ["medical_reader", "lab_analysis", "risk_detection", "report_generator"]},
            (True, False, True): {"type": "comprehensive", "workers": ["medical_reader", "risk_detection", "report_generator"]},
            (False, True, True): {"type": "comprehensive", "workers": ["lab_analysis", "risk_detection", "report_generator"]},
            (True, True, True): {"type": "comprehensive", "workers": ["medical_reader", "lab_analysis", "risk_detection", "report_generator"]},
        }
    
    async def plan_workflow(self, available_inputs: Dict[str, bool]) -> Dict[str, Any]:
        """
        Analyzes available inputs and creates intelligent workflow plan.
        
        Args:
            available_inputs: {
                "has_pdf": bool,
                "has_excel": bool,
                "has_notes": bool
            }
        
        Returns:
            Detailed workflow plan with reasoning
        """
        
        has_pdf = available_inputs.get("has_pdf", False)
        has_excel = available_inputs.get("has_excel", False)
        has_notes = available_inputs.get("has_notes", False)
        
        logger.info(f"Planner analyzing inputs: PDF={has_pdf}, Excel={has_excel}, Notes={has_notes}")
        
        # Step 1: Use decision matrix for baseline
        decision_key = (has_pdf, has_excel, has_notes)
        baseline_decision = self.decision_matrix.get(
            decision_key,
            self.decision_matrix[(False, False, False)]
        )
        
        # Step 2: Detect emergency signals
        is_emergency = await self._detect_emergency_signals(available_inputs)
        
        # Step 3: Generate detailed reasoning with LLM
        detailed_reasoning = await self._generate_reasoning(
            has_pdf, has_excel, has_notes, is_emergency
        )
        
        # Step 4: Build final plan
        plan = {
            "analysis_type": "emergency" if is_emergency else baseline_decision.get("type"),
            "execute_medical_reader": has_pdf,
            "execute_lab_analysis": has_excel,
            "execute_risk_detection": has_excel or has_notes or has_pdf,
            "reasoning": detailed_reasoning,
            "priority_flags": await self._identify_priority_flags(
                has_pdf, has_excel, has_notes
            ),
            "estimated_processing_time": self._estimate_processing_time(
                has_pdf, has_excel, has_notes
            ),
            "worker_agents": baseline_decision.get("workers", []),
            "data_completeness_score": self._calculate_completeness(
                has_pdf, has_excel, has_notes
            )
        }
        
        logger.info(f"Workflow plan: {plan['analysis_type']} analysis with {len(plan['worker_agents'])} agents")
        return plan
    
    async def _detect_emergency_signals(self, inputs: Dict[str, bool]) -> bool:
        """
        Detects if input contains emergency signals.
        In real system, would scan for critical keywords.
        """
        # Placeholder - in production, would scan content for emergency indicators
        # e.g., chest pain, unresponsive, critical lab values, etc.
        return False
    
    async def _generate_reasoning(self, has_pdf: bool, has_excel: bool, 
                                   has_notes: bool, is_emergency: bool) -> str:
        """
        Uses LLM to generate human-readable reasoning for workflow decision.
        """
        
        prompt = ChatPromptTemplate.from_template("""
You are the planning agent for a clinical AI system. Briefly explain (1-2 sentences) 
why this workflow was chosen:

- Has patient PDF: {has_pdf}
- Has lab results Excel: {has_excel}
- Has doctor notes: {has_notes}
- Emergency detected: {is_emergency}

Keep explanation concise and clinical.
        """)
        
        try:
            response = await self.model.agenerate(
                prompts=[prompt.format(
                    has_pdf=has_pdf,
                    has_excel=has_excel,
                    has_notes=has_notes,
                    is_emergency=is_emergency
                )]
            )
            return response.generations[0][0].text.strip()
        except Exception as e:
            logger.warning(f"Error generating reasoning: {e}")
            return self._fallback_reasoning(has_pdf, has_excel, has_notes)
    
    async def _identify_priority_flags(self, has_pdf: bool, has_excel: bool, 
                                       has_notes: bool) -> list:
        """
        Identifies priority items to watch during analysis.
        """
        flags = []
        
        if has_pdf and has_excel:
            flags.append("Cross-validate medical history with lab findings")
        
        if has_excel:
            flags.append("Check for abnormal lab values requiring urgent action")
        
        if has_notes:
            flags.append("Review doctor's clinical impression")
        
        if not has_pdf:
            flags.append("Limited clinical context - rely heavily on lab data")
        
        if not has_excel:
            flags.append("No objective test data - assessment based on clinical presentation")
        
        return flags
    
    def _estimate_processing_time(self, has_pdf: bool, has_excel: bool, has_notes: bool) -> str:
        """
        Estimates how long analysis will take.
        """
        base_time = 5  # seconds
        
        if has_pdf:
            base_time += 8  # PDF processing slower
        
        if has_excel:
            base_time += 5  # Excel analysis
        
        if has_notes:
            base_time += 3  # Free text processing
        
        return f"{base_time}-{base_time + 5} seconds"
    
    def _calculate_completeness(self, has_pdf: bool, has_excel: bool, has_notes: bool) -> float:
        """
        Calculates data completeness score (0.0-1.0).
        """
        score = 0.0
        weights = 0.0
        
        if has_pdf:
            score += 0.4
        weights += 0.4
        
        if has_excel:
            score += 0.35
        weights += 0.35
        
        if has_notes:
            score += 0.25
        weights += 0.25
        
        return min(1.0, score) if weights > 0 else 0.0
    
    def _fallback_reasoning(self, has_pdf: bool, has_excel: bool, has_notes: bool) -> str:
        """
        Fallback reasoning if LLM fails.
        """
        if has_pdf and has_excel:
            return "Comprehensive analysis: Both clinical history and objective lab data available."
        elif has_pdf:
            return "Basic analysis: Only medical history available, limited by lack of lab data."
        elif has_excel:
            return "Lab-focused analysis: Test results available, limited clinical context."
        else:
            return "Minimal analysis: Limited data available, basic assessment only."
    
    async def explain_decision(self, plan: Dict[str, Any]) -> str:
        """
        Generates a detailed explanation of the workflow decision.
        Good for logging and debugging.
        """
        
        explanation = f"""
WORKFLOW DECISION EXPLANATION
=============================
Analysis Type: {plan.get('analysis_type')}
Estimated Time: {plan.get('estimated_processing_time')}
Data Completeness: {plan.get('data_completeness_score', 0)*100:.0f}%

Reasoning:
{plan.get('reasoning')}

Priority Items:
{chr(10).join(f"  • {flag}" for flag in plan.get('priority_flags', []))}

Agents to Execute:
{chr(10).join(f"  • {agent}" for agent in plan.get('worker_agents', []))}
        """
        
        return explanation
