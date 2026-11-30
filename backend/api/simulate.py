"""What-If intervention simulation router."""
from fastapi import APIRouter

from backend.schemas.predict import SimulateRequest, SimulateResponse
from backend.services.simulation_service import simulate_student_intervention

router = APIRouter(prefix="/api", tags=["Simulation"])


@router.post("/simulate", response_model=SimulateResponse)
def simulate_intervention(req: SimulateRequest):
    return simulate_student_intervention(
        tag=req.tag,
        baseline_values=req.baseline_values,
        tutoring_boost=req.tutoring_boost,
        grant_relief=req.grant_relief,
        grade_boost=req.grade_boost
    )
