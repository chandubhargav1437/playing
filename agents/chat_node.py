"""
MedFlow AI - Interactive Chat Node
==================================
A special agent that allows the doctor to ask questions about the patient's
data and the generated report. Grounded explicitly in the ClinicalState.
"""

from typing import Dict, Any
from langchain_openai import ChatOpenAI
import os
from dotenv import load_dotenv

load_dotenv()

# We can reuse the lazy loader pattern, or just rely on a simple getter
_llm = None
def _get_llm():
    global _llm
    if _llm is None:
        _llm = ChatOpenAI(model="gpt-4o", temperature=0.1, api_key=os.getenv("OPENAI_API_KEY"))
    return _llm

CHAT_PROMPT_TEMPLATE = """You are MedFlow AI, an intelligent clinical assistant.
A doctor is asking you a question about the patient you just analyzed.

Here is the context of the patient:
---
EXTRACTED INFO:
{patient_data}

LAB RESULTS:
{lab_results}

DETECTED RISKS:
{risks}
---

Doctor's Question: {question}
Chat History: {history}

INSTRUCTIONS:
1. Answer the doctor's question concisely and professionally.
2. Only use the data provided in the context above.
3. If the answer is not in the context, state that explicitly.
4. Do NOT make up new diagnoses or guess lab values.
"""

def chat_with_data_node(state: Dict[str, Any], question: str, history: str = "") -> str:
    """Standalone node function for answering ad-hoc medical questions based on final state."""
    patient_data = state.get("patient_data", {})
    lab_results = state.get("lab_results", {})
    risks = state.get("risks", [])

    prompt = CHAT_PROMPT_TEMPLATE.format(
        patient_data=patient_data,
        lab_results=lab_results,
        risks=risks,
        question=question,
        history=history,
    )

    try:
        response = _get_llm().invoke(prompt)
        return response.content
    except Exception as e:
        return f"⚠️ Error generating response: {str(e)}"
