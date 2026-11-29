"""Pydantic schemas for prediction and simulation."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class PredictRequest(BaseModel):
    tag: str = Field(default="early", description="Model scope: 'early' or 'full'")
    values: Dict[str, Any] = Field(..., description="Feature values dictionary")


class ShapContributionItem(BaseModel):
    feature: str
    display: str
    impact: float
    direction: str


class PredictResponse(BaseModel):
    risk: float
    tier: str
    raw_p: float
    threshold: float
    is_flagged: bool
    risk_gap_pp: float
    probs: Dict[str, float]
    contributions: List[Dict[str, Any]]
    talking_points: List[str]
    suggested_action: str
    review_window: str
    model_version: str


class SimulateRequest(BaseModel):
    tag: str = Field(default="early", description="Model scope: 'early' or 'full'")
    baseline_values: Dict[str, Any]
    tutoring_boost: int = Field(default=1, ge=0)
    grant_relief: bool = Field(default=True)
    grade_boost: float = Field(default=1.0, ge=0.0)


class SimulateResponse(BaseModel):
    baseline_risk: float
    baseline_tier: str
    simulated_risk: float
    simulated_tier: str
    risk_diff: float
    validated_values: Dict[str, Any]


class RandomStudentResponse(BaseModel):
    values: Dict[str, Any]
    outcome: Optional[str] = None
