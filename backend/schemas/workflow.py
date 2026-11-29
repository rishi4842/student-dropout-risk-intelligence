"""Pydantic schemas for Phase 4 Advisor Intervention Workflow."""
import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class InterventionTypeSchema(BaseModel):
    id: int
    code: str
    title: str
    category: str
    description: Optional[str] = None
    default_duration_weeks: int


class ReviewSchema(BaseModel):
    id: int
    reviewer_user_id: int
    decision: str
    justification_note: str
    reviewed_at: datetime.datetime


class OutcomeSchema(BaseModel):
    id: int
    intervention_id: int
    recorded_by_user_id: int
    retained_status: str
    next_term_enrolled: int
    next_term_approved: int
    next_term_grade: float
    evaluation_notes: Optional[str] = None
    recorded_at: datetime.datetime


class InterventionSchema(BaseModel):
    id: int
    student_id: int
    intervention_type_id: int
    intervention_type_title: Optional[str] = None
    intervention_type_category: Optional[str] = None
    status: str
    start_date: datetime.datetime
    completion_date: Optional[datetime.datetime] = None
    notes: Optional[str] = None
    assigned_by_user_id: int
    outcome: Optional[OutcomeSchema] = None


class RecommendationSchema(BaseModel):
    id: int
    student_id: int
    suggested_intervention_id: int
    intervention_title: Optional[str] = None
    intervention_category: Optional[str] = None
    source: str
    risk_tier: str
    rationale: str
    status: str
    created_at: datetime.datetime
    review: Optional[ReviewSchema] = None


class ReviewDecisionRequest(BaseModel):
    decision: str = Field(..., description="'approved' or 'rejected'")
    justification_note: str = Field(..., min_length=5, description="Mandatory justification note from advisor")


class CreateInterventionRequest(BaseModel):
    intervention_type_id: int
    notes: Optional[str] = None


class RecordOutcomeRequest(BaseModel):
    retained_status: str = Field(..., description="'retained', 'dropped_out', or 'graduated'")
    next_term_enrolled: int = Field(default=0, ge=0)
    next_term_approved: int = Field(default=0, ge=0)
    next_term_grade: float = Field(default=0.0, ge=0.0, le=20.0)
    evaluation_notes: Optional[str] = None


class CreateCaseNoteRequest(BaseModel):
    content: str = Field(..., min_length=3)
    title: Optional[str] = None
    is_confidential: bool = Field(default=False, description="Confidential counselor-only note")


class CaseNoteSchema(BaseModel):
    id: int
    student_id: int
    author_user_id: int
    author_username: Optional[str] = None
    is_confidential: bool
    title: Optional[str] = None
    content: str
    created_at: datetime.datetime


class TriageStudentItem(BaseModel):
    student_id: int
    student_ref: str
    course: str
    age: int
    risk: float
    tier: str
    pending_recommendations_count: int
    active_interventions_count: int
