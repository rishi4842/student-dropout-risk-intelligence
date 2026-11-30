#!/usr/bin/env bash
# ==============================================================================
# Retention Intelligence — Unified Development Launcher
# Starts FastAPI backend (port 8000) and Next.js 14 SaaS UI (port 3000)
# ==============================================================================

set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT_DIR"

echo "=========================================================="
echo " Starting Retention Intelligence SaaS Development Platform"
echo "=========================================================="

# Trap SIGINT and SIGTERM to kill child processes cleanly
cleanup() {
    echo ""
    echo "Stopping all services..."
    if [ -n "$BACKEND_PID" ]; then
        kill "$BACKEND_PID" 2>/dev/null || true
    fi
    if [ -n "$FRONTEND_PID" ]; then
        kill "$FRONTEND_PID" 2>/dev/null || true
    fi
    exit 0
}
trap cleanup SIGINT SIGTERM EXIT

# 1. Start FastAPI Backend on port 8000
echo "--> Starting FastAPI backend on http://127.0.0.1:8000..."
./venv/bin/uvicorn backend.main:app --host 127.0.0.1 --port 8000 &
BACKEND_PID=$!

# Wait for backend health check
echo "--> Waiting for backend health check..."
until curl -s http://127.0.0.1:8000/health > /dev/null 2>&1; do
    sleep 0.5
done
echo "    FastAPI Backend is healthy at http://127.0.0.1:8000/health"

# 2. Start Next.js SaaS Frontend on port 3000
echo "--> Starting Next.js SaaS frontend on http://localhost:3000..."
(cd frontend && npm run dev) &
FRONTEND_PID=$!

echo ""
echo "=========================================================="
echo " Platform Ready!"
echo " • Next.js SaaS UI:   http://localhost:3000"
echo " • FastAPI Backend:   http://127.0.0.1:8000"
echo " • API Documentation: http://127.0.0.1:8000/docs"
echo " • Streamlit Demo:    streamlit run app/app.py (port 8501)"
echo ""
echo " Demo Credentials:"
echo "   Advisor:   advisor1 / Advisor123!"
echo "   Admin:     admin / Admin123!"
echo "   SuperAdmin: superadmin / SuperAdmin123!"
echo "=========================================================="
echo "Press [Ctrl+C] to stop all services."

# Wait for background processes
wait
