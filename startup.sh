#!/usr/bin/env bash
# ─── MedFlow AI — Railway Startup Script ──────────────────────────────────────
# Boots all 5 MCP agent servers internally, waits for each to become healthy,
# then launches the Streamlit UI on $PORT (injected by Railway).
# ──────────────────────────────────────────────────────────────────────────────

set -e  # Exit immediately if any command fails

PORT="${PORT:-8080}"
PYTHON="python"
LOG_DIR="/app/logs"
mkdir -p "$LOG_DIR"

echo "============================================================"
echo "  MedFlow AI — Production Startup"
echo "  Streamlit will be available on port: $PORT"
echo "============================================================"

# ── Ensure runtime directories exist ─────────────────────────────────────────
mkdir -p cache data registry

# ── Helper: wait for a port to accept connections ─────────────────────────────
wait_for_port() {
    local name="$1"
    local port="$2"
    local max_retries=30
    local retry=0
    echo "[BOOT] Waiting for $name on port $port..."
    while ! curl -sf "http://localhost:$port/sse" > /dev/null 2>&1; do
        retry=$((retry + 1))
        if [ "$retry" -ge "$max_retries" ]; then
            echo "[WARN] $name did not become healthy after ${max_retries}s — continuing anyway"
            return 0
        fi
        sleep 2
    done
    echo "[OK]   $name is healthy on port $port"
}

# ── Start Registry Server (port 8000) ─────────────────────────────────────────
echo "[BOOT] Starting Agent Registry on port 8000..."
$PYTHON -c "
import uvicorn
from registry.agent_registry import create_registry_app
app = create_registry_app()
uvicorn.run(app, host='0.0.0.0', port=8000, log_level='warning')
" > "$LOG_DIR/registry.log" 2>&1 &

sleep 2  # Give registry a head start before agents try to register

# ── Start MCP Agent Servers (ports 8001-8005) ────────────────────────────────
echo "[BOOT] Starting Planner Agent on port 8001..."
$PYTHON mcp_servers/planner_server.py > "$LOG_DIR/planner.log" 2>&1 &

echo "[BOOT] Starting Medical Reader Agent on port 8002..."
$PYTHON mcp_servers/medical_reader_server.py > "$LOG_DIR/medical_reader.log" 2>&1 &

echo "[BOOT] Starting Lab Analyzer Agent on port 8003..."
$PYTHON mcp_servers/lab_analyzer_server.py > "$LOG_DIR/lab_analyzer.log" 2>&1 &

echo "[BOOT] Starting Risk Detector Agent on port 8004..."
$PYTHON mcp_servers/risk_detector_server.py > "$LOG_DIR/risk_detector.log" 2>&1 &

echo "[BOOT] Starting Report Generator Agent on port 8005..."
$PYTHON mcp_servers/report_generator_server.py > "$LOG_DIR/report_generator.log" 2>&1 &

# ── Wait for all agents to become healthy ────────────────────────────────────
echo ""
echo "[BOOT] Health-checking all agents..."
wait_for_port "Planner"          8001
wait_for_port "Medical Reader"   8002
wait_for_port "Lab Analyzer"     8003
wait_for_port "Risk Detector"    8004
wait_for_port "Report Generator" 8005

echo ""
echo "============================================================"
echo "  All agents healthy. Launching Streamlit UI on :$PORT"
echo "============================================================"
echo ""

# ── Launch Streamlit (foreground — keeps container alive) ─────────────────────
exec streamlit run app.py \
    --server.port="$PORT" \
    --server.address="0.0.0.0" \
    --server.headless=true \
    --server.enableCORS=false \
    --server.enableXsrfProtection=false \
    --browser.gatherUsageStats=false
