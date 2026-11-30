"""Pydantic schemas for Phase 8 GenAI Advisor Assistant endpoints."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class AISummaryRequest(BaseModel):
    focus_area: Optional[str] = Field(None, description="Optional focus area (e.g. academic, financial)")


class AIDraftMessageRequest(BaseModel):
    channel: Optional[str] = Field("email", description="Delivery channel (email, portal, sms)")
    tone: Optional[str] = Field("supportive", description="Tone of outreach draft")


class AIExplainInterventionRequest(BaseModel):
    intervention_title: str = Field(..., description="Title of the intervention to explain")


class AIAskRequest(BaseModel):
    question: str = Field(..., min_length=3, max_length=500, description="Advisor question regarding student case or policy")


class AIGenerationResponse(BaseModel):
    run_id: int
    task_type: str
    output: str
    is_fallback: bool
    validation_passed: bool
    latency_ms: int
    policy_citations_count: int
    disclaimer: str = "AI-Generated Diagnostic Draft — Human Advisor Review Required"


class LLMRunSchema(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    student_id: int
    user_id: int
    task_type: str
    prompt_hash: str
    prompt_template: str
    output_text: str
    validation_passed: bool
    validation_notes: Optional[str] = None
    is_fallback: bool
    latency_ms: int
    created_at: str
