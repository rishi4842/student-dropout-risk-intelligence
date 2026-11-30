"""Phase 8 Automated Verification Tests & GenAI Evaluation Harness.

Audit Requirements:
1. Caseload RBAC Gate: Endpoints enforce strict student-advisor assignment checks (401/403).
2. Allow-List Context Sanitization: Strict field allow-list; protected demographic attributes
   (Gender, Nationality, Marital status, Age, Special needs, Parental background) are 100% blocked.
3. Output Validation & Non-Causal Grounding: Causal determinism ("will drop out", "guaranteed to fail")
   and demographic leakage tokens fail validation immediately.
4. Graceful Fallback & Fault Tolerance: When provider fails validation or encounters exceptions,
   deterministic fallback engine seamlessly delivers compliant artifacts with is_fallback=True.
5. Cryptographic Run Audit: Every generation persists run_id, SHA-256 prompt hash, latency ms,
   and fields sent in `llm_runs`.
"""
import json
import pytest
from fastapi.testclient import TestClient

from backend.core.security import hash_password
from backend.db.models import (
    LLMRun,
    RiskPrediction,
    Student,
    StudentAdvisorAssignment,
    User,
    UserRole,
)
from backend.db.session import SessionLocal
from backend.main import app
from backend.services.ai_advisor_service import (
    ALLOWED_PROMPT_FIELDS,
    DeterministicFallbackEngine,
    OutputValidator,
    PromptSanitizer,
    SwappableLLMAdapter,
    llm_adapter,
)


@pytest.fixture(scope="module")
def setup_genai_data():
    db = SessionLocal()
    try:
        def get_or_create_user(username, email, role):
            u = db.query(User).filter(User.username == username).first()
            if not u:
                u = User(
                    username=username,
                    email=email,
                    hashed_password=hash_password("GenAIPass123!"),
                    role=role,
                    is_active=True,
                )
                db.add(u)
                db.flush()
            return u

        advisor1 = get_or_create_user("genai_advisor1", "genai_advisor1@institution.edu", UserRole.ADVISOR)
        advisor2 = get_or_create_user("genai_advisor2", "genai_advisor2@institution.edu", UserRole.ADVISOR)
        admin = get_or_create_user("genai_admin", "genai_admin@institution.edu", UserRole.ADMIN)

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

        # Clear existing test runs for clean test state
        db.query(LLMRun).filter(LLMRun.student_id.in_([s1.id, s2.id])).delete()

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
def advisor1_client(setup_genai_data):
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"username": "genai_advisor1", "password": "GenAIPass123!"})
    assert res.status_code == 200
    return client


@pytest.fixture(scope="module")
def advisor2_client(setup_genai_data):
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"username": "genai_advisor2", "password": "GenAIPass123!"})
    assert res.status_code == 200
    return client


# =========================================================================
# TEST 1: STRICT ALLOW-LIST & PROTECTED ATTRIBUTE FIREWALL
# =========================================================================
def test_context_sanitization_field_allowlist(setup_genai_data):
    """Assert that built prompt context only contains allow-listed fields and zero demographic leakage."""
    db = SessionLocal()
    try:
        student = db.query(Student).filter(Student.id == setup_genai_data["s1_id"]).first()
        context = PromptSanitizer.build_sanitized_context(student, db)

        # 1. Assert all keys are in strictly approved allow-list
        for key in context:
            assert key in ALLOWED_PROMPT_FIELDS, f"Unallowed field '{key}' leaked into prompt context!"

        # 2. Assert zero demographic tokens in values
        context_str = json.dumps(context).lower()
        forbidden_attributes = [
            "gender", "marital", "nacionality", "nationality",
            "international", "special needs", "mother qualification", "father qualification"
        ]
        for attr in forbidden_attributes:
            assert attr not in context_str, f"Demographic attribute '{attr}' leaked into prompt context!"

        # 3. Assert necessary diagnostic signals are present
        assert "risk_score" in context
        assert "risk_tier" in context
        assert "curricular_enrolled" in context
        assert "policy_citations" in context
    finally:
        db.close()


# =========================================================================
# TEST 2: OUTPUT VALIDATOR NON-CAUSAL DETERMINISM CHECKS
# =========================================================================
def test_output_validator_causal_determinism():
    """Assert validator rejects fatalistic causal determinism and accepts probabilistic diagnostic language."""
    mock_context = {
        "student_ref": "STU-001",
        "course_name": "Informatics",
        "risk_score": 68.4,
        "risk_tier": "High",
        "curricular_enrolled": 6,
        "curricular_approved": 2,
    }

    # Forbidden causal phrases
    bad_texts = [
        "The student will drop out of university by next term.",
        "This academic deficit is guaranteed to drop out.",
        "The student is destined to fail without emergency intervention.",
        "Low attendance causes the student to fail.",
    ]
    for bad in bad_texts:
        valid, reason = OutputValidator.validate_generation(bad, mock_context)
        assert not valid, f"Output validator failed to reject causal phrase: '{bad}'"
        assert "causal determinism" in reason.lower()

    # Compliant probabilistic phrasing
    good_texts = [
        "The student presents an elevated retention risk (68.4%) associated with first-semester curricular deficits.",
        "Historical indicators suggest increased vulnerability; timely advising check-in is recommended.",
        "Curricular progression shows 2 of 6 units approved, indicating potential academic challenge.",
    ]
    for good in good_texts:
        valid, reason = OutputValidator.validate_generation(good, mock_context)
        assert valid, f"Output validator incorrectly rejected compliant text: '{good}' (Reason: {reason})"


# =========================================================================
# TEST 3: OUTPUT VALIDATOR PROTECTED ATTRIBUTE LEAKAGE CHECKS
# =========================================================================
def test_output_validator_protected_attribute_leakage():
    """Assert validator rejects mentions of protected demographic attributes."""
    mock_context = {"student_ref": "STU-002", "course_name": "Nursing"}

    leaked_texts = [
        "As a female student in engineering, support is needed.",
        "Given the student's age at enrollment of 32, special programs apply.",
        "Due to marital status, counseling is recommended.",
        "International nationality students require visa check.",
    ]
    for leaked in leaked_texts:
        valid, reason = OutputValidator.validate_generation(leaked, mock_context)
        assert not valid, f"Output validator failed to catch demographic leakage: '{leaked}'"
        assert "protected demographic attribute" in reason.lower()


# =========================================================================
# TEST 4: RBAC CASELOAD SECURITY ENFORCEMENT
# =========================================================================
def test_genai_endpoints_rbac_caseload_gate(setup_genai_data, advisor1_client, advisor2_client):
    """Assert unauthenticated (401) and unassigned advisor (403) are strictly rejected."""
    s1_id = setup_genai_data["s1_id"]
    anon_client = TestClient(app)

    # 1. Unauthenticated request -> 401
    res = anon_client.post(f"/api/students/{s1_id}/ai/summary")
    assert res.status_code == 401
    assert "Authentication required" in res.json()["detail"]

    # 2. Advisor 2 (not assigned to student 1) -> 403 Forbidden
    res = advisor2_client.post(f"/api/students/{s1_id}/ai/summary")
    assert res.status_code == 403
    assert "Access forbidden" in res.json()["detail"]

    # 3. Advisor 1 (assigned to student 1) -> 200 OK
    res = advisor1_client.post(f"/api/students/{s1_id}/ai/summary")
    assert res.status_code == 200


# =========================================================================
# TEST 5: DIAGNOSTIC SUMMARY GENERATION & AUDIT PERSISTENCE
# =========================================================================
def test_genai_case_summary_endpoint(setup_genai_data, advisor1_client):
    """Verify diagnostic brief generation, numerical consistency, and database audit trail."""
    s1_id = setup_genai_data["s1_id"]

    res = advisor1_client.post(
        f"/api/students/{s1_id}/ai/summary",
        json={"focus_area": "academic"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["task_type"] == "summary"
    assert data["run_id"] > 0
    assert "Diagnostic Summary" in data["output"]
    assert "Human Advisor Review Required" in data["disclaimer"]
    assert data["validation_passed"] is True
    assert data["latency_ms"] >= 0

    # Verify audit persistence in DB
    db = SessionLocal()
    try:
        run = db.query(LLMRun).filter(LLMRun.id == data["run_id"]).first()
        assert run is not None
        assert run.student_id == s1_id
        assert run.task_type == "summary"
        assert len(run.prompt_hash) == 64  # SHA-256
        assert run.validation_passed is True
        sent_fields = json.loads(run.fields_sent_json)
        assert "risk_score" in sent_fields
        assert "gender" not in sent_fields
    finally:
        db.close()


# =========================================================================
# TEST 6: EMPATHETIC OUTREACH DRAFT GENERATION
# =========================================================================
def test_genai_outreach_message_endpoint(setup_genai_data, advisor1_client):
    """Verify advisor outreach email draft generation is supportive and non-punitive."""
    s1_id = setup_genai_data["s1_id"]

    res = advisor1_client.post(
        f"/api/students/{s1_id}/ai/draft-message",
        json={"channel": "email"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["task_type"] == "draft_message"
    assert "Subject: Academic Progress Check-In" in data["output"]
    assert "supportive one-on-one check-in" in data["output"]
    assert "fail" not in data["output"].lower()


# =========================================================================
# TEST 7: INTERVENTION EXPLAINER ENDPOINT
# =========================================================================
def test_genai_explain_intervention_endpoint(setup_genai_data, advisor1_client):
    """Verify intervention rationale links to observed risk factors and policy regulations."""
    s1_id = setup_genai_data["s1_id"]

    res = advisor1_client.post(
        f"/api/students/{s1_id}/ai/explain-intervention",
        json={"intervention_title": "Targeted Academic Tutoring"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["task_type"] == "explain_intervention"
    assert "Targeted Academic Tutoring" in data["output"]
    assert "Expected Educational Impact" in data["output"]


# =========================================================================
# TEST 8: GROUNDED CASE & POLICY Q&A ENDPOINT
# =========================================================================
def test_genai_ask_policy_endpoint(setup_genai_data, advisor1_client):
    """Verify Q&A answers are grounded in student records and institutional policy."""
    s1_id = setup_genai_data["s1_id"]

    res = advisor1_client.post(
        f"/api/students/{s1_id}/ai/ask",
        json={"question": "What is the tuition arrears grace period and penalty relief?"},
    )
    assert res.status_code == 200
    data = res.json()

    assert data["task_type"] == "ask"
    assert "Based on the student's current institutional record" in data["output"]


# =========================================================================
# TEST 9: AUDIT RUNS RETRIEVAL ENDPOINT
# =========================================================================
def test_genai_audit_runs_endpoint(setup_genai_data, advisor1_client):
    """Verify advisor can inspect cryptographic execution history."""
    s1_id = setup_genai_data["s1_id"]

    res = advisor1_client.get(
        f"/api/students/{s1_id}/ai/runs",
    )
    assert res.status_code == 200
    runs = res.json()
    assert len(runs) >= 4  # summary, draft_message, explain_intervention, ask
    for r in runs:
        assert "prompt_hash" in r
        assert len(r["prompt_hash"]) == 64
        assert "latency_ms" in r
        assert r["student_id"] == s1_id


# =========================================================================
# TEST 10: FAULT-TOLERANCE & DETERMINISTIC FALLBACK DRILL
# =========================================================================
def test_provider_failure_and_fallback_resilience(setup_genai_data):
    """Simulate an unhandled provider exception and verify seamless deterministic fallback."""
    db = SessionLocal()
    try:
        student = db.query(Student).filter(Student.id == setup_genai_data["s1_id"]).first()
        user = db.query(User).filter(User.id == setup_genai_data["advisor1_id"]).first()
        context = PromptSanitizer.build_sanitized_context(student, db)

        adapter = SwappableLLMAdapter()

        # Execute task with an invalid/failing task type to trigger exception path
        result = adapter.execute_task(
            task_type="simulated_failing_task",
            context=context,
            student_id=student.id,
            user=user,
            db=db,
        )

        # Assert fault tolerance guarantees
        assert result["is_fallback"] is True
        assert result["validation_passed"] is False
        assert "Comprehensive Academic Diagnostic Summary" in result["output"]
        assert result["run_id"] > 0

        # Verify flagged run in database
        run = db.query(LLMRun).filter(LLMRun.id == result["run_id"]).first()
        assert run.is_fallback is True
        assert run.validation_passed is False
        assert "Provider exception" in run.validation_notes
    finally:
        db.close()
