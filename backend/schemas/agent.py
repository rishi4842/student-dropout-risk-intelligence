"""Pydantic schemas for Phase 9 Controlled Agent & Action Plan System."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class ActionPlanItemSchema(BaseModel):
    item_id: int
    intervention_type_id: int
    intervention_code: str
    intervention_title: str
    category: str
    default_duration_weeks: int
    priority: str
    rationale: str
    policy_grounding: str
    status: str = "pending"
    review_note: Optional[str] = None


class PrepareActionPlanResponse(BaseModel):
    run_id: int
    action_plan_id: int
    status: str
    student_ref: str
    summary: str
    items: List[ActionPlanItemSchema]
    total_steps: int
    disclaimer: str = "AI-Generated Action Plan Draft — Mandatory Human Advisor Review Gate Required"


class AgentStepSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    step_number: int
    step_name: str
    input_summary: str
    output_summary: str
    status: str
    created_at: str


class AgentRunDetailSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    advisor_user_id: int
    status: str
    total_steps: int
    error_message: Optional[str] = None
    started_at: str
    completed_at: Optional[str] = None
    steps: List[AgentStepSchema] = []


class ReviewActionPlanItemRequest(BaseModel):
    item_id: int
    status: str = Field(..., description="Item status decision (approved or rejected)")
    note: Optional[str] = Field(None, description="Item-specific advisor note")


class ReviewActionPlanRequest(BaseModel):
    decision: str = Field(..., description="Overall decision: approved, partially_approved, or rejected")
    justification_note: str = Field(..., min_length=5, description="Mandatory advisor justification note")
    item_decisions: Optional[List[ReviewActionPlanItemRequest]] = []


class ActionPlanDetailSchema(BaseModel):
    id: int
    student_id: int
    agent_run_id: int
    created_by_user_id: int
    status: str
    summary: str
    items: List[ActionPlanItemSchema]
    review_notes: Optional[str] = None
    reviewer_user_id: Optional[int] = None
    reviewed_at: Optional[str] = None
    created_at: str
