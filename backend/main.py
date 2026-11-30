"""FastAPI application entry point for Student Retention Intelligence SaaS.
Modular architecture (Phase 1):
- core/     : configuration, model loader, checksum verification
- schemas/  : Pydantic v2 request/response contracts
- services/ : scoring, simulation, batch, and cohort overview logic
- api/      : modular FastAPI route handlers
"""
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from contextlib import asynccontextmanager

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from backend.api import (agent_router, ai_router, analytics_router, auth_router, batch_router, governance_router,
                         health_router, imports_router, knowledge_router,
                         predict_router, simulate_router, students_router,
                         workflow_router)
from backend.core import (CORS_ORIGINS, ENVIRONMENT, HOST, PORT, artifacts,
                          dataset_df, verify_model_checksums)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify model integrity and ensure demo staff and caseload assignments upon startup."""
    is_valid = verify_model_checksums()
    if is_valid:
        print("✓ All model checksums verified against models/checksums.sha256")
    else:
        raise RuntimeError("CRITICAL SECURITY ERROR: One or more model files failed SHA-256 integrity verification.")

    # Ensure demo staff accounts and advisor1 caseload (DEMO-TEST-0001 through DEMO-TEST-0025) exist
    try:
        from backend.db.session import SessionLocal
        from backend.db.seed import ensure_demo_staff_and_caseload
        db = SessionLocal()
        try:
            ensure_demo_staff_and_caseload(db)
            print("✓ Verified demo staff accounts and caseload assignments (advisor1 -> students 1-25)")
        finally:
            db.close()
    except Exception as exc:
        print(f"Warning: Caseload verification on startup encountered non-fatal error: {exc}")

    yield


app = FastAPI(
    title="Student Retention Intelligence API",
    description="Production-grade AI Early-Warning, TreeSHAP Explainability, and Intervention Simulation Engine",
    version="2.1.0",
    lifespan=lifespan
)


@app.get("/health", tags=["System"])
def root_health():
    """Top-level health check for load balancer and infrastructure probes."""
    return {"status": "ok", "version": "2.1.0", "integrity_verified": verify_model_checksums()}


@app.exception_handler(Exception)
async def unhandled_exception_handler(request: Request, exc: Exception):
    """Sanitize all unhandled exceptions to prevent stack trace or internal detail leakage."""
    import logging
    logging.getLogger("uvicorn.error").error(f"Unhandled error on {request.url.path}: {exc}", exc_info=True)
    return JSONResponse(
        status_code=500,
        content={"detail": "Internal server error. Incident logged for institutional review."}
    )

# CORS middleware for Next.js frontend
app.add_middleware(
    CORSMiddleware,
    allow_origins=CORS_ORIGINS,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# Register modular routers
app.include_router(health_router)
app.include_router(auth_router)
app.include_router(students_router)
app.include_router(predict_router)
app.include_router(simulate_router)
app.include_router(batch_router)
app.include_router(governance_router)
app.include_router(workflow_router)
app.include_router(imports_router)
app.include_router(knowledge_router)
app.include_router(ai_router)
app.include_router(agent_router)
app.include_router(analytics_router)


if __name__ == "__main__":
    import uvicorn
    is_dev = ENVIRONMENT == "development"
    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=is_dev)
