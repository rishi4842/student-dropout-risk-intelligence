"""Tests for Phase 4: Advisor Workflow, Human-in-the-Loop Review, and Intervention Tracking."""
import pytest
from fastapi.testclient import TestClient

from backend.core.security import SESSION_COOKIE_NAME, hash_password
from backend.db.models import (CaseNote, Intervention, InterventionType,
                               Outcome, Recommendation, Review, Student,
                               StudentAdvisorAssignment,
                               StudentCounselorReferral, User, UserRole)
from backend.db.session import Base, SessionLocal, engine
from backend.main import app

client = TestClient(app)


@pytest.fixture(scope="module")
def setup_workflow_data():
    """Setup clean test users and assignments for workflow testing."""
    db = SessionLocal()
    try:
        # Create users for testing
        def get_or_create(username, email, role):
            u = db.query(User).filter(User.username == username).first()
            if not u:
                u = User(
                    username=username,
                    email=email,
                    hashed_password=hash_password("WorkflowPass123!"),
                    role=role,
                    is_active=True
                )
                db.add(u)
                db.flush()
            return u.id

        adv_id = get_or_create("wf_advisor", "wf_advisor@institution.edu", UserRole.ADVISOR)
        other_adv_id = get_or_create("wf_other_adv", "wf_other_adv@institution.edu", UserRole.ADVISOR)
        coun_id = get_or_create("wf_counselor", "wf_counselor@institution.edu", UserRole.COUNSELOR)
        adm_id = get_or_create("wf_admin", "wf_admin@institution.edu", UserRole.ADMIN)
        sup_id = get_or_create("wf_super", "wf_super@institution.edu", UserRole.SUPER_ADMIN)

        # Get first 2 students from seeded database
        students = db.query(Student).order_by(Student.id.asc()).limit(2).all()
        s1_id = students[0].id
        s2_id = students[1].id

        # Clean up existing workflow records for test students to ensure fresh test isolation
        for sid in [s1_id, s2_id]:
            for inv in db.query(Intervention).filter(Intervention.student_id == sid).all():
                db.query(Outcome).filter(Outcome.intervention_id == inv.id).delete()
            db.query(Intervention).filter(Intervention.student_id == sid).delete()
            for rec in db.query(Recommendation).filter(Recommendation.student_id == sid).all():
                db.query(Review).filter(Review.recommendation_id == rec.id).delete()
            db.query(Recommendation).filter(Recommendation.student_id == sid).delete()
            db.query(CaseNote).filter(CaseNote.student_id == sid).delete()

        # Assign student 1 to wf_advisor
        if not db.query(StudentAdvisorAssignment).filter(
            StudentAdvisorAssignment.student_id == s1_id,
            StudentAdvisorAssignment.advisor_user_id == adv_id
        ).first():
            db.add(StudentAdvisorAssignment(student_id=s1_id, advisor_user_id=adv_id))

        # Assign student 2 to wf_other_adv
        if not db.query(StudentAdvisorAssignment).filter(
            StudentAdvisorAssignment.student_id == s2_id,
            StudentAdvisorAssignment.advisor_user_id == other_adv_id
        ).first():
            db.add(StudentAdvisorAssignment(student_id=s2_id, advisor_user_id=other_adv_id))

        # Refer student 1 to wf_counselor
        if not db.query(StudentCounselorReferral).filter(
            StudentCounselorReferral.student_id == s1_id,
            StudentCounselorReferral.counselor_user_id == coun_id
        ).first():
            db.add(StudentCounselorReferral(student_id=s1_id, counselor_user_id=coun_id, reason="Wellbeing referral"))

        db.commit()

        return {
            "advisor_id": adv_id,
            "other_advisor_id": other_adv_id,
            "counselor_id": coun_id,
            "admin_id": adm_id,
            "super_id": sup_id,
            "student_1_id": s1_id,
            "student_2_id": s2_id,
        }
    finally:
        db.close()


def login_as(username: str, password: str = "WorkflowPass123!") -> str:
    """Helper to login and obtain session cookie."""
    res = client.post("/api/auth/login", json={"username": username, "password": password})
    assert res.status_code == 200, f"Login failed for {username}: {res.text}"
    return res.cookies[SESSION_COOKIE_NAME]


def test_intervention_catalogue(setup_workflow_data):
    """Verify approved catalogue returns all 7 institutional interventions."""
    cookie = login_as("wf_advisor")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    res = client.get("/api/interventions/types")
    assert res.status_code == 200
    types = res.json()
    assert len(types) >= 7
    codes = {t["code"] for t in types}
    assert "TUTORING_PEER" in codes
    assert "EMERGENCY_GRANT" in codes
    assert "INSTALLMENT_PLAN" in codes
    assert "ACADEMIC_SKILLS" in codes
    assert "COUNSELING_WELLBEING" in codes


def test_advisor_triage_queue_caseload(setup_workflow_data):
    """Verify triage queue is caseload-isolated and ranked by risk."""
    data = setup_workflow_data
    cookie = login_as("wf_advisor")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    res = client.get("/api/advisor/triage-queue")
    assert res.status_code == 200
    queue = res.json()

    # wf_advisor should see student 1 but NOT student 2
    student_ids = [item["student_id"] for item in queue]
    assert data["student_1_id"] in student_ids
    assert data["student_2_id"] not in student_ids

    # SuperAdmin must be blocked from row-level triage queue
    super_cookie = login_as("wf_super")
    client.cookies.set(SESSION_COOKIE_NAME, super_cookie)
    res_super = client.get("/api/advisor/triage-queue")
    assert res_super.status_code == 403


def test_rule_based_recommendation_generation(setup_workflow_data):
    """Verify deterministic rule engine generates pending recommendations."""
    data = setup_workflow_data
    cookie = login_as("wf_advisor")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    s1_id = data["student_1_id"]
    res = client.post(f"/api/students/{s1_id}/generate-recommendations")
    assert res.status_code == 200
    recs = res.json()
    assert len(recs) > 0

    for r in recs:
        assert r["source"] == "rule_engine"
        assert len(r["rationale"]) > 5
        assert r["suggested_intervention_id"] > 0
    assert all(r["status"] == "pending" for r in recs)

    # Test idempotency: re-running does not duplicate pending items
    res2 = client.post(f"/api/students/{s1_id}/generate-recommendations")
    assert res2.status_code == 200
    recs2 = res2.json()
    assert len(recs2) == len(recs)


def test_recommendation_review_workflow_and_intervention_creation(setup_workflow_data):
    """Verify human-in-the-loop review approves recommendation and creates planned intervention."""
    data = setup_workflow_data
    cookie = login_as("wf_advisor")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    s1_id = data["student_1_id"]
    recs_res = client.get(f"/api/students/{s1_id}/recommendations")
    recs = recs_res.json()
    pending = [r for r in recs if r["status"] == "pending"]
    assert len(pending) >= 1
    rec_to_approve = pending[0]

    # Negative test: review without justification note rejected with 422
    neg_res = client.post(
        f"/api/recommendations/{rec_to_approve['id']}/review",
        json={"decision": "approved", "justification_note": "bad"}
    )
    assert neg_res.status_code == 422

    # Positive test: advisor approves with justification note
    justification = "Reviewed midterm indicators with student. Proceed with academic remediation."
    app_res = client.post(
        f"/api/recommendations/{rec_to_approve['id']}/review",
        json={"decision": "approved", "justification_note": justification}
    )
    assert app_res.status_code == 200
    review_data = app_res.json()
    assert review_data["decision"] == "approved"
    assert review_data["justification_note"] == justification

    # Negative test: cannot review again
    dup_res = client.post(
        f"/api/recommendations/{rec_to_approve['id']}/review",
        json={"decision": "rejected", "justification_note": "Should fail duplicate review"}
    )
    assert dup_res.status_code == 400

    # Verify intervention was automatically created in planned status
    inv_res = client.get(f"/api/students/{s1_id}/interventions")
    assert inv_res.status_code == 200
    invs = inv_res.json()
    matching = [i for i in invs if i["intervention_type_id"] == rec_to_approve["suggested_intervention_id"]]
    assert len(matching) >= 1
    created_inv = matching[0]
    assert created_inv["status"] == "planned"
    assert created_inv["notes"] == justification


def test_caseload_isolation_blocks_unauthorized_advisor(setup_workflow_data):
    """Verify advisor cannot see or review recommendations for students outside their caseload."""
    data = setup_workflow_data
    other_cookie = login_as("wf_other_adv")
    client.cookies.set(SESSION_COOKIE_NAME, other_cookie)

    s1_id = data["student_1_id"]  # assigned to wf_advisor, NOT wf_other_adv

    # Attempt to view recommendations
    res = client.get(f"/api/students/{s1_id}/recommendations")
    assert res.status_code == 403

    # Attempt to generate recommendations
    res2 = client.post(f"/api/students/{s1_id}/generate-recommendations")
    assert res2.status_code == 403


def test_intervention_outcome_tracking(setup_workflow_data):
    """Verify recording an outcome completes intervention and stores retention result."""
    data = setup_workflow_data
    cookie = login_as("wf_advisor")
    client.cookies.set(SESSION_COOKIE_NAME, cookie)

    s1_id = data["student_1_id"]
    inv_res = client.get(f"/api/students/{s1_id}/interventions")
    invs = inv_res.json()
    assert len(invs) >= 1
    target_inv = invs[0]

    # Record subsequent term outcome
    outcome_payload = {
        "retained_status": "retained",
        "next_term_enrolled": 6,
        "next_term_approved": 5,
        "next_term_grade": 14.5,
        "evaluation_notes": "Student improved study habits and cleared all semester 2 courses."
    }
    out_res = client.post(f"/api/interventions/{target_inv['id']}/outcome", json=outcome_payload)
    assert out_res.status_code == 200
    out_data = out_res.json()
    assert out_data["retained_status"] == "retained"
    assert out_data["next_term_approved"] == 5

    # Check that intervention status is now 'completed'
    inv_res_after = client.get(f"/api/students/{s1_id}/interventions")
    inv_after = next(i for i in inv_res_after.json() if i["id"] == target_inv["id"])
    assert inv_after["status"] == "completed"
    assert inv_after["outcome"]["retained_status"] == "retained"

    # Negative test: cannot record outcome twice
    dup_res = client.post(f"/api/interventions/{target_inv['id']}/outcome", json=outcome_payload)
    assert dup_res.status_code == 400


def test_case_notes_and_confidentiality_isolation(setup_workflow_data):
    """Verify confidential notes are restricted to counselors and hidden from advisors."""
    data = setup_workflow_data
    s1_id = data["student_1_id"]

    # 1. Advisor adds regular case note
    adv_cookie = login_as("wf_advisor")
    client.cookies.set(SESSION_COOKIE_NAME, adv_cookie)

    res_adv_note = client.post(
        f"/api/students/{s1_id}/notes",
        json={"title": "Academic Advising Check-in", "content": "Discussed course load adjustment.", "is_confidential": False}
    )
    assert res_adv_note.status_code == 200

    # Advisor attempting to add confidential note should be rejected with 403
    res_adv_conf = client.post(
        f"/api/students/{s1_id}/notes",
        json={"title": "Unauthorized Confidential Note", "content": "Advisor trying to make confidential note.", "is_confidential": True}
    )
    assert res_adv_conf.status_code == 403

    # 2. Counselor adds confidential note
    coun_cookie = login_as("wf_counselor")
    client.cookies.set(SESSION_COOKIE_NAME, coun_cookie)

    res_coun_note = client.post(
        f"/api/students/{s1_id}/notes",
        json={"title": "Psychological Evaluation", "content": "Sensitive personal wellness consultation details.", "is_confidential": True}
    )
    assert res_coun_note.status_code == 200

    # 3. Counselor views notes: should see BOTH regular and confidential notes
    coun_view = client.get(f"/api/students/{s1_id}/notes")
    assert coun_view.status_code == 200
    coun_notes = coun_view.json()
    titles = [n["title"] for n in coun_notes]
    assert "Academic Advising Check-in" in titles
    assert "Psychological Evaluation" in titles

    # 4. Advisor views notes: confidential note must be FILTERED OUT
    client.cookies.set(SESSION_COOKIE_NAME, adv_cookie)
    adv_view = client.get(f"/api/students/{s1_id}/notes")
    assert adv_view.status_code == 200
    adv_notes = adv_view.json()
    adv_titles = [n["title"] for n in adv_notes]
    assert "Academic Advising Check-in" in adv_titles
    assert "Psychological Evaluation" not in adv_titles
    assert all(not n["is_confidential"] for n in adv_notes)
