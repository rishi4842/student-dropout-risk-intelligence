"""Comprehensive Permission Matrix Tests (Phase 4.5 Gate).

Exhaustively verifies role × route × own/other caseload authorization matrix across:
- SuperAdmin
- Admin
- Academic Advisor (own caseload vs other caseload)
- Counselor (referred student vs non-referred student)
- Anonymous
"""
import pytest
from fastapi.testclient import TestClient

from backend.core.security import SESSION_COOKIE_NAME, hash_password
from backend.db.models import (CaseNote, Intervention, InterventionType,
                               Outcome, Recommendation, Review, Student,
                               StudentAdvisorAssignment,
                               StudentCounselorReferral, User, UserRole)
from backend.db.session import SessionLocal
from backend.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def matrix_data():
    """Setup test users, two distinct students, recommendations, and interventions."""
    db = SessionLocal()
    try:
        def get_or_create(username, email, role):
            u = db.query(User).filter(User.username == username).first()
            if not u:
                u = User(
                    username=username,
                    email=email,
                    hashed_password=hash_password("MatrixPass123!"),
                    role=role,
                    is_active=True,
                )
                db.add(u)
                db.flush()
            return u.id

        adv1_id = get_or_create("matrix_adv1", "matrix_adv1@institution.edu", UserRole.ADVISOR)
        adv2_id = get_or_create("matrix_adv2", "matrix_adv2@institution.edu", UserRole.ADVISOR)
        coun1_id = get_or_create("matrix_coun1", "matrix_coun1@institution.edu", UserRole.COUNSELOR)
        adm_id = get_or_create("matrix_admin", "matrix_admin@institution.edu", UserRole.ADMIN)
        sup_id = get_or_create("matrix_super", "matrix_super@institution.edu", UserRole.SUPER_ADMIN)

        # Get 2 distinct students
        students = db.query(Student).order_by(Student.id.asc()).limit(2).all()
        s1 = students[0]
        s2 = students[1]

        # Reset workflow records for s1 and s2
        for sid in [s1.id, s2.id]:
            for inv in db.query(Intervention).filter(Intervention.student_id == sid).all():
                db.query(Outcome).filter(Outcome.intervention_id == inv.id).delete()
            db.query(Intervention).filter(Intervention.student_id == sid).delete()
            for rec in db.query(Recommendation).filter(Recommendation.student_id == sid).all():
                db.query(Review).filter(Review.recommendation_id == rec.id).delete()
            db.query(Recommendation).filter(Recommendation.student_id == sid).delete()
            db.query(CaseNote).filter(CaseNote.student_id == sid).delete()
            db.query(StudentAdvisorAssignment).filter(
                StudentAdvisorAssignment.student_id == sid,
                StudentAdvisorAssignment.advisor_user_id.in_([adv1_id, adv2_id])
            ).delete()
            db.query(StudentCounselorReferral).filter(
                StudentCounselorReferral.student_id == sid,
                StudentCounselorReferral.counselor_user_id == coun1_id
            ).delete()

        # Student 1 assigned to adv1; referred to coun1
        db.add(StudentAdvisorAssignment(student_id=s1.id, advisor_user_id=adv1_id))
        db.add(StudentCounselorReferral(student_id=s1.id, counselor_user_id=coun1_id, reason="Wellbeing referral"))

        # Student 2 assigned to adv2; not referred to coun1
        db.add(StudentAdvisorAssignment(student_id=s2.id, advisor_user_id=adv2_id))

        # Setup standard intervention type
        itype = db.query(InterventionType).first()

        # Setup recommendation on student 1
        rec1 = Recommendation(
            student_id=s1.id,
            suggested_intervention_id=itype.id,
            source="rule_engine",
            risk_tier="High",
            rationale="Matrix test recommendation",
            status="pending",
        )
        db.add(rec1)

        # Setup recommendation on student 2
        rec2 = Recommendation(
            student_id=s2.id,
            suggested_intervention_id=itype.id,
            source="rule_engine",
            risk_tier="Medium",
            rationale="Matrix test recommendation",
            status="pending",
        )
        db.add(rec2)

        # Setup active intervention on student 1
        inv1 = Intervention(
            student_id=s1.id,
            intervention_type_id=itype.id,
            assigned_by_user_id=adv1_id,
            status="planned",
            notes="Matrix test intervention",
        )
        db.add(inv1)

        # Setup active intervention on student 2
        inv2 = Intervention(
            student_id=s2.id,
            intervention_type_id=itype.id,
            assigned_by_user_id=adv2_id,
            status="planned",
            notes="Matrix test intervention",
        )
        db.add(inv2)

        # Setup case notes on student 1: one regular, one confidential
        db.add(CaseNote(student_id=s1.id, author_user_id=adv1_id, title="Public Note", content="Public note text", is_confidential=False))
        db.add(CaseNote(student_id=s1.id, author_user_id=coun1_id, title="Confidential Note", content="Confidential note text", is_confidential=True))

        db.commit()
        db.refresh(rec1)
        db.refresh(rec2)
        db.refresh(inv1)
        db.refresh(inv2)

        return {
            "adv1_id": adv1_id,
            "adv2_id": adv2_id,
            "coun1_id": coun1_id,
            "adm_id": adm_id,
            "sup_id": sup_id,
            "s1_id": s1.id,
            "s2_id": s2.id,
            "rec1_id": rec1.id,
            "rec2_id": rec2.id,
            "inv1_id": inv1.id,
            "inv2_id": inv2.id,
            "itype_id": itype.id,
        }
    finally:
        db.close()


def login_user(username: str, password: str = "MatrixPass123!"):
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200
    return res.cookies[SESSION_COOKIE_NAME]


# ------------------------------------------------------------------------------
# 1. Anonymous Access (Must all return 401)
# ------------------------------------------------------------------------------
def test_matrix_anonymous_rejected(matrix_data):
    d = matrix_data
    client.cookies.clear()

    assert client.get("/api/advisor/triage-queue").status_code == 401
    assert client.get(f"/api/students/{d['s1_id']}/recommendations").status_code == 401
    assert client.post(f"/api/students/{d['s1_id']}/generate-recommendations").status_code == 401
    assert client.post(f"/api/recommendations/{d['rec1_id']}/review", json={"decision": "approved", "justification_note": "note"}).status_code == 401
    assert client.get(f"/api/students/{d['s1_id']}/interventions").status_code == 401
    assert client.post(f"/api/students/{d['s1_id']}/interventions", json={"intervention_type_id": d["itype_id"]}).status_code == 401
    assert client.post(f"/api/interventions/{d['inv1_id']}/outcome", json={"retained_status": "retained"}).status_code == 401
    assert client.get(f"/api/students/{d['s1_id']}/notes").status_code == 401
    assert client.post(f"/api/students/{d['s1_id']}/notes", json={"content": "test"}).status_code == 401


# ------------------------------------------------------------------------------
# 2. SuperAdmin (Must all return 403 on row-level student records)
# ------------------------------------------------------------------------------
def test_matrix_super_admin_blocked(matrix_data):
    d = matrix_data
    cookie = login_user("matrix_super")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    assert client.get("/api/advisor/triage-queue").status_code == 403
    assert client.get(f"/api/students/{d['s1_id']}/recommendations").status_code == 403
    assert client.post(f"/api/students/{d['s1_id']}/generate-recommendations").status_code == 403
    assert client.post(f"/api/recommendations/{d['rec1_id']}/review", json={"decision": "approved", "justification_note": "Justification text"}).status_code == 403
    assert client.get(f"/api/students/{d['s1_id']}/interventions").status_code == 403
    assert client.post(f"/api/students/{d['s1_id']}/interventions", json={"intervention_type_id": d["itype_id"]}).status_code == 403
    assert client.post(f"/api/interventions/{d['inv1_id']}/outcome", json={"retained_status": "retained"}).status_code == 403
    assert client.get(f"/api/students/{d['s1_id']}/notes").status_code == 403
    assert client.post(f"/api/students/{d['s1_id']}/notes", json={"content": "Super note"}).status_code == 403


# ------------------------------------------------------------------------------
# 3. Academic Advisor (Own Caseload: 200 vs Other Caseload: 403)
# ------------------------------------------------------------------------------
def test_matrix_advisor_caseload_isolation(matrix_data):
    d = matrix_data
    cookie = login_user("matrix_adv1")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    # OWN CASELOAD (Student 1) -> Allowed
    assert client.get("/api/advisor/triage-queue").status_code == 200
    assert client.get(f"/api/students/{d['s1_id']}/recommendations").status_code == 200
    assert client.post(f"/api/students/{d['s1_id']}/generate-recommendations").status_code == 200
    assert client.get(f"/api/students/{d['s1_id']}/interventions").status_code == 200
    assert client.post(f"/api/students/{d['s1_id']}/interventions", json={"intervention_type_id": d["itype_id"], "notes": "Approved"}).status_code == 200
    assert client.get(f"/api/students/{d['s1_id']}/notes").status_code == 200
    assert client.post(f"/api/students/{d['s1_id']}/notes", json={"content": "Regular advisor note", "is_confidential": False}).status_code == 200

    # Advisor cannot post confidential note
    assert client.post(f"/api/students/{d['s1_id']}/notes", json={"content": "Illegal confidential note", "is_confidential": True}).status_code == 403

    # OTHER CASELOAD (Student 2 - assigned to adv2) -> All 403 Forbidden!
    assert client.get(f"/api/students/{d['s2_id']}/recommendations").status_code == 403
    assert client.post(f"/api/students/{d['s2_id']}/generate-recommendations").status_code == 403
    assert client.post(f"/api/recommendations/{d['rec2_id']}/review", json={"decision": "approved", "justification_note": "Illegal review"}).status_code == 403
    assert client.get(f"/api/students/{d['s2_id']}/interventions").status_code == 403
    assert client.post(f"/api/students/{d['s2_id']}/interventions", json={"intervention_type_id": d["itype_id"]}).status_code == 403
    assert client.post(f"/api/interventions/{d['inv2_id']}/outcome", json={"retained_status": "retained"}).status_code == 403
    assert client.get(f"/api/students/{d['s2_id']}/notes").status_code == 403
    assert client.post(f"/api/students/{d['s2_id']}/notes", json={"content": "Illegal cross note"}).status_code == 403


# ------------------------------------------------------------------------------
# 4. Counselor (Referred Student vs Non-Referred Student & Role Boundaries)
# ------------------------------------------------------------------------------
def test_matrix_counselor_permissions(matrix_data):
    d = matrix_data
    cookie = login_user("matrix_coun1")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    # REFERRED STUDENT (Student 1)
    # Allowed: triage queue, notes (including confidential)
    assert client.get("/api/advisor/triage-queue").status_code == 200
    notes_res = client.get(f"/api/students/{d['s1_id']}/notes")
    assert notes_res.status_code == 200
    # Counselor sees confidential notes
    assert any(n["is_confidential"] for n in notes_res.json())
    # Counselor can post confidential notes
    assert client.post(f"/api/students/{d['s1_id']}/notes", json={"content": "Counselor confidential log", "is_confidential": True}).status_code == 200

    # Role Boundary: Counselor CANNOT review academic recommendations or record outcomes
    assert client.post(f"/api/recommendations/{d['rec1_id']}/review", json={"decision": "approved", "justification_note": "Justification notes"}).status_code == 403
    assert client.post(f"/api/interventions/{d['inv1_id']}/outcome", json={"retained_status": "retained"}).status_code == 403

    # NON-REFERRED STUDENT (Student 2) -> All 403 Forbidden!
    assert client.get(f"/api/students/{d['s2_id']}/recommendations").status_code == 403
    assert client.get(f"/api/students/{d['s2_id']}/interventions").status_code == 403
    assert client.get(f"/api/students/{d['s2_id']}/notes").status_code == 403


# ------------------------------------------------------------------------------
# 5. Administrator (Full Institutional Access Across All Students)
# ------------------------------------------------------------------------------
def test_matrix_admin_full_access(matrix_data):
    d = matrix_data
    cookie = login_user("matrix_admin")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    # Admin has access to both Student 1 and Student 2
    for sid, recid, invid in [(d["s1_id"], d["rec1_id"], d["inv1_id"]), (d["s2_id"], d["rec2_id"], d["inv2_id"])]:
        assert client.get(f"/api/students/{sid}/recommendations").status_code == 200
        assert client.get(f"/api/students/{sid}/interventions").status_code == 200
        assert client.get(f"/api/students/{sid}/notes").status_code == 200
        assert client.post(f"/api/students/{sid}/notes", json={"content": "Admin institutional note", "is_confidential": True}).status_code == 200
