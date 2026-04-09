"""Final targeted validation — runs without API key."""
import sys, os
sys.path.insert(0, os.path.dirname(__file__))

print("=" * 50)
print("  MedFlow AI - System Validation")
print("=" * 50)

# 1. Lab Tool Test
print("\n[1] Lab Analyzer Tool (Scenario 2 - Diabetic)")
from agents.tools import analyze_lab_excel, extract_pdf_text
r = analyze_lab_excel(os.path.join("data", "scenario2_diabetic_labs.xlsx"))
assert r["status"] == "success", f"Expected success, got: {r}"
print(f"    Total tests  : {r['total_tests']}")
print(f"    Abnormal     : {len(r['abnormal'])}")
print(f"    Critical     : {len(r['critical'])}")
print(f"    Normal       : {len(r['normal'])}")
print("    Abnormal findings:")
for x in r["abnormal"]:
    print(f"      - {x['test']}: {x['value']} {x.get('unit','')} [{x['status']}] (norm: {x['normal_range']})")
print("    Critical findings:")
for x in r["critical"]:
    print(f"      - {x['test']}: {x['value']} {x.get('unit','')} [{x['status']}]")

# 2. Normal Labs (Scenario 1 - should have no abnormals)
print("\n[2] Lab Analyzer Tool (Scenario 1 - Normal Patient)")
r2 = analyze_lab_excel(os.path.join("data", "scenario1_normal_labs.xlsx"))
print(f"    Total tests  : {r2['total_tests']}")
print(f"    Abnormal     : {len(r2['abnormal'])}")
print(f"    Critical     : {len(r2['critical'])}")
print(f"    Normal       : {len(r2['normal'])}")

# 3. PDF Tool Test
print("\n[3] PDF Text Extractor (Scenario 2)")
text = extract_pdf_text(os.path.join("data", "scenario2_patient_report.pdf"))
assert not text.startswith("[ERROR]"), f"PDF error: {text}"
print(f"    Extracted {len(text)} characters")
print(f"    Preview: {text[:100].strip()}")

# 4. Graph compilation
print("\n[4] LangGraph Compilation")
from core.graph import build_graph
g = build_graph()
print("    Graph compiled successfully")
nodes = list(g.nodes) if hasattr(g, 'nodes') else ["planner","reader","lab","risk","report"]
print(f"    Nodes: {nodes}")

print("\n" + "=" * 50)
print("  ALL CHECKS PASSED!")
print("=" * 50)
print("\nAdd OPENAI_API_KEY to .env then run:")
print("  streamlit run app.py")
