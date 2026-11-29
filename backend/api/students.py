"""Student records and caseload-isolated access router."""
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.orm import Session

from backend.core.artifacts import artifacts
from backend.core.auth import (get_current_user, record_audit_log,
                               require_role, verify_student_access)
from backend.db.feature_builder import build_features_from_db
from backend.db.models import (RiskPrediction, Student,
                               StudentAdvisorAssignment,
                               StudentCounselorReferral, User, UserRole)
from backend.db.session import get_db
from backend.schemas.auth import AssignStudentRequest, ReferStudentRequest
from backend.services.scoring_service import score_student_profile
from src.domain import COURSE_MAP, map_label

router = APIRouter(prefix="/api", tags=["Student Caseload & Records"])


@router.get("/students")
def list_students(
    limit: int = 50,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """List student records filtered strictly by the user's institutional role and caseload."""
    if current_user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=403,
            detail="SuperAdmin manages accounts and system configuration, not student records."
        )

    query = db.query(Student)

    if current_user.role == UserRole.ADVISOR:
        # Advisors see only their assigned students
        assigned_ids = (
            db.query(StudentAdvisorAssignment.student_id)
            .filter(StudentAdvisorAssignment.advisor_user_id == current_user.id)
            .subquery()
        )
        query = query.filter(Student.id.in_(assigned_ids))

    elif current_user.role == UserRole.COUNSELOR:
        # Counselors see only students referred to support
        referred_ids = (
            db.query(StudentCounselorReferral.student_id)
            .filter(StudentCounselorReferral.counselor_user_id == current_user.id)
            .subquery()
        )
        query = query.filter(Student.id.in_(referred_ids))

    # Administrators see all students
    students = query.limit(min(limit, 200)).all()
    results = []
    for s in students:
        # Get latest prediction
        latest_pred = (
            db.query(RiskPrediction)
            .filter(RiskPrediction.student_id == s.id)
            .order_by(RiskPrediction.id.desc())
            .first()
        )
        term1 = next((t for t in s.terms if t.semester == 1), None)
        results.append({
            "id": s.id,
            "student_ref": s.student_ref,
            "course": map_label(COURSE_MAP, s.course_id, "Course"),
            "age": s.age_at_enrollment,
            "approved_sem1": term1.approved if term1 else 0,
            "enrolled_sem1": term1.enrolled if term1 else 0,
            "grade_sem1": term1.grade if term1 else 0.0,
            "risk": latest_pred.risk if latest_pred else None,
            "tier": latest_pred.tier if latest_pred else "Unknown",
        })

    return {"total_accessible": len(results), "students": results}


@router.get("/students/{student_id}")
def get_student_details(
    student_id: int,
    tag: str = "early",
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Retrieve full diagnostic profile for a student, enforcing caseload isolation."""
    # Enforce access control
    student = verify_student_access(current_user, student_id, db)

    # Reconstruct features from DB using FeatureBuilder
    features = build_features_from_db(db, student.student_ref, tag=tag)

    # Score student profile
    prediction = score_student_profile(tag, features)

    record_audit_log(
        db=db,
        user=current_user,
        action="VIEW_STUDENT_DETAILS",
        resource_type="student",
        resource_id=str(student.id),
        detail={"student_ref": student.student_ref, "tag": tag}
    )

    return {
        "student": {
            "id": student.id,
            "student_ref": student.student_ref,
            "course": map_label(COURSE_MAP, student.course_id, "Course"),
            "age": student.age_at_enrollment,
            "is_synthetic": student.is_synthetic,
        },
        "features": features,
        "prediction": prediction
    }


@router.post("/admin/assign-student")
def assign_student_to_advisor(
    req: AssignStudentRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Assign student to an Academic Advisor's caseload (Admin only)."""
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    advisor = db.query(User).filter(User.id == req.advisor_user_id, User.role == UserRole.ADVISOR).first()
    if not advisor:
        raise HTTPException(status_code=400, detail="Target user is not an Academic Advisor.")

    existing = (
        db.query(StudentAdvisorAssignment)
        .filter(
            StudentAdvisorAssignment.student_id == req.student_id,
            StudentAdvisorAssignment.advisor_user_id == req.advisor_user_id
        )
        .first()
    )
    if existing:
        return {"status": "already_assigned", "message": "Student already assigned to this advisor."}

    assignment = StudentAdvisorAssignment(
        student_id=req.student_id,
        advisor_user_id=req.advisor_user_id
    )
    db.add(assignment)
    db.commit()

    record_audit_log(
        db=db,
        user=current_user,
        action="ASSIGN_STUDENT",
        resource_type="student_caseload",
        resource_id=str(student.id),
        detail={"assigned_to_advisor": advisor.username}
    )

    return {"status": "assigned", "student_id": req.student_id, "advisor_id": req.advisor_user_id}


@router.post("/admin/refer-student")
def refer_student_to_counselor(
    req: ReferStudentRequest,
    current_user: User = Depends(require_role(UserRole.ADMIN, UserRole.ADVISOR)),
    db: Session = Depends(get_db)
):
    """Refer student to Counselor / Support services."""
    student = db.query(Student).filter(Student.id == req.student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail="Student not found.")

    counselor = db.query(User).filter(User.id == req.counselor_user_id, User.role == UserRole.COUNSELOR).first()
    if not counselor:
        raise HTTPException(status_code=400, detail="Target user is not a Counselor.")

    # If advisor, verify student is in advisor's caseload
    if current_user.role == UserRole.ADVISOR:
        verify_student_access(current_user, req.student_id, db)

    existing = (
        db.query(StudentCounselorReferral)
        .filter(
            StudentCounselorReferral.student_id == req.student_id,
            StudentCounselorReferral.counselor_user_id == req.counselor_user_id
        )
        .first()
    )
    if existing:
        return {"status": "already_referred", "message": "Student already referred to this counselor."}

    referral = StudentCounselorReferral(
        student_id=req.student_id,
        counselor_user_id=req.counselor_user_id,
        reason=req.reason
    )
    db.add(referral)
    db.commit()

    record_audit_log(
        db=db,
        user=current_user,
        action="REFER_STUDENT",
        resource_type="counselor_referral",
        resource_id=str(student.id),
        detail={"referred_to_counselor": counselor.username, "reason": req.reason}
    )

    return {"status": "referred", "student_id": req.student_id, "counselor_id": req.counselor_user_id}
