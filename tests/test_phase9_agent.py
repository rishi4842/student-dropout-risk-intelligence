"""Phase 9 Automated Verification Tests & Controlled Agent Evaluation Harness.

Audit Requirements:
1. Fixed 8-Step Execution: Agent follows exact deterministic 8-step sequencer in plain code.
2. Zero Autonomous Action: Agent holds NO write permission except creating a draft ActionPlan
   with status 'pending_review'. It CANNOT self-approve or create active interventions directly.
3. RBAC Caseload Isolation: Unauthenticated requests (401) and unassigned advisors (403) are blocked.
4. Mandatory Advisor Review Gate: Approved items trigger verified Intervention records in 'planned' state;
   declined items create no interventions. Justification notes (<5 chars) are strictly rejected.
5. Full Auditability: Every run and atomic step is immutably logged with inputs, outputs, and timestamps.
"""
import json
import pytest
from fastapi.testclient import TestClient

from backend.core.security import hash_password
from backend.db.models import (
    ActionPlan,
    AgentRun,
    AgentStep,
    Intervention,
    Student,
    StudentAdvisorAssignment,
    User,
    UserRole,
)
from backend.db.session import SessionLocal
from backend.main import app
from backend.services.agent_orchestrator import ControlledAgentOrchestrator


@pytest.fixture(scope="module")
def setup_agent_data():
    db = SessionLocal()
    try:
        def get_or_create_user(username, email, role):
            u = db.query(User).filter(User.username == username).first()
            if not u:
                u = User(
                    username=username,
                    email=email,
                    hashed_password=hash_password("AgentPass123!"),
                    role=role,
                    is_active=True,
                )
                db.add(u)
                db.flush()
            return u

        advisor1 = get_or_create_user("agent_adv1", "agent_adv1@institution.edu", UserRole.ADVISOR)
        advisor2 = get_or_create_user("agent_adv2", "agent_adv2@institution.edu", UserRole.ADVISOR)
        admin = get_or_create_user("agent_admin", "agent_admin@institution.edu", UserRole.ADMIN)

        students = db.query(Student).order_by(Student.id.asc()).limit(2).all()
        s1 = students[0]
        s2 = students[1]

        # Assign s1 to advisor1 ONLY (without wiping system/demo advisor assignments)
        db.query(StudentAdvisorAssignment).filter(
            StudentAdvisorAssignment.student_id == s1.id,
            StudentAdvisorAssignment.advisor_user_id.in_([advisor1.id, advisor2.id])
        ).delete()
        assignment = StudentAdvisorAssignment(student_id=s1.id, advisor_user_id=advisor1.id)
        db.add(assignment)

        # Clear existing agent records for clean test state
        for p in db.query(ActionPlan).filter(ActionPlan.student_id == s1.id).all():
            db.delete(p)
        for r in db.query(AgentRun).filter(AgentRun.student_id == s1.id).all():
            db.delete(r)

        db.commit()

        yield {
            "advisor1_id": advisor1.id,
            "advisor2_id": advisor2.id,
            "admin_id": admin.id,
            "s1_id": s1.id,
            "s2_id": s2.id,
        }
    finally:
        db.close()


@pytest.fixture(scope="module")
def advisor1_client(setup_agent_data):
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"username": "agent_adv1", "password": "AgentPass123!"})
    assert res.status_code == 200
    return client


@pytest.fixture(scope="module")
def advisor2_client(setup_agent_data):
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"username": "agent_adv2", "password": "AgentPass123!"})
    assert res.status_code == 200
    return client


# =========================================================================
# TEST 1: RBAC & CASELOAD AUTHORIZATION GATE
# =========================================================================
def test_agent_rbac_caseload_enforcement(setup_agent_data, advisor1_client, advisor2_client):
    """Assert unauthenticated (401) and unassigned advisor (403) cannot trigger the agent."""
    s1_id = setup_agent_data["s1_id"]
    anon_client = TestClient(app)

    # 1. Unauthenticated -> 401
    res = anon_client.post(f"/api/students/{s1_id}/agent/prepare-plan")
    assert res.status_code == 401

    # 2. Advisor 2 (not assigned to s1) -> 403 Forbidden
    res = advisor2_client.post(f"/api/students/{s1_id}/agent/prepare-plan")
    assert res.status_code == 403
    assert "Access forbidden" in res.json()["detail"]


# =========================================================================
# TEST 2: FIXED 8-STEP SEQUENCE & DETERMINISTIC RUN TRACE
# =========================================================================
def test_agent_fixed_8_step_sequence(setup_agent_data, advisor1_client):
    """Verify that agent executes all 8 deterministic steps and persists trace."""
    s1_id = setup_agent_data["s1_id"]

    res = advisor1_client.post(f"/api/students/{s1_id}/agent/prepare-plan")
    assert res.status_code == 200
    data = res.json()

    assert data["total_steps"] == 8
    assert data["status"] == "pending_review"
    assert len(data["items"]) >= 1
    assert "Human Advisor Review Gate Required" in data["disclaimer"]

    # Verify run and all 8 steps in DB
    db = SessionLocal()
    try:
        run = db.query(AgentRun).filter(AgentRun.id == data["run_id"]).first()
        assert run is not None
        assert run.status == "completed"
        assert run.total_steps == 8
        assert len(run.steps) == 8

        expected_step_names = [
            "LOAD_STUDENT_CONTEXT",
            "READ_LATEST_PREDICTION",
            "READ_SHAP_FACTORS",
            "RETRIEVE_POLICIES",
            "CHECK_ELIGIBILITY",
            "DRAFT_ACTION_PLAN",
            "SAVE_PENDING_PLAN",
            "STOP_AND_NOTIFY",
        ]
        for idx, step in enumerate(run.steps):
            assert step.step_number == idx + 1
            assert step.step_name == expected_step_names[idx]
            assert step.status == "completed"
            assert len(step.input_summary) > 0
            assert len(step.output_summary) > 0
    finally:
        db.close()


# =========================================================================
# TEST 3: ZERO AUTONOMOUS WRITE INVARIANT
# =========================================================================
def test_agent_zero_autonomous_action_guarantee(setup_agent_data):
    """Verify the agent creates draft ActionPlans strictly in 'pending_review' with zero active interventions."""
    db = SessionLocal()
    try:
        s1_id = setup_agent_data["s1_id"]
        plans = db.query(ActionPlan).filter(ActionPlan.student_id == s1_id).all()
        assert len(plans) >= 1
        for p in plans:
            # Plan must be pending review
            assert p.status == "pending_review"

        # Interventions must not be created until authorized human review
        invs = db.query(Intervention).filter(
            Intervention.student_id == s1_id,
            Intervention.notes.like("%ActionPlan%")
        ).all()
        assert len(invs) == 0, "Security violation: agent created autonomous interventions before review!"
    finally:
        db.close()


# =========================================================================
# TEST 4: ADVISOR REVIEW GATE & VERIFIED INTERVENTION CREATION
# =========================================================================
def test_action_plan_review_gate(setup_agent_data, advisor1_client):
    """Verify human review gate creates interventions on approval and enforces 5-char justification note."""
    s1_id = setup_agent_data["s1_id"]

    # Get latest action plan
    res = advisor1_client.get(f"/api/students/{s1_id}/agent/action-plans")
    assert res.status_code == 200
    plans = res.json()
    assert len(plans) >= 1
    plan_id = plans[0]["id"]

    # 1. Reject note under 5 characters
    res = advisor1_client.post(
        f"/api/action-plans/{plan_id}/review",
        json={
            "decision": "approved",
            "justification_note": "ok",  # too short
        },
    )
    assert res.status_code == 422 or res.status_code == 400

    # 2. Valid Approval with Mandatory Justification
    res = advisor1_client.post(
        f"/api/action-plans/{plan_id}/review",
        json={
            "decision": "approved",
            "justification_note": "Reviewed student academic deficit; approved peer tutoring and payment plan as grounded.",
        },
    )
    assert res.status_code == 200
    review_res = res.json()
    assert review_res["status"] == "approved"
    assert review_res["created_interventions_count"] >= 1

    # Verify that real Intervention records were created in 'planned' state
    db = SessionLocal()
    try:
        invs = db.query(Intervention).filter(
            Intervention.student_id == s1_id,
            Intervention.notes.like(f"%ActionPlan #{plan_id}%")
        ).all()
        assert len(invs) == review_res["created_interventions_count"]
        for inv in invs:
            assert inv.status == "planned"
            assert inv.assigned_by_user_id == setup_agent_data["advisor1_id"]

        # Verify plan status updated in database
        updated_plan = db.query(ActionPlan).filter(ActionPlan.id == plan_id).first()
        assert updated_plan.status == "approved"
        assert updated_plan.reviewer_user_id == setup_agent_data["advisor1_id"]
    finally:
        db.close()


# =========================================================================
# TEST 5: STEP TRACE ENDPOINT INSPECTION
# =========================================================================
def test_agent_run_trace_endpoint(setup_agent_data, advisor1_client):
    """Verify execution trace inspection endpoint returns structured 8-step breakdown."""
    s1_id = setup_agent_data["s1_id"]

    res = advisor1_client.get(f"/api/students/{s1_id}/agent/action-plans")
    assert res.status_code == 200
    plan = res.json()[0]
    run_id = plan["agent_run_id"]

    res = advisor1_client.get(f"/api/agent/runs/{run_id}")
    assert res.status_code == 200
    trace = res.json()

    assert trace["id"] == run_id
    assert trace["status"] == "completed"
    assert trace["total_steps"] == 8
    assert len(trace["steps"]) == 8
    assert trace["steps"][0]["step_name"] == "LOAD_STUDENT_CONTEXT"
    assert trace["steps"][7]["step_name"] == "STOP_AND_NOTIFY"
