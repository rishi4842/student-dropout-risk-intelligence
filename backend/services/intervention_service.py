"""Rule-based recommendation engine, human-in-the-loop review workflow, and intervention tracking service."""
import datetime
from typing import Any, Dict, List, Optional
from fastapi import HTTPException
from sqlalchemy import select
from sqlalchemy.orm import Session

from backend.db.models import (
    CaseNote,
    FinancialStatus,
    Intervention,
    InterventionType,
    Outcome,
    Recommendation,
    Review,
    RiskPrediction,
    Student,
    StudentAdvisorAssignment,
    StudentCounselorReferral,
    TermRecord,
    User,
    UserRole,
)
from src.domain import COURSE_MAP, map_label

STANDARD_INTERVENTIONS = [
    {
        "code": "TUTORING_PEER",
        "title": "Peer Academic Tutoring",
        "category": "academic",
        "description": "Weekly peer-led tutoring sessions for foundational courses.",
        "default_duration_weeks": 6,
    },
    {
        "code": "TUTORING_FACULTY",
        "title": "Faculty Course Remediation",
        "category": "academic",
        "description": "Direct academic remediation sessions with course faculty and lab instructors.",
        "default_duration_weeks": 8,
    },
    {
        "code": "EMERGENCY_GRANT",
        "title": "Emergency Retention Financial Grant",
        "category": "financial",
        "description": "One-time institutional relief grant to cover immediate tuition or basic needs arrears.",
        "default_duration_weeks": 2,
    },
    {
        "code": "INSTALLMENT_PLAN",
        "title": "Tuition Payment Installment Plan",
        "category": "financial",
        "description": "Structured multi-month repayment agreement allowing student to remain enrolled.",
        "default_duration_weeks": 12,
    },
    {
        "code": "SCHEDULE_FLEX",
        "title": "Course Scheduling & Evening Adjustment",
        "category": "administrative",
        "description": "Schedule restructuring for working or mature students to prevent attendance conflicts.",
        "default_duration_weeks": 4,
    },
    {
        "code": "ACADEMIC_SKILLS",
        "title": "Study Skills & Exam Readiness Workshop",
        "category": "academic",
        "description": "Targeted workshops on time management, test anxiety reduction, and academic self-efficacy.",
        "default_duration_weeks": 4,
    },
    {
        "code": "COUNSELING_WELLBEING",
        "title": "Student Wellbeing & Stress Consultation",
        "category": "wellbeing",
        "description": "Confidential psychosocial evaluation and resilience coaching with institutional counselors.",
        "default_duration_weeks": 6,
    },
]


def seed_default_intervention_types(db: Session) -> None:
    """Ensure institutional intervention catalogue is populated."""
    for item in STANDARD_INTERVENTIONS:
        existing = db.query(InterventionType).filter(InterventionType.code == item["code"]).first()
        if not existing:
            db.add(InterventionType(**item))
    db.commit()


def get_intervention_catalogue(db: Session) -> List[InterventionType]:
    """Retrieve full approved intervention catalogue."""
    seed_default_intervention_types(db)
    return db.query(InterventionType).order_by(InterventionType.category, InterventionType.title).all()


def get_intervention_type_by_code(db: Session, code: str) -> InterventionType:
    seed_default_intervention_types(db)
    it = db.query(InterventionType).filter(InterventionType.code == code).first()
    if not it:
        raise HTTPException(status_code=404, detail=f"Intervention type '{code}' not found.")
    return it


def generate_recommendations_for_student(db: Session, student_id: int) -> List[Recommendation]:
    """Deterministic, rule-based recommendation engine mapping student state and risk drivers

    to proposed institutional interventions. All outputs are marked 'pending' for human advisor review.
    """
    seed_default_intervention_types(db)

    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student ID {student_id} not found.")

    # Fetch latest prediction
    latest_pred = (
        db.query(RiskPrediction)
        .filter(RiskPrediction.student_id == student_id)
        .order_by(RiskPrediction.id.desc())
        .first()
    )
    tier = latest_pred.tier if latest_pred else "Unknown"

    # Fetch existing pending recommendations
    existing_pending_codes = {
        r.suggested_intervention.code
        for r in db.query(Recommendation)
        .filter(Recommendation.student_id == student_id, Recommendation.status == "pending")
        .all()
    }

    # Extract student indicators
    term1 = next((t for t in student.terms if t.semester == 1), None)
    financial = student.financials[-1] if student.financials else None
    bg = student.background

    proposals: List[Dict[str, str]] = []

    # Rule 1: Financial Need (Debtor or Tuition Fees Unpaid)
    if financial:
        if financial.debtor == 1 or financial.tuition_fees_up_to_date == 0:
            if tier == "High":
                proposals.append({
                    "code": "EMERGENCY_GRANT",
                    "rationale": f"High risk with acute tuition arrears (Debtor={financial.debtor}, FeesUpToDate={financial.tuition_fees_up_to_date}). Emergency institutional grant recommended."
                })
            else:
                proposals.append({
                    "code": "INSTALLMENT_PLAN",
                    "rationale": f"Unpaid tuition obligations detected (Debtor={financial.debtor}, FeesUpToDate={financial.tuition_fees_up_to_date}). Structured repayment plan recommended."
                })

    # Rule 2: Academic Progress / Unit Failure
    if term1 and term1.enrolled > 0:
        approval_rate = term1.approved / term1.enrolled
        if approval_rate < 0.5 or term1.approved <= 1:
            proposals.append({
                "code": "TUTORING_FACULTY",
                "rationale": f"Severe academic failure in Sem 1: approved {term1.approved}/{term1.enrolled} units (Grade: {term1.grade:.1f}/20). Intensive faculty remediation recommended."
            })
        elif approval_rate < 0.8 or term1.grade < 11.5:
            proposals.append({
                "code": "TUTORING_PEER",
                "rationale": f"Moderate academic risk in Sem 1: approved {term1.approved}/{term1.enrolled} units (Grade: {term1.grade:.1f}/20). Peer tutoring recommended."
            })

    # Rule 3: Exam Avoidance / High Without Evaluations
    if term1 and (term1.without_evaluations >= 2 or (term1.evaluations == 0 and term1.enrolled > 0)):
        proposals.append({
            "code": "ACADEMIC_SKILLS",
            "rationale": f"High rate of unattempted examinations ({term1.without_evaluations} units without evaluations). Study skills and exam readiness workshop recommended."
        })

    # Rule 4: Mature / Evening Attendance Conflict
    if bg:
        if bg.daytime_evening_attendance == 0 or student.age_at_enrollment >= 26:
            proposals.append({
                "code": "SCHEDULE_FLEX",
                "rationale": f"Non-traditional adult learner profile (Age: {student.age_at_enrollment}, Evening attendance). Academic schedule flexibility advising recommended."
            })

    # Rule 5: Wellbeing & Referral
    has_counselor_referral = db.query(StudentCounselorReferral).filter(StudentCounselorReferral.student_id == student_id).first() is not None
    if has_counselor_referral or (tier == "High" and term1 and term1.approved == 0):
        proposals.append({
            "code": "COUNSELING_WELLBEING",
            "rationale": "Compounded dropout risk and behavioral/wellbeing flags. Institutional counselor consultation recommended."
        })

    # Persist newly generated recommendations
    new_recs = []
    for prop in proposals:
        if prop["code"] in existing_pending_codes:
            continue
        itype = get_intervention_type_by_code(db, prop["code"])
        rec = Recommendation(
            student_id=student_id,
            suggested_intervention_id=itype.id,
            source="rule_engine",
            risk_tier=tier,
            rationale=prop["rationale"],
            status="pending"
        )
        db.add(rec)
        new_recs.append(rec)
        existing_pending_codes.add(prop["code"])

    if new_recs:
        db.commit()

    return (
        db.query(Recommendation)
        .filter(Recommendation.student_id == student_id)
        .order_by(Recommendation.created_at.desc())
        .all()
    )


def review_recommendation(
    db: Session,
    recommendation_id: int,
    reviewer_user: User,
    decision: str,
    justification_note: str,
) -> Review:
    """Human-in-the-loop review of an algorithmic recommendation.

    - Validates mandatory justification note.
    - If approved, instantiates an active/planned Intervention record.
    """
    decision = decision.lower().strip()
    if decision not in ["approved", "rejected"]:
        raise HTTPException(status_code=422, detail="Decision must be 'approved' or 'rejected'.")

    if not justification_note or len(justification_note.strip()) < 5:
        raise HTTPException(
            status_code=422,
            detail="Mandatory justification note required (minimum 5 characters)."
        )

    rec = db.query(Recommendation).filter(Recommendation.id == recommendation_id).first()
    if not rec:
        raise HTTPException(status_code=404, detail=f"Recommendation ID {recommendation_id} not found.")

    if rec.status != "pending":
        raise HTTPException(
            status_code=400,
            detail=f"Recommendation has already been reviewed with status '{rec.status}'."
        )

    # Record Review
    review = Review(
        recommendation_id=rec.id,
        reviewer_user_id=reviewer_user.id,
        decision=decision,
        justification_note=justification_note.strip(),
        reviewed_at=datetime.datetime.utcnow(),
    )
    db.add(review)
    rec.status = decision

    # If approved, instantiate planned Intervention record
    if decision == "approved":
        intervention = Intervention(
            student_id=rec.student_id,
            intervention_type_id=rec.suggested_intervention_id,
            recommendation_id=rec.id,
            review_id=None,  # will link via back_populates after flush
            assigned_by_user_id=reviewer_user.id,
            status="planned",
            notes=justification_note.strip(),
            start_date=datetime.datetime.utcnow(),
        )
        db.add(intervention)
        db.flush()
        intervention.review_id = review.id

    db.commit()
    db.refresh(review)
    return review


def create_manual_intervention(
    db: Session,
    student_id: int,
    intervention_type_id: int,
    assigned_by_user: User,
    notes: Optional[str] = None,
) -> Intervention:
    """Directly assign an intervention by an authorized staff member."""
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student ID {student_id} not found.")

    itype = db.query(InterventionType).filter(InterventionType.id == intervention_type_id).first()
    if not itype:
        raise HTTPException(status_code=404, detail=f"InterventionType ID {intervention_type_id} not found.")

    intervention = Intervention(
        student_id=student_id,
        intervention_type_id=intervention_type_id,
        assigned_by_user_id=assigned_by_user.id,
        status="planned",
        notes=notes,
        start_date=datetime.datetime.utcnow(),
    )
    db.add(intervention)
    db.commit()
    db.refresh(intervention)
    return intervention


def record_intervention_outcome(
    db: Session,
    intervention_id: int,
    recorded_by_user: User,
    retained_status: str,
    next_term_enrolled: int = 0,
    next_term_approved: int = 0,
    next_term_grade: float = 0.0,
    evaluation_notes: Optional[str] = None,
) -> Outcome:
    """Record effectiveness outcome for an intervention in subsequent term."""
    retained_status = retained_status.lower().strip()
    if retained_status not in ["retained", "dropped_out", "graduated"]:
        raise HTTPException(
            status_code=422,
            detail="retained_status must be 'retained', 'dropped_out', or 'graduated'."
        )

    intervention = db.query(Intervention).filter(Intervention.id == intervention_id).first()
    if not intervention:
        raise HTTPException(status_code=404, detail=f"Intervention ID {intervention_id} not found.")

    if intervention.outcome:
        raise HTTPException(status_code=400, detail="Outcome has already been recorded for this intervention.")

    outcome = Outcome(
        intervention_id=intervention.id,
        recorded_by_user_id=recorded_by_user.id,
        next_term_enrolled=next_term_enrolled,
        next_term_approved=next_term_approved,
        next_term_grade=next_term_grade,
        retained_status=retained_status,
        evaluation_notes=evaluation_notes,
        recorded_at=datetime.datetime.utcnow(),
    )
    intervention.status = "completed"
    intervention.completion_date = datetime.datetime.utcnow()

    db.add(outcome)
    db.commit()
    db.refresh(outcome)
    return outcome


def create_case_note(
    db: Session,
    student_id: int,
    author_user: User,
    content: str,
    title: Optional[str] = None,
    is_confidential: bool = False,
) -> CaseNote:
    """Create advisory case note, respecting confidentiality permissions."""
    if is_confidential and author_user.role not in [UserRole.COUNSELOR, UserRole.ADMIN]:
        raise HTTPException(
            status_code=403,
            detail="Only counselors and administrators can create confidential case notes."
        )

    note = CaseNote(
        student_id=student_id,
        author_user_id=author_user.id,
        title=title,
        content=content.strip(),
        is_confidential=is_confidential,
        created_at=datetime.datetime.utcnow(),
    )
    db.add(note)
    db.commit()
    db.refresh(note)
    return note


def get_case_notes_for_student(
    db: Session,
    student_id: int,
    viewer_user: User,
) -> List[CaseNote]:
    """Retrieve case notes with confidential protection for non-counselor advisors."""
    query = db.query(CaseNote).filter(CaseNote.student_id == student_id)

    # If viewer is an advisor, exclude confidential counseling notes
    if viewer_user.role == UserRole.ADVISOR:
        query = query.filter(CaseNote.is_confidential == False)

    return query.order_by(CaseNote.created_at.desc()).all()


def get_advisor_triage_queue(
    db: Session,
    user: User,
    limit: int = 50,
) -> List[Dict[str, Any]]:
    """Return ranked caseload of at-risk students for the authenticated staff member.

    Sorted by risk score descending.
    """
    if user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=403,
            detail="SuperAdmin manages accounts and system configuration, not student records."
        )

    query = db.query(Student)
    if user.role == UserRole.ADVISOR:
        assigned_ids = select(StudentAdvisorAssignment.student_id).where(
            StudentAdvisorAssignment.advisor_user_id == user.id
        )
        query = query.filter(Student.id.in_(assigned_ids))
    elif user.role == UserRole.COUNSELOR:
        referred_ids = select(StudentCounselorReferral.student_id).where(
            StudentCounselorReferral.counselor_user_id == user.id
        )
        query = query.filter(Student.id.in_(referred_ids))

    students = query.all()
    queue = []
    for s in students:
        latest_pred = (
            db.query(RiskPrediction)
            .filter(RiskPrediction.student_id == s.id)
            .order_by(RiskPrediction.id.desc())
            .first()
        )
        risk_val = latest_pred.risk if latest_pred else 0.0
        tier_val = latest_pred.tier if latest_pred else "Unknown"

        pending_recs = (
            db.query(Recommendation)
            .filter(Recommendation.student_id == s.id, Recommendation.status == "pending")
            .count()
        )
        active_interventions = (
            db.query(Intervention)
            .filter(Intervention.student_id == s.id, Intervention.status.in_(["planned", "active"]))
            .count()
        )

        queue.append({
            "student_id": s.id,
            "student_ref": s.student_ref,
            "course": map_label(COURSE_MAP, s.course_id, "Course"),
            "age": s.age_at_enrollment,
            "risk": risk_val,
            "tier": tier_val,
            "pending_recommendations_count": pending_recs,
            "active_interventions_count": active_interventions,
        })

    # Sort high risk first
    queue.sort(key=lambda x: x["risk"], reverse=True)
    return queue[:limit]
