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

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from backend.api import (auth_router, batch_router, governance_router,
                         health_router, predict_router, simulate_router,
                         students_router, workflow_router)
from backend.core import (CORS_ORIGINS, ENVIRONMENT, HOST, PORT, artifacts,
                          dataset_df, verify_model_checksums)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Verify model integrity upon startup."""
    is_valid = verify_model_checksums()
    if is_valid:
        print("✓ All model checksums verified against models/checksums.sha256")
    else:
        print("⚠ WARNING: One or more model files did not match their official SHA-256 checksum!")
    yield


app = FastAPI(
    title="Student Retention Intelligence API",
    description="Production-grade AI Early-Warning, TreeSHAP Explainability, and Intervention Simulation Engine",
    version="2.1.0",
    lifespan=lifespan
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


if __name__ == "__main__":
    import uvicorn
    is_dev = ENVIRONMENT == "development"
    uvicorn.run("backend.main:app", host=HOST, port=PORT, reload=is_dev)
