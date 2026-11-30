#!/usr/bin/env bash
set -e

echo "=========================================================="
echo " Starting Retention Intelligence SaaS — Production Mode"
echo "=========================================================="

PORT="${PORT:-3000}"
BACKEND_INTERNAL_PORT="${BACKEND_PORT:-8000}"
export BACKEND_INTERNAL_URL="http://127.0.0.1:${BACKEND_INTERNAL_PORT}"
export ENVIRONMENT="production"

# Step 1: Verify model checksums
echo "--> Verifying ML model artifact integrity..."
if [ -f "models/checksums.sha256" ]; then
    sha256sum -c models/checksums.sha256
    echo "✓ All model artifacts verified successfully."
else
    echo "Warning: models/checksums.sha256 not found. Skipping hash check."
fi

# Step 2: Database setup and seeding
echo "--> Initializing database and verifying caseload..."
mkdir -p data
python -c "
from backend.db.session import engine, Base
from backend.db.seed import ensure_demo_staff_and_caseload, seed_database
Base.metadata.create_all(bind=engine)
from backend.db.session import SessionLocal
db = SessionLocal()
try:
    ensure_demo_staff_and_caseload(db)
finally:
    db.close()
"
echo "✓ Database initialized and demo staff accounts ready."

# Step 3: Start FastAPI backend in background
echo "--> Starting FastAPI backend on http://127.0.0.1:${BACKEND_INTERNAL_PORT}..."
uvicorn backend.main:app --host 127.0.0.1 --port ${BACKEND_INTERNAL_PORT} --workers 2 &
BACKEND_PID=$!

# Step 4: Health check loop for backend
echo "--> Awaiting backend readiness..."
MAX_RETRIES=30
RETRY_COUNT=0
until curl -s "http://127.0.0.1:${BACKEND_INTERNAL_PORT}/health" > /dev/null 2>&1; do
    RETRY_COUNT=$((RETRY_COUNT + 1))
    if [ $RETRY_COUNT -ge $MAX_RETRIES ]; then
        echo "Error: Backend failed to become healthy within 30 seconds."
        kill -9 $BACKEND_PID 2>/dev/null || true
        exit 1
    fi
    sleep 1
done
echo "✓ Backend is healthy at http://127.0.0.1:${BACKEND_INTERNAL_PORT}/health"

# Graceful shutdown handler
cleanup() {
    echo "Shutting down production services..."
    kill -TERM $BACKEND_PID 2>/dev/null || true
    wait $BACKEND_PID 2>/dev/null || true
    exit 0
}
trap cleanup SIGINT SIGTERM

# Step 5: Start Next.js frontend in foreground on public PORT
echo "--> Starting Next.js SaaS UI on 0.0.0.0:${PORT}..."
cd frontend
export PORT="${PORT}"
exec npm start -- -H 0.0.0.0 -p "${PORT}"
