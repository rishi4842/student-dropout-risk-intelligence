"""Controlled Multi-Step Agent & Action Plan API Router (Phase 9).

Endpoints for automated decision-support action plan generation and the authorized
human advisor review gate. All agent plans terminate at the advisor review gate.
"""
import json
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.auth import get_current_user, record_audit_log, verify_student_access
from backend.db.models import ActionPlan, AgentRun, Student, User
from backend.db.session import get_db
from backend.schemas.agent import (
    ActionPlanDetailSchema,
    ActionPlanItemSchema,
    AgentRunDetailSchema,
    AgentStepSchema,
    PrepareActionPlanResponse,
    ReviewActionPlanRequest,
)
from backend.services.agent_orchestrator import ControlledAgentOrchestrator

router = APIRouter(prefix="/api", tags=["Controlled Agent & Action Plans"])


@router.post("/students/{student_id}/agent/prepare-plan", response_model=PrepareActionPlanResponse)
def prepare_student_action_plan(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute the fixed 8-step agent pipeline to draft a personalized Action Plan for advisor review."""
    result = ControlledAgentOrchestrator.prepare_action_plan(
        student_id=student_id,
        advisor=current_user,
        db=db,
    )
    return PrepareActionPlanResponse(**result)


@router.get("/students/{student_id}/agent/action-plans", response_model=List[ActionPlanDetailSchema])
def list_student_action_plans(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List all action plans generated for this student."""
    verify_student_access(current_user, student_id, db)

    plans = (
        db.query(ActionPlan)
        .filter(ActionPlan.student_id == student_id)
        .order_by(ActionPlan.id.desc())
        .all()
    )

    out = []
    for p in plans:
        try:
            items_raw = json.loads(p.items_json)
        except Exception:
            items_raw = []
        out.append(
            ActionPlanDetailSchema(
                id=p.id,
                student_id=p.student_id,
                agent_run_id=p.agent_run_id,
                created_by_user_id=p.created_by_user_id,
                status=p.status,
                summary=p.summary,
                items=[ActionPlanItemSchema(**it) for it in items_raw],
                review_notes=p.review_notes,
                reviewer_user_id=p.reviewer_user_id,
                reviewed_at=p.reviewed_at.isoformat() if p.reviewed_at else None,
                created_at=p.created_at.isoformat() if p.created_at else "",
            )
        )
    return out


@router.get("/action-plans/{plan_id}", response_model=ActionPlanDetailSchema)
def get_action_plan_detail(
    plan_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve detailed action plan contents and review status."""
    plan = db.query(ActionPlan).filter(ActionPlan.id == plan_id).first()
    if not plan:
        raise HTTPException(status_code=404, detail=f"ActionPlan #{plan_id} not found.")

    verify_student_access(current_user, plan.student_id, db)

    try:
        items_raw = json.loads(plan.items_json)
    except Exception:
        items_raw = []

    return ActionPlanDetailSchema(
        id=plan.id,
        student_id=plan.student_id,
        agent_run_id=plan.agent_run_id,
        created_by_user_id=plan.created_by_user_id,
        status=plan.status,
        summary=plan.summary,
        items=[ActionPlanItemSchema(**it) for it in items_raw],
        review_notes=plan.review_notes,
        reviewer_user_id=plan.reviewer_user_id,
        reviewed_at=plan.reviewed_at.isoformat() if plan.reviewed_at else None,
        created_at=plan.created_at.isoformat() if plan.created_at else "",
    )


@router.get("/agent/runs/{run_id}", response_model=AgentRunDetailSchema)
def get_agent_run_trace(
    run_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve complete 8-step execution trace of an agent run."""
    run = db.query(AgentRun).filter(AgentRun.id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail=f"AgentRun #{run_id} not found.")

    verify_student_access(current_user, run.student_id, db)

    return AgentRunDetailSchema(
        id=run.id,
        student_id=run.student_id,
        advisor_user_id=run.advisor_user_id,
        status=run.status,
        total_steps=run.total_steps,
        error_message=run.error_message,
        started_at=run.started_at.isoformat() if run.started_at else "",
        completed_at=run.completed_at.isoformat() if run.completed_at else None,
        steps=[
            AgentStepSchema(
                id=s.id,
                step_number=s.step_number,
                step_name=s.step_name,
                input_summary=s.input_summary,
                output_summary=s.output_summary,
                status=s.status,
                created_at=s.created_at.isoformat() if s.created_at else "",
            )
            for s in run.steps
        ],
    )


@router.post("/action-plans/{plan_id}/review")
def review_action_plan_endpoint(
    plan_id: int,
    req: ReviewActionPlanRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Advisor review gate: approves, partially approves, or rejects proposed action plan items."""
    item_decisions = [d.dict() for d in req.item_decisions] if req.item_decisions else []
    return ControlledAgentOrchestrator.review_action_plan(
        plan_id=plan_id,
        decision=req.decision,
        justification_note=req.justification_note,
        item_decisions=item_decisions,
        reviewer=current_user,
        db=db,
    )
