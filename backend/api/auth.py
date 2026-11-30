"""Authentication and user administration router."""
import datetime
import os
from typing import List, Optional

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from sqlalchemy.orm import Session

from backend.core.auth import (get_current_user, record_audit_log,
                               require_role)
from backend.core.config import ENVIRONMENT
from backend.core.security import (SESSION_COOKIE_NAME,
                                   SESSION_MAX_AGE_SECONDS,
                                   generate_session_token, hash_password,
                                   verify_password)
from backend.db.models import AuditLog, User, UserRole, UserSession
from backend.db.session import get_db
from backend.schemas.auth import (AuditLogItem, CreateUserRequest, LoginRequest,
                                  UserResponse)

router = APIRouter(prefix="/api", tags=["Authentication & Administration"])


@router.post("/auth/login", response_model=UserResponse)
def login(req: LoginRequest, request: Request, response: Response, db: Session = Depends(get_db)):
    """Authenticate staff member and establish secure server-side session."""
    user = db.query(User).filter(User.username == req.username).first()
    if not user or not verify_password(req.password, user.hashed_password):
        record_audit_log(
            db=db,
            user=None,
            action="LOGIN_FAILED",
            resource_type="auth",
            detail={"username_attempted": req.username},
            ip_address=request.client.host if request.client else None
        )
        raise HTTPException(status_code=401, detail="Invalid username or password.")

    if not user.is_active:
        raise HTTPException(status_code=403, detail="Account is deactivated. Contact SuperAdmin.")

    # Create server session
    token = generate_session_token()
    expires_at = datetime.datetime.utcnow() + datetime.timedelta(seconds=SESSION_MAX_AGE_SECONDS)
    session = UserSession(
        session_token=token,
        user_id=user.id,
        expires_at=expires_at
    )
    db.add(session)
    db.commit()

    # Set secure HTTP-only SameSite cookie
    cookie_secure = ENVIRONMENT == "production" or os.getenv("COOKIE_SECURE", "false").lower() == "true"
    response.set_cookie(
        key=SESSION_COOKIE_NAME,
        value=token,
        max_age=SESSION_MAX_AGE_SECONDS,
        httponly=True,
        samesite="lax",
        secure=cookie_secure
    )

    record_audit_log(
        db=db,
        user=user,
        action="USER_LOGIN",
        resource_type="auth",
        resource_id=str(user.id),
        ip_address=request.client.host if request.client else None
    )

    return user


@router.post("/auth/logout")
def logout(
    request: Request,
    response: Response,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db)
):
    """Invalidate session in database and clear cookie."""
    token = request.cookies.get(SESSION_COOKIE_NAME)
    if token:
        db.query(UserSession).filter(UserSession.session_token == token).delete()
        db.commit()

    response.delete_cookie(SESSION_COOKIE_NAME)

    record_audit_log(
        db=db,
        user=current_user,
        action="USER_LOGOUT",
        resource_type="auth",
        resource_id=str(current_user.id)
    )

    return {"status": "logged_out", "message": "Session successfully terminated."}


@router.get("/auth/me", response_model=UserResponse)
def get_current_user_profile(current_user: User = Depends(get_current_user)):
    """Return authenticated staff member profile and role permissions."""
    return current_user


@router.get("/admin/users", response_model=List[UserResponse])
def list_users(
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """List staff accounts. SuperAdmin sees all; Admin sees advisors and counselors."""
    if current_user.role == UserRole.SUPER_ADMIN:
        return db.query(User).all()
    else:
        return db.query(User).filter(User.role.in_([UserRole.ADVISOR, UserRole.COUNSELOR])).all()


@router.post("/admin/users", response_model=UserResponse)
def create_user(
    req: CreateUserRequest,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Provision staff accounts with role-based restriction."""
    if req.role not in UserRole.ALL_ROLES:
        raise HTTPException(status_code=400, detail=f"Invalid role '{req.role}'. Valid roles: {UserRole.ALL_ROLES}")

    # Admins can only create advisors and counselors
    if current_user.role == UserRole.ADMIN and req.role in [UserRole.SUPER_ADMIN, UserRole.ADMIN]:
        raise HTTPException(
            status_code=403,
            detail="Administrators can only create Academic Advisor and Counselor accounts."
        )

    existing = db.query(User).filter((User.username == req.username) | (User.email == req.email)).first()
    if existing:
        raise HTTPException(status_code=400, detail="Username or email already exists.")

    new_user = User(
        username=req.username,
        email=req.email,
        hashed_password=hash_password(req.password),
        role=req.role,
        is_active=True
    )
    db.add(new_user)
    db.commit()
    db.refresh(new_user)

    record_audit_log(
        db=db,
        user=current_user,
        action="CREATE_USER",
        resource_type="user",
        resource_id=str(new_user.id),
        detail={"created_username": new_user.username, "created_role": new_user.role}
    )

    return new_user


@router.post("/admin/users/{user_id}/toggle-active", response_model=UserResponse)
def toggle_user_active(
    user_id: int,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Activate or deactivate a staff member account."""
    target_user = db.query(User).filter(User.id == user_id).first()
    if not target_user:
        raise HTTPException(status_code=404, detail="Staff account not found.")

    if target_user.id == current_user.id:
        raise HTTPException(status_code=400, detail="Cannot toggle active status on own account.")

    if current_user.role == UserRole.ADMIN and target_user.role in [UserRole.SUPER_ADMIN, UserRole.ADMIN]:
        raise HTTPException(status_code=403, detail="Administrators cannot modify SuperAdmin or Admin accounts.")

    target_user.is_active = not target_user.is_active
    db.commit()
    db.refresh(target_user)

    record_audit_log(
        db=db,
        user=current_user,
        action="TOGGLE_USER_ACTIVE",
        resource_type="user",
        resource_id=str(target_user.id),
        detail={"target_username": target_user.username, "new_active_status": target_user.is_active}
    )

    return target_user


@router.get("/admin/advisors")
def list_advisors_with_caseload(
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """List all advisors with current caseload counts for student distribution."""
    from backend.db.models import StudentAdvisorAssignment
    advisors = db.query(User).filter(User.role == UserRole.ADVISOR).all()
    results = []
    for a in advisors:
        count = db.query(StudentAdvisorAssignment).filter(StudentAdvisorAssignment.advisor_user_id == a.id).count()
        results.append({
            "id": a.id,
            "username": a.username,
            "email": a.email,
            "is_active": a.is_active,
            "caseload_count": count
        })
    return results


@router.get("/admin/audit-log", response_model=List[AuditLogItem])
def view_audit_log(
    limit: int = 100,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """View append-only audit trail."""
    logs = db.query(AuditLog).order_by(AuditLog.id.desc()).limit(min(limit, 500)).all()
    items = []
    for l in logs:
        u_name = l.user.username if l.user else "Anonymous"
        items.append(AuditLogItem(
            id=l.id,
            user_id=l.user_id,
            username=u_name,
            action=l.action,
            resource_type=l.resource_type,
            resource_id=l.resource_id,
            detail_json=l.detail_json,
            ip_address=l.ip_address,
            timestamp=l.timestamp
        ))
    return items
