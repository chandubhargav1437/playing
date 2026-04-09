"""
MedFlow AI - Quick Demo Runner
================================
Run this without Streamlit to verify the graph works end-to-end.
Usage: python run_demo.py [1|2|3]
"""

import sys
import json
import os
from dotenv import load_dotenv

load_dotenv()


def run_scenario(scenario: int):
    from core.graph import medflow_graph

    data_dir = os.path.join(os.path.dirname(__file__), "data")

    scenarios = {
        1: {
            "name": "Normal Patient (No Risks Expected)",
            "input_files": {
                "pdf": os.path.join(data_dir, "scenario1_patient_report.pdf"),
                "excel": os.path.join(data_dir, "scenario1_normal_labs.xlsx"),
            },
        },
        2: {
            "name": "Diabetic Patient (High Glucose/HbA1c)",
            "input_files": {
                "pdf": os.path.join(data_dir, "scenario2_patient_report.pdf"),
                "excel": os.path.join(data_dir, "scenario2_diabetic_labs.xlsx"),
            },
        },
        3: {
            "name": "Missing Data — Adaptive Behavior",
            "input_files": {
                "excel": os.path.join(data_dir, "scenario3_minimal_labs.xlsx"),
                "notes": "Patient reports mild fatigue. No other complaints.",
            },
        },
    }

    if scenario not in scenarios:
        print(f"Invalid scenario. Choose 1, 2, or 3.")
        sys.exit(1)

    cfg = scenarios[scenario]
    print(f"\n{'='*60}")
    print(f"  MedFlow AI — Scenario {scenario}: {cfg['name']}")
    print(f"{'='*60}\n")

    initial_state = {
        "input_files": cfg["input_files"],
        "tasks": [],
        "patient_data": {},
        "lab_results": {},
        "findings": [],
        "risks": [],
        "execution_log": [],
        "warnings": [],
        "final_report": "",
    }

    print("Running graph...\n")
    result = medflow_graph.invoke(initial_state)

    # Print execution log
    print("📋 EXECUTION LOG:")
    for entry in result.get("execution_log", []):
        print(f"  {entry}")

    # Print warnings
    warnings = result.get("warnings", [])
    if warnings:
        print("\n⚠️  WARNINGS:")
        for w in warnings:
            print(f"  - {w}")

    # Print risks
    risks = result.get("risks", [])
    print(f"\n🚨 RISKS DETECTED: {len(risks)}")
    for r in risks:
        conf = r.get("confidence", 0)
        print(f"\n  [{r.get('severity', '?').upper()}] {r.get('risk', '?')} — {conf:.0%} confidence")
        print(f"    Why: {r.get('explanation', 'N/A')}")
        print(f"    Confidence reason: {r.get('confidence_reason', 'N/A')}")
        print(f"    Recommendation: {r.get('recommendation', 'N/A')}")

    # Print final report (truncated)
    report = result.get("final_report", "")
    print(f"\n📝 FINAL REPORT (first 800 chars):")
    print(report[:800])
    print("\n" + "="*60)


if __name__ == "__main__":
    sc = int(sys.argv[1]) if len(sys.argv) > 1 else 2
    run_scenario(sc)
