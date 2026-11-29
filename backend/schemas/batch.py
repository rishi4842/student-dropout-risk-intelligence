"""Pydantic schemas for batch triage."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class BatchStudentItem(BaseModel):
    id: int
    risk: float
    tier: str
    flagged: bool
    course: str
    age: int
    tuition_paid: bool
    approved_sem1: int
    enrolled_sem1: int
    grade_sem1: float
    actual_outcome: Optional[str] = None


class BatchScoreResponse(BaseModel):
    total_students: int
    flagged_count: int
    flagged_rate: float
    high_risk_count: int
    medium_risk_count: int
    low_risk_count: int
    average_risk: float
    students: List[BatchStudentItem]
