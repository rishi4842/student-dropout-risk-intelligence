"""Outcome, Feedback Intelligence & Continuous Evaluation API Router (Phase 10).

Provides empirical intervention efficacy, advisor triage velocity, demographic subgroup
monitoring with small-group privacy suppression, and data distribution drift indicators.
"""
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.auth import get_current_user, record_audit_log
from backend.db.models import User
from backend.db.session import get_db
from backend.schemas.analytics import (
    DistributionDriftResponse,
    InterventionEfficacyResponse,
    SubgroupMonitoringResponse,
    WorkflowVelocityResponse,
)
from backend.services.analytics_service import AnalyticsService

router = APIRouter(prefix="/api/analytics", tags=["Outcome & Feedback Intelligence"])


@router.get("/outcomes", response_model=InterventionEfficacyResponse)
def get_intervention_outcomes_analytics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve intervention completion efficacy, retention association, and credit gains."""
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_ANALYTICS_OUTCOMES",
        resource_type="analytics",
    )
    result = AnalyticsService.get_intervention_efficacy(db)
    return InterventionEfficacyResponse(**result)


@router.get("/workflow", response_model=WorkflowVelocityResponse)
def get_advisor_workflow_velocity(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve advisor triage throughput, review turnaround times, and override rates."""
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_ANALYTICS_WORKFLOW",
        resource_type="analytics",
    )
    result = AnalyticsService.get_workflow_velocity(db)
    return WorkflowVelocityResponse(**result)


@router.get("/subgroups", response_model=SubgroupMonitoringResponse)
def get_subgroup_monitoring_metrics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve risk distribution and intervention coverage by program, age cohort, and financial status."""
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_ANALYTICS_SUBGROUPS",
        resource_type="analytics",
    )
    result = AnalyticsService.get_subgroup_monitoring(db)
    return SubgroupMonitoringResponse(**result)


@router.get("/drift", response_model=DistributionDriftResponse)
def get_distribution_drift_metrics(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve feature distribution drift metrics against the baseline institutional benchmark."""
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_ANALYTICS_DRIFT",
        resource_type="analytics",
    )
    result = AnalyticsService.get_distribution_drift(db)
    return DistributionDriftResponse(**result)
