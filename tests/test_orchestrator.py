"""
MedFlow AI - Component Tests
=============================
Integration test suite explicitly focused on:
  1. DAG parallel execution mapping
  2. Circuit Breaker failure handling
  3. Strict Pydantic LLM payload validation
"""

import pytest
import asyncio
from typing import Any, Dict

from core.task_dag import TaskDAG, TaskNode
from core.circuit_breaker import CircuitBreaker
from core.mcp_validator import validate_mcp_output
from pydantic import ValidationError

@pytest.mark.asyncio
async def test_circuit_breaker_transitions():
    cb = CircuitBreaker(failure_threshold=2, recovery_timeout_seconds=0.1)
    
    # Starts CLOSED
    assert cb.is_allowed("test_cap") == True
    
    # 1 Fail
    cb.record_failure("test_cap")
    assert cb.is_allowed("test_cap") == True  # Under threshold
    
    # Threshold hit -> OPEN
    cb.record_failure("test_cap")
    assert cb.is_allowed("test_cap") == False
    
    # Recovery timeout
    await asyncio.sleep(0.2)
    
    # HALF OPEN transition allowed
    assert cb.is_allowed("test_cap") == True
    
    # Success -> CLOSED
    cb.record_success("test_cap")
    assert cb.is_allowed("test_cap") == True
    
def test_strict_mcp_validation_passes():
    payload = {
        "patient_id": "123",
        "patient_name": "John Doe",
        "age": 45,
        "sex": "M",
        "clinical_history": "None",
        "extraction_method": "pypdf"
    }
    
    validated = validate_mcp_output("pdf_extraction", payload)
    assert validated["patient_name"] == "John Doe"

def test_strict_mcp_validation_fails_on_missing_fields():
    payload = {
        "patient_id": "123",
        # Missing required fields
    }
    
    with pytest.raises(ValueError, match="Strict MCP Validation Failed"):
        validate_mcp_output("pdf_extraction", payload)

def test_task_dag_topological_sort():
    t1 = TaskNode(task_id="1", description="A", capability="A")
    t2 = TaskNode(task_id="2", description="B", capability="B", depends_on=["1"])
    t3 = TaskNode(task_id="3", description="C", capability="C", depends_on=["1"])
    t4 = TaskNode(task_id="4", description="D", capability="D", depends_on=["2", "3"])
    
    dag = TaskDAG(
        dag_id="test",
        planning_reasoning="test",
        tasks=[t1, t2, t3, t4]
    )
    
    order = dag.get_execution_order()
    
    assert len(order) == 3
    assert len(order[0]) == 1 # A
    assert len(order[1]) == 2 # B, C (Parallel)
    assert len(order[2]) == 1 # D
