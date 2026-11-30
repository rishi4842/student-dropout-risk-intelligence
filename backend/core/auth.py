"""Authentication dependencies, role-based access control (RBAC), caseload protection, and audit logging."""
import datetime
import json
from typing import Callable, List, Optional

from fastapi import Depends, HTTPException, Request
from sqlalchemy.orm import Session

from backend.core.security import SESSION_COOKIE_NAME
from backend.db.models import (AuditLog, Student, StudentAdvisorAssignment,
                               StudentCounselorReferral, User, UserRole,
                               UserSession)
from backend.db.session import get_db


def get_session_token_from_request(request: Request) -> Optional[str]:
    """Extract session token from secure HTTP-only cookie or Bearer header."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        return token

    auth_header = request.headers.get("Authorization")
    if auth_header and auth_header.startswith("Bearer "):
        return auth_header[7:].strip()

    return None


def get_current_user(
    request: Request,
    db: Session = Depends(get_db)
) -> User:
    """Dependency that requires an authenticated, active staff user session."""
    token = get_session_token_from_request(request)
    if not token:
        raise HTTPException(status_code=401, detail="Authentication required. Please sign in.")

    now = datetime.datetime.utcnow()
    session = (
        db.query(UserSession)
        .filter(UserSession.session_token == token, UserSession.expires_at > now)
        .first()
    )
    if not session or not session.user or not session.user.is_active:
        raise HTTPException(status_code=401, detail="Invalid or expired session. Please sign in again.")

    return session.user


def get_optional_user(
    request: Request,
    db: Session = Depends(get_db)
) -> Optional[User]:
    """Dependency that retrieves user if logged in, but allows anonymous requests."""
    token = get_session_token_from_request(request)
    if not token:
        return None

    now = datetime.datetime.utcnow()
    session = (
        db.query(UserSession)
        .filter(UserSession.session_token == token, UserSession.expires_at > now)
        .first()
    )
    if session and session.user and session.user.is_active:
        return session.user
    return None


def require_role(*allowed_roles: str) -> Callable:
    """FastAPI dependency factory enforcing role membership."""
    def role_checker(user: User = Depends(get_current_user)) -> User:
        if user.role not in allowed_roles:
            raise HTTPException(
                status_code=403,
                detail=f"Access forbidden: Role '{user.role}' lacks permissions for this action. Allowed: {list(allowed_roles)}"
            )
        return user
    return role_checker


def verify_student_access(user: User, student_id: int, db: Session) -> Student:
    """Enforce student-level caseload isolation across institutional roles:

    - Administrator: Access to all student records
    - SuperAdmin: Account management only; blocked from row-level student records
    - Academic Advisor: Assigned caseload only
    - Counselor: Referred students only
    """
    student = db.query(Student).filter(Student.id == student_id).first()
    if not student:
        raise HTTPException(status_code=404, detail=f"Student ID {student_id} not found.")

    if user.role == UserRole.ADMIN:
        return student

    if user.role == UserRole.SUPER_ADMIN:
        raise HTTPException(
            status_code=403,
            detail="Access forbidden: SuperAdmin role manages system configuration and accounts, not student records."
        )

    if user.role == UserRole.ADVISOR:
        is_assigned = (
            db.query(StudentAdvisorAssignment)
            .filter(
                StudentAdvisorAssignment.student_id == student_id,
                StudentAdvisorAssignment.advisor_user_id == user.id
            )
            .first()
        )
        if not is_assigned:
            raise HTTPException(
                status_code=403,
                detail="Access forbidden: Student is not in your assigned caseload."
            )
        return student

    if user.role == UserRole.COUNSELOR:
        is_referred = (
            db.query(StudentCounselorReferral)
            .filter(
                StudentCounselorReferral.student_id == student_id,
                StudentCounselorReferral.counselor_user_id == user.id
            )
            .first()
        )
        if not is_referred:
            raise HTTPException(
                status_code=403,
                detail="Access forbidden: Student has not been referred to your support caseload."
            )
        return student

    raise HTTPException(status_code=403, detail="Access forbidden: Unrecognized role.")


def record_audit_log(
    db: Session,
    user: Optional[User],
    action: str,
    resource_type: str,
    resource_id: Optional[str] = None,
    detail: Optional[dict] = None,
    ip_address: Optional[str] = None
):
    """Write an immutable audit log entry."""
    entry = AuditLog(
        user_id=user.id if user else None,
        action=action,
        resource_type=resource_type,
        resource_id=str(resource_id) if resource_id is not None else None,
        detail_json=json.dumps(detail) if detail else None,
        ip_address=ip_address
    )
    db.add(entry)
    db.commit()
