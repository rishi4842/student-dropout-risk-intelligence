"""GenAI Advisor Assistant API Router (Phase 8).

Provides decision-support diagnostic briefs, outreach drafts, intervention explanations,
and grounded case Q&A. All outputs are strictly human-in-the-loop advisory drafts.
"""
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.orm import Session

from backend.core.auth import get_current_user, record_audit_log, verify_student_access
from backend.db.models import LLMRun, Student, User
from backend.db.session import get_db
from backend.schemas.ai import (
    AIDraftMessageRequest,
    AIExplainInterventionRequest,
    AIAskRequest,
    AIGenerationResponse,
    AISummaryRequest,
    LLMRunSchema,
)
from backend.services.ai_advisor_service import (
    PromptSanitizer,
    llm_adapter,
)

router = APIRouter(prefix="/api/students/{student_id}/ai", tags=["GenAI Advisor Assistant"])


@router.post("/summary", response_model=AIGenerationResponse)
def generate_student_case_summary(
    student_id: int,
    req: Optional[AISummaryRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate a plain-language diagnostic case summary grounded in SHAP drivers & policies."""
    student = verify_student_access(current_user, student_id, db)
    context = PromptSanitizer.build_sanitized_context(student, db)

    result = llm_adapter.execute_task(
        task_type="summary",
        context=context,
        student_id=student.id,
        user=current_user,
        db=db,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="GENERATE_AI_SUMMARY",
        resource_type="student",
        resource_id=str(student.id),
        detail={"run_id": result["run_id"], "is_fallback": result["is_fallback"]},
    )

    return AIGenerationResponse(**result)


@router.post("/draft-message", response_model=AIGenerationResponse)
def generate_advisor_outreach_message(
    student_id: int,
    req: Optional[AIDraftMessageRequest] = None,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Generate an empathetic, non-accusatory outreach email draft for advisor review."""
    student = verify_student_access(current_user, student_id, db)
    context = PromptSanitizer.build_sanitized_context(student, db)

    result = llm_adapter.execute_task(
        task_type="draft_message",
        context=context,
        student_id=student.id,
        user=current_user,
        db=db,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="GENERATE_AI_OUTREACH_DRAFT",
        resource_type="student",
        resource_id=str(student.id),
        detail={"run_id": result["run_id"], "is_fallback": result["is_fallback"]},
    )

    return AIGenerationResponse(**result)


@router.post("/explain-intervention", response_model=AIGenerationResponse)
def explain_intervention_for_student(
    student_id: int,
    req: AIExplainInterventionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Explain why a specific intervention is recommended for this student based on SHAP risk drivers."""
    student = verify_student_access(current_user, student_id, db)
    context = PromptSanitizer.build_sanitized_context(student, db)

    result = llm_adapter.execute_task(
        task_type="explain_intervention",
        context=context,
        student_id=student.id,
        user=current_user,
        db=db,
        intervention_title=req.intervention_title,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="GENERATE_AI_INTERVENTION_EXPLANATION",
        resource_type="student",
        resource_id=str(student.id),
        detail={"run_id": result["run_id"], "intervention": req.intervention_title},
    )

    return AIGenerationResponse(**result)


@router.post("/ask", response_model=AIGenerationResponse)
def ask_student_case_question(
    student_id: int,
    req: AIAskRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Answer natural language advisor queries constrained strictly to student context and policies."""
    student = verify_student_access(current_user, student_id, db)
    context = PromptSanitizer.build_sanitized_context(student, db)

    result = llm_adapter.execute_task(
        task_type="ask",
        context=context,
        student_id=student.id,
        user=current_user,
        db=db,
        question=req.question,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="QUERY_AI_ADVISOR",
        resource_type="student",
        resource_id=str(student.id),
        detail={"run_id": result["run_id"], "question_preview": req.question[:60]},
    )

    return AIGenerationResponse(**result)


@router.get("/runs", response_model=List[LLMRunSchema])
def list_student_llm_runs(
    student_id: int,
    limit: int = Query(20, ge=1, le=100),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """List recent GenAI LLM execution audit records for this student."""
    student = verify_student_access(current_user, student_id, db)

    runs = (
        db.query(LLMRun)
        .filter(LLMRun.student_id == student.id)
        .order_by(LLMRun.id.desc())
        .limit(limit)
        .all()
    )

    return [
        LLMRunSchema(
            id=r.id,
            student_id=r.student_id,
            user_id=r.user_id,
            task_type=r.task_type,
            prompt_hash=r.prompt_hash,
            prompt_template=r.prompt_template,
            output_text=r.output_text,
            validation_passed=r.validation_passed,
            validation_notes=r.validation_notes,
            is_fallback=r.is_fallback,
            latency_ms=r.latency_ms,
            created_at=r.created_at.isoformat() if r.created_at else "",
        )
        for r in runs
    ]
