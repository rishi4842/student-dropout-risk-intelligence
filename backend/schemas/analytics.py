"""Pydantic schemas for Phase 10 Outcome & Feedback Intelligence."""
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, Field


class InterventionEfficacyItem(BaseModel):
    intervention_type_id: int
    code: str
    title: str
    category: str
    sample_size: int
    is_suppressed: bool
    retention_rate: Optional[float] = None
    avg_next_term_approved: Optional[float] = None
    avg_next_term_grade: Optional[float] = None
    suppression_note: Optional[str] = None
    association_statement: Optional[str] = None


class InterventionEfficacyResponse(BaseModel):
    total_outcomes_recorded: int
    minimum_privacy_threshold: int
    efficacy_by_intervention: List[InterventionEfficacyItem]
    governance_caveat: str


class WorkflowVelocityResponse(BaseModel):
    recommendations: Dict[str, Any]
    action_plans: Dict[str, Any]
    velocity: Dict[str, Any]


class SubgroupItem(BaseModel):
    category: str
    group_name: str
    sample_size: int
    is_suppressed: bool
    high_risk_flag_rate: Optional[float] = None
    intervention_coverage_rate: Optional[float] = None


class SubgroupMonitoringResponse(BaseModel):
    total_students_monitored: int
    privacy_threshold: int
    programs: List[SubgroupItem]
    age_cohorts: List[SubgroupItem]
    financial_cohorts: List[SubgroupItem]


class FeatureDriftItem(BaseModel):
    feature: str
    baseline_mean: float
    active_mean: float
    z_drift: float


class DistributionDriftResponse(BaseModel):
    overall_status: str
    max_z_drift: float
    cohort_sample_size: int
    evaluated_at: str
    drift_indicators: List[FeatureDriftItem]
    retraining_policy: str
