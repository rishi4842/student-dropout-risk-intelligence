"""Phase 3 Access Control, Authentication, RBAC & Caseload Isolation Tests.

Audit Requirement:
"Done when: Anonymous requests are refused, other caseloads are blocked, role tests pass, actions are logged."
"""
import pytest
from fastapi.testclient import TestClient

from backend.core.security import (hash_password, verify_password,
                                   SESSION_COOKIE_NAME)
from backend.db import SessionLocal, User, Student, seed_database
from backend.db.models import UserRole, AuditLog, StudentAdvisorAssignment, StudentCounselorReferral
from backend.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def setup_rbac_data():
    """Seed database and provision staff accounts for all 4 roles."""
    seed_database(reset=True)
    db = SessionLocal()
    try:
        # Create staff accounts
        super_admin = User(
            username="superadmin_test",
            email="superadmin@test.edu",
            hashed_password=hash_password("SuperSecret123!"),
            role=UserRole.SUPER_ADMIN
        )
        admin = User(
            username="admin_test",
            email="admin@test.edu",
            hashed_password=hash_password("AdminSecret123!"),
            role=UserRole.ADMIN
        )
        advisor_a = User(
            username="advisor_a_test",
            email="advisor_a@test.edu",
            hashed_password=hash_password("AdvisorSecret123!"),
            role=UserRole.ADVISOR
        )
        advisor_b = User(
            username="advisor_b_test",
            email="advisor_b@test.edu",
            hashed_password=hash_password("AdvisorSecret123!"),
            role=UserRole.ADVISOR
        )
        counselor = User(
            username="counselor_test",
            email="counselor@test.edu",
            hashed_password=hash_password("CounselorSecret123!"),
            role=UserRole.COUNSELOR
        )
        db.add_all([super_admin, admin, advisor_a, advisor_b, counselor])
        db.commit()

        # Assign Student 1 to Advisor A, Student 2 to Advisor B
        s1 = db.query(Student).filter(Student.id == 1).first()
        s2 = db.query(Student).filter(Student.id == 2).first()

        db.add(StudentAdvisorAssignment(student_id=s1.id, advisor_user_id=advisor_a.id))
        db.add(StudentAdvisorAssignment(student_id=s2.id, advisor_user_id=advisor_b.id))
        db.commit()

        return {
            "super_admin_id": super_admin.id,
            "admin_id": admin.id,
            "advisor_a_id": advisor_a.id,
            "advisor_b_id": advisor_b.id,
            "counselor_id": counselor.id,
            "s1_id": s1.id,
            "s2_id": s2.id
        }
    finally:
        db.close()


def test_argon2_password_hashing():
    pw = "StrongP@ssw0rd2026!"
    hashed = hash_password(pw)
    assert hashed != pw
    assert verify_password(pw, hashed) is True
    assert verify_password("WrongPassword!", hashed) is False


def test_anonymous_requests_refused():
    """Anonymous requests to protected endpoints must return 401."""
    res_me = client.get("/api/auth/me")
    assert res_me.status_code == 401

    res_students = client.get("/api/students")
    assert res_students.status_code == 401

    res_student = client.get("/api/students/1")
    assert res_student.status_code == 401


def test_login_success_sets_session_cookie(setup_rbac_data):
    """Staff login must issue secure session cookie and write audit log."""
    res = client.post("/api/auth/login", json={
        "username": "admin_test",
        "password": "AdminSecret123!"
    })
    assert res.status_code == 200
    assert SESSION_COOKIE_NAME in res.cookies
    data = res.json()
    assert data["username"] == "admin_test"
    assert data["role"] == UserRole.ADMIN

    # Verify audit log was recorded
    db = SessionLocal()
    try:
        last_log = db.query(AuditLog).order_by(AuditLog.id.desc()).first()
        assert last_log is not None
        assert last_log.action == "USER_LOGIN"
        assert last_log.resource_id == str(setup_rbac_data["admin_id"])
    finally:
        db.close()


def test_rbac_account_creation_permissions(setup_rbac_data):
    """Verify role boundaries: Admin can create advisors/counselors but not admins/super_admins."""
    # Login as Admin
    admin_client = TestClient(app)
    admin_client.post("/api/auth/login", json={"username": "admin_test", "password": "AdminSecret123!"})

    # Allowed: Admin creates new advisor
    res_adv = admin_client.post("/api/admin/users", json={
        "username": "new_advisor_test",
        "email": "new_adv@test.edu",
        "password": "Password123!",
        "role": UserRole.ADVISOR
    })
    assert res_adv.status_code == 200

    # Forbidden: Admin tries to create SuperAdmin
    res_sa = admin_client.post("/api/admin/users", json={
        "username": "rogue_admin",
        "email": "rogue@test.edu",
        "password": "Password123!",
        "role": UserRole.SUPER_ADMIN
    })
    assert res_sa.status_code == 403


def test_student_caseload_isolation(setup_rbac_data):
    """Critical Caseload Test:

    - Advisor A sees assigned Student 1 (200 OK)
    - Advisor A is BLOCKED from unassigned Student 2 (403 Forbidden)
    - Advisor B is BLOCKED from unassigned Student 1 (403 Forbidden)
    - SuperAdmin is BLOCKED from student records (403 Forbidden)
    - Administrator has universal student view (200 OK)
    """
    # 1. Advisor A session
    adv_a_client = TestClient(app)
    adv_a_client.post("/api/auth/login", json={"username": "advisor_a_test", "password": "AdvisorSecret123!"})

    # Advisor A can view Student 1
    res_s1 = adv_a_client.get("/api/students/1")
    assert res_s1.status_code == 200
    assert res_s1.json()["student"]["id"] == 1

    # Advisor A is blocked from Student 2
    res_s2 = adv_a_client.get("/api/students/2")
    assert res_s2.status_code == 403
    assert "not in your assigned caseload" in res_s2.json()["detail"]

    # 2. Advisor B session
    adv_b_client = TestClient(app)
    adv_b_client.post("/api/auth/login", json={"username": "advisor_b_test", "password": "AdvisorSecret123!"})

    # Advisor B blocked from Student 1
    res_b_s1 = adv_b_client.get("/api/students/1")
    assert res_b_s1.status_code == 403

    # Advisor B can view Student 2
    res_b_s2 = adv_b_client.get("/api/students/2")
    assert res_b_s2.status_code == 200

    # 3. SuperAdmin session
    sa_client = TestClient(app)
    sa_client.post("/api/auth/login", json={"username": "superadmin_test", "password": "SuperSecret123!"})
    res_sa = sa_client.get("/api/students/1")
    assert res_sa.status_code == 403
    assert "SuperAdmin" in res_sa.json()["detail"]

    # 4. Administrator session
    admin_client = TestClient(app)
    admin_client.post("/api/auth/login", json={"username": "admin_test", "password": "AdminSecret123!"})
    res_admin_s1 = admin_client.get("/api/students/1")
    assert res_admin_s1.status_code == 200
    res_admin_s2 = admin_client.get("/api/students/2")
    assert res_admin_s2.status_code == 200


def test_counselor_referral_isolation(setup_rbac_data):
    """Counselors can only see students explicitly referred to support."""
    counselor_client = TestClient(app)
    counselor_client.post("/api/auth/login", json={"username": "counselor_test", "password": "CounselorSecret123!"})

    # Student 1 not yet referred -> 403 Forbidden
    res_unreferred = counselor_client.get("/api/students/1")
    assert res_unreferred.status_code == 403

    # Administrator refers Student 1 to Counselor
    admin_client = TestClient(app)
    admin_client.post("/api/auth/login", json={"username": "admin_test", "password": "AdminSecret123!"})
    res_ref = admin_client.post("/api/admin/refer-student", json={
        "student_id": 1,
        "counselor_user_id": setup_rbac_data["counselor_id"],
        "reason": "Financial hardship and stress referral"
    })
    assert res_ref.status_code == 200

    # Now Counselor can view Student 1
    res_referred = counselor_client.get("/api/students/1")
    assert res_referred.status_code == 200


def test_logout_session_revocation():
    """Logging out must invalidate the server session immediately."""
    session_client = TestClient(app)
    login_res = session_client.post("/api/auth/login", json={"username": "admin_test", "password": "AdminSecret123!"})
    assert login_res.status_code == 200

    # Verify authenticated
    me_res = session_client.get("/api/auth/me")
    assert me_res.status_code == 200

    # Logout
    logout_res = session_client.post("/api/auth/logout")
    assert logout_res.status_code == 200

    # Verify session revoked
    me_after = session_client.get("/api/auth/me")
    assert me_after.status_code == 401


def test_demo_advisor_caseload_authorization():
    """Verify demo advisor1 has legitimate caseload access to DEMO-TEST-0001 (student id: 1)
    across all student workflow endpoints, while an unassigned advisor is strictly blocked (403).
    """
    from backend.db.session import SessionLocal
    from backend.db.seed import ensure_demo_staff_and_caseload
    db = SessionLocal()
    try:
        ensure_demo_staff_and_caseload(db)
    finally:
        db.close()

    # 1. Login as demo advisor1
    adv1_client = TestClient(app)
    login_res = adv1_client.post("/api/auth/login", json={"username": "advisor1", "password": "advisor123"})
    assert login_res.status_code == 200, f"Advisor login failed: {login_res.text}"
    assert login_res.json()["username"] == "advisor1"

    # 2. Access student 1 (DEMO-TEST-0001) details -> 200 OK
    res_student = adv1_client.get("/api/students/1")
    assert res_student.status_code == 200
    assert res_student.json()["student"]["id"] == 1

    # 3. Access student 1 recommendations & action plans -> 200 OK
    res_recs = adv1_client.get("/api/students/1/recommendations")
    assert res_recs.status_code == 200
    res_plans = adv1_client.get("/api/students/1/agent/action-plans")
    assert res_plans.status_code == 200

    # 4. Access student 1 AI diagnostic brief -> 200 OK
    res_ai = adv1_client.post("/api/students/1/ai/summary")
    assert res_ai.status_code == 200
    assert "output" in res_ai.json()

    # 5. Prepare action plan -> 200 OK
    res_prep = adv1_client.post("/api/students/1/agent/prepare-plan")
    assert res_prep.status_code == 200
    assert res_prep.json()["status"] == "pending_review"
    assert res_prep.json()["action_plan_id"] is not None

    # 6. Verify unassigned advisor (advisor_b_test) is strictly blocked -> 403 Forbidden
    unassigned_client = TestClient(app)
    unassigned_client.post("/api/auth/login", json={"username": "advisor_b_test", "password": "AdvisorSecret123!"})

    res_unauth_student = unassigned_client.get("/api/students/1")
    assert res_unauth_student.status_code == 403
    assert "not in your assigned caseload" in res_unauth_student.json()["detail"]

    res_unauth_plans = unassigned_client.get("/api/students/1/agent/action-plans")
    assert res_unauth_plans.status_code == 403
    assert "not in your assigned caseload" in res_unauth_plans.json()["detail"]

    res_unauth_ai = unassigned_client.post("/api/students/1/ai/summary")
    assert res_unauth_ai.status_code == 403
    assert "not in your assigned caseload" in res_unauth_ai.json()["detail"]

    res_unauth_prep = unassigned_client.post("/api/students/1/agent/prepare-plan")
    assert res_unauth_prep.status_code == 403
    assert "not in your assigned caseload" in res_unauth_prep.json()["detail"]

