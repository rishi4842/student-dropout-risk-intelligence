"""Pydantic schemas for governance and cohort overview."""
from typing import Any, Dict, List
from pydantic import BaseModel


class DistributionBin(BaseModel):
    bucket: str
    count: int
    zone: str


class PriorityStudentItem(BaseModel):
    id: int
    course: str
    age: int
    enrolled: int
    approved: int
    grade: float
    tuition: bool
    debt: bool
    risk: float
    tier: str
    actual_outcome: str
    values: Dict[str, Any]


class OverviewResponse(BaseModel):
    tag: str
    n_test: int
    threshold: float
    high_tier_cutoff: float
    roc_auc: float
    recall: float
    precision: float
    flagged_share: float
    cost_reduction_nobody: str
    cost_reduction_all: str
    tier_counts: Dict[str, int]
    risk_distribution: List[DistributionBin]
    priority_students: List[PriorityStudentItem]
