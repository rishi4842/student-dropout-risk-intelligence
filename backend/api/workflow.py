"""Advisor Workflow, Human-in-the-Loop Reviews, and Intervention Tracking API Router."""
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.auth import (get_current_user, record_audit_log,
                               require_role, verify_student_access)
from backend.db.models import Intervention, Recommendation, Student, User, UserRole
from backend.db.session import get_db
from backend.schemas.workflow import (CaseNoteSchema, CreateCaseNoteRequest,
                                     CreateInterventionRequest,
                                     InterventionSchema,
                                     InterventionTypeSchema, OutcomeSchema,
                                     RecommendationSchema,
                                     RecordOutcomeRequest,
                                     ReviewDecisionRequest, ReviewSchema,
                                     TriageStudentItem)
from backend.services.intervention_service import (
    create_case_note, create_manual_intervention,
    generate_recommendations_for_student, get_advisor_triage_queue,
    get_case_notes_for_student, get_intervention_catalogue,
    record_intervention_outcome, review_recommendation)

router = APIRouter(prefix="/api", tags=["Advisor Intervention Workflow"])


@router.get("/advisor/triage-queue", response_model=List[TriageStudentItem])
def list_advisor_triage_queue(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve prioritized triage queue of at-risk students within the staff member's caseload."""
    queue = get_advisor_triage_queue(db, current_user, limit=limit)
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_TRIAGE_QUEUE",
        resource_type="caseload",
        detail={"limit": limit, "count": len(queue)},
    )
    return [TriageStudentItem(**item) for item in queue]


@router.get("/interventions/types", response_model=List[InterventionTypeSchema])
def list_intervention_types(
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve institutional catalogue of approved interventions."""
    catalogue = get_intervention_catalogue(db)
    return [
        InterventionTypeSchema(
            id=it.id,
            code=it.code,
            title=it.title,
            category=it.category,
            description=it.description,
            default_duration_weeks=it.default_duration_weeks,
        )
        for it in catalogue
    ]


@router.get("/students/{student_id}/recommendations", response_model=List[RecommendationSchema])
def get_student_recommendations(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve all recommendations (pending and reviewed) for a student, enforcing caseload isolation."""
    verify_student_access(current_user, student_id, db)
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_RECOMMENDATIONS",
        resource_type="student",
        resource_id=str(student_id),
    )

    recs = (
        db.query(Recommendation)
        .filter(Recommendation.student_id == student_id)
        .order_by(Recommendation.created_at.desc())
        .all()
    )
    results = []
    for r in recs:
        rev_schema = None
        if r.review:
            rev_schema = ReviewSchema(
                id=r.review.id,
                reviewer_user_id=r.review.reviewer_user_id,
                decision=r.review.decision,
                justification_note=r.review.justification_note,
                reviewed_at=r.review.reviewed_at,
            )
        results.append(
            RecommendationSchema(
                id=r.id,
                student_id=r.student_id,
                suggested_intervention_id=r.suggested_intervention_id,
                intervention_title=r.suggested_intervention.title if r.suggested_intervention else None,
                intervention_category=r.suggested_intervention.category if r.suggested_intervention else None,
                source=r.source,
                risk_tier=r.risk_tier,
                rationale=r.rationale,
                status=r.status,
                created_at=r.created_at,
                review=rev_schema,
            )
        )
    return results


@router.post("/students/{student_id}/generate-recommendations", response_model=List[RecommendationSchema])
def generate_recommendations(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Execute rule-based recommendation engine for student. Outputs are pending human review."""
    verify_student_access(current_user, student_id, db)

    recs = generate_recommendations_for_student(db, student_id)
    record_audit_log(
        db=db,
        user=current_user,
        action="GENERATE_RECOMMENDATIONS",
        resource_type="student",
        resource_id=str(student_id),
        detail={"generated_count": len(recs)},
    )

    results = []
    for r in recs:
        results.append(
            RecommendationSchema(
                id=r.id,
                student_id=r.student_id,
                suggested_intervention_id=r.suggested_intervention_id,
                intervention_title=r.suggested_intervention.title if r.suggested_intervention else None,
                intervention_category=r.suggested_intervention.category if r.suggested_intervention else None,
                source=r.source,
                risk_tier=r.risk_tier,
                rationale=r.rationale,
                status=r.status,
                created_at=r.created_at,
                review=None,
            )
        )
    return results


@router.post("/recommendations/{recommendation_id}/review", response_model=ReviewSchema)
def submit_recommendation_review(
    recommendation_id: int,
    payload: ReviewDecisionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Human-in-the-loop review: approve or reject a recommendation with mandatory notes."""
    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail=f"Recommendation ID {recommendation_id} not found.")

    # Enforce caseload access to the target student
    verify_student_access(current_user, rec.student_id, db)
    if current_user.role not in [UserRole.ADVISOR, UserRole.ADMIN]:
        raise HTTPException(
            status_code=403,
            detail="Access forbidden: Only Academic Advisors and Administrators can review intervention recommendations."
        )

    review = review_recommendation(
        db=db,
        recommendation_id=recommendation_id,
        reviewer_user=current_user,
        decision=payload.decision,
        justification_note=payload.justification_note,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="REVIEW_RECOMMENDATION",
        resource_type="recommendation",
        resource_id=str(recommendation_id),
        detail={"decision": review.decision, "student_id": rec.student_id},
    )

    return ReviewSchema(
        id=review.id,
        reviewer_user_id=review.reviewer_user_id,
        decision=review.decision,
        justification_note=review.justification_note,
        reviewed_at=review.reviewed_at,
    )


@router.get("/students/{student_id}/interventions", response_model=List[InterventionSchema])
def list_student_interventions(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve all assigned interventions for a student."""
    verify_student_access(current_user, student_id, db)
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_INTERVENTIONS",
        resource_type="student",
        resource_id=str(student_id),
    )

    interventions = (
        db.query(Intervention)
        .filter(Intervention.student_id == student_id)
        .order_by(Intervention.start_date.desc())
        .all()
    )

    results = []
    for inv in interventions:
        outcome_schema = None
        if inv.outcome:
            outcome_schema = OutcomeSchema(
                id=inv.outcome.id,
                intervention_id=inv.outcome.intervention_id,
                recorded_by_user_id=inv.outcome.recorded_by_user_id,
                retained_status=inv.outcome.retained_status,
                next_term_enrolled=inv.outcome.next_term_enrolled,
                next_term_approved=inv.outcome.next_term_approved,
                next_term_grade=inv.outcome.next_term_grade,
                evaluation_notes=inv.outcome.evaluation_notes,
                recorded_at=inv.outcome.recorded_at,
            )
        results.append(
            InterventionSchema(
                id=inv.id,
                student_id=inv.student_id,
                intervention_type_id=inv.intervention_type_id,
                intervention_type_title=inv.intervention_type.title if inv.intervention_type else None,
                intervention_type_category=inv.intervention_type.category if inv.intervention_type else None,
                status=inv.status,
                start_date=inv.start_date,
                completion_date=inv.completion_date,
                notes=inv.notes,
                assigned_by_user_id=inv.assigned_by_user_id,
                outcome=outcome_schema,
            )
        )
    return results


@router.post("/students/{student_id}/interventions", response_model=InterventionSchema)
def assign_manual_intervention(
    student_id: int,
    payload: CreateInterventionRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Manually assign an intervention from the catalogue."""
    verify_student_access(current_user, student_id, db)
    if current_user.role not in [UserRole.ADVISOR, UserRole.ADMIN]:
        raise HTTPException(
            status_code=403,
            detail="Access forbidden: Only Academic Advisors and Administrators can assign manual interventions."
        )

    intervention = create_manual_intervention(
        db=db,
        student_id=student_id,
        intervention_type_id=payload.intervention_type_id,
        assigned_by_user=current_user,
        notes=payload.notes,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="ASSIGN_INTERVENTION",
        resource_type="intervention",
        resource_id=str(intervention.id),
        detail={"student_id": student_id, "type_id": payload.intervention_type_id},
    )

    return InterventionSchema(
        id=intervention.id,
        student_id=intervention.student_id,
        intervention_type_id=intervention.intervention_type_id,
        intervention_type_title=intervention.intervention_type.title if intervention.intervention_type else None,
        intervention_type_category=intervention.intervention_type.category if intervention.intervention_type else None,
        status=intervention.status,
        start_date=intervention.start_date,
        completion_date=intervention.completion_date,
        notes=intervention.notes,
        assigned_by_user_id=intervention.assigned_by_user_id,
        outcome=None,
    )


@router.post("/interventions/{intervention_id}/outcome", response_model=OutcomeSchema)
def record_outcome_for_intervention(
    intervention_id: int,
    payload: RecordOutcomeRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Record effectiveness outcome for an intervention in subsequent term."""
    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail=f"Intervention ID {intervention_id} not found.")

    verify_student_access(current_user, intervention.student_id, db)
    if current_user.role not in [UserRole.ADVISOR, UserRole.ADMIN]:
        raise HTTPException(
            status_code=403,
            detail="Access forbidden: Only Academic Advisors and Administrators can record intervention outcomes."
        )

    outcome = record_intervention_outcome(
        db=db,
        intervention_id=intervention_id,
        recorded_by_user=current_user,
        retained_status=payload.retained_status,
        next_term_enrolled=payload.next_term_enrolled,
        next_term_approved=payload.next_term_approved,
        next_term_grade=payload.next_term_grade,
        evaluation_notes=payload.evaluation_notes,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="RECORD_INTERVENTION_OUTCOME",
        resource_type="outcome",
        resource_id=str(outcome.id),
        detail={"intervention_id": intervention_id, "retained_status": payload.retained_status},
    )

    return OutcomeSchema(
        id=outcome.id,
        intervention_id=outcome.intervention_id,
        recorded_by_user_id=outcome.recorded_by_user_id,
        retained_status=outcome.retained_status,
        next_term_enrolled=outcome.next_term_enrolled,
        next_term_approved=outcome.next_term_approved,
        next_term_grade=outcome.next_term_grade,
        evaluation_notes=outcome.evaluation_notes,
        recorded_at=outcome.recorded_at,
    )


@router.get("/students/{student_id}/notes", response_model=List[CaseNoteSchema])
def list_student_case_notes(
    student_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Retrieve case notes for a student. Non-counselor advisors cannot view confidential notes."""
    verify_student_access(current_user, student_id, db)
    record_audit_log(
        db=db,
        user=current_user,
        action="READ_CASE_NOTES",
        resource_type="student",
        resource_id=str(student_id),
    )

    notes = get_case_notes_for_student(db, student_id, current_user)
    return [
        CaseNoteSchema(
            id=n.id,
            student_id=n.student_id,
            author_user_id=n.author_user_id,
            author_username=n.author.username if n.author else None,
            is_confidential=n.is_confidential,
            title=n.title,
            content=n.content,
            created_at=n.created_at,
        )
        for n in notes
    ]


@router.post("/students/{student_id}/notes", response_model=CaseNoteSchema)
def add_student_case_note(
    student_id: int,
    payload: CreateCaseNoteRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
):
    """Add advisory case note. Confidential notes are restricted to counselors and administrators."""
    verify_student_access(current_user, student_id, db)

    note = create_case_note(
        db=db,
        student_id=student_id,
        author_user=current_user,
        content=payload.content,
        title=payload.title,
        is_confidential=payload.is_confidential,
    )

    record_audit_log(
        db=db,
        user=current_user,
        action="CREATE_CASE_NOTE",
        resource_type="case_note",
        resource_id=str(note.id),
        detail={"student_id": student_id, "is_confidential": payload.is_confidential},
    )

    return CaseNoteSchema(
        id=note.id,
        student_id=note.student_id,
        author_user_id=note.author_user_id,
        author_username=note.author.username if note.author else None,
        is_confidential=note.is_confidential,
        title=note.title,
        content=note.content,
        created_at=note.created_at,
    )
