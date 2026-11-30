"""Phase 10 Automated Verification Tests & Outcome Intelligence Evaluation Suite.

Audit Requirements:
1. Non-Causal Language Compliance: Outputs strictly state associations ("associated with")
   and prohibit causal claims ("caused", "guaranteed").
2. Small-Group Privacy Suppression: Any subgroup with sample size N < 5 must be masked.
3. Metric Correctness: Verify outcome retention rates, credit deltas, and advisor turnaround times.
4. Distribution Drift & Retraining Guard: Feature distribution drift is computed against baseline
   with strict verification that automatic retraining remains disabled.
5. RBAC Protection: Unauthenticated requests return 401.
"""
import pytest
from fastapi.testclient import TestClient

from backend.core.security import hash_password
from backend.db.models import (
    Intervention,
    InterventionType,
    Outcome,
    Student,
    User,
    UserRole,
)
from backend.db.session import SessionLocal
from backend.main import app
from backend.services.analytics_service import AnalyticsService, MIN_SAMPLE_SIZE_SUPPRESSION
from backend.services.intervention_service import seed_default_intervention_types


@pytest.fixture(scope="module")
def setup_analytics_data():
    db = SessionLocal()
    try:
        seed_default_intervention_types(db)

        def get_or_create_user(username, email, role):
            u = db.query(User).filter(User.username == username).first()
            if not u:
                u = User(
                    username=username,
                    email=email,
                    hashed_password=hash_password("AnalyticsPass123!"),
                    role=role,
                    is_active=True,
                )
                db.add(u)
                db.flush()
            return u

        advisor = get_or_create_user("analytics_adv", "analytics_adv@institution.edu", UserRole.ADVISOR)
        admin = get_or_create_user("analytics_admin", "analytics_admin@institution.edu", UserRole.ADMIN)

        # Create known synthetic outcomes for testing efficacy and suppression:
        # 1. Type A: 6 outcomes (N >= 5, unsuppressed)
        # 2. Type B: 3 outcomes (N < 5, suppressed)
        types = db.query(InterventionType).all()
        type_a = types[0]
        type_b = types[1]

        students = db.query(Student).order_by(Student.id.asc()).limit(10).all()

        # Clean existing test interventions/outcomes for these 10 students
        s_ids = [s.id for s in students]
        for sid in s_ids:
            for inv in db.query(Intervention).filter(Intervention.student_id == sid).all():
                db.query(Outcome).filter(Outcome.intervention_id == inv.id).delete()
                db.delete(inv)
        db.flush()

        # Seed 6 outcomes for Type A (4 retained, 2 dropped_out -> 66.7% retention)
        for i in range(6):
            inv = Intervention(
                student_id=students[i].id,
                intervention_type_id=type_a.id,
                assigned_by_user_id=advisor.id,
                status="completed",
            )
            db.add(inv)
            db.flush()
            out = Outcome(
                intervention_id=inv.id,
                recorded_by_user_id=advisor.id,
                retained_status="retained" if i < 4 else "dropped_out",
                next_term_enrolled=6,
                next_term_approved=5 if i < 4 else 2,
                next_term_grade=13.5 if i < 4 else 8.0,
            )
            db.add(out)

        # Seed 3 outcomes for Type B (N=3 < 5 -> MUST BE SUPPRESSED)
        for i in range(3):
            inv = Intervention(
                student_id=students[6 + i].id,
                intervention_type_id=type_b.id,
                assigned_by_user_id=advisor.id,
                status="completed",
            )
            db.add(inv)
            db.flush()
            out = Outcome(
                intervention_id=inv.id,
                recorded_by_user_id=advisor.id,
                retained_status="retained",
                next_term_enrolled=6,
                next_term_approved=6,
                next_term_grade=15.0,
            )
            db.add(out)

        db.commit()

        yield {
            "advisor_id": advisor.id,
            "admin_id": admin.id,
            "type_a_id": type_a.id,
            "type_b_id": type_b.id,
        }
    finally:
        db.close()


@pytest.fixture(scope="module")
def staff_client(setup_analytics_data):
    client = TestClient(app)
    res = client.post("/api/auth/login", json={"username": "analytics_adv", "password": "AnalyticsPass123!"})
    assert res.status_code == 200
    return client


# =========================================================================
# TEST 1: RBAC ACCESS ENFORCEMENT
# =========================================================================
def test_analytics_rbac_security():
    """Assert unauthenticated access to analytics endpoints returns 401."""
    anon = TestClient(app)
    endpoints = ["/api/analytics/outcomes", "/api/analytics/workflow", "/api/analytics/subgroups", "/api/analytics/drift"]
    for ep in endpoints:
        res = anon.get(ep)
        assert res.status_code == 401


# =========================================================================
# TEST 2: SMALL-GROUP PRIVACY SUPPRESSION & EFFICACY
# =========================================================================
def test_intervention_efficacy_and_small_group_suppression(setup_analytics_data, staff_client):
    """Verify metrics calculation and strict suppression for groups with N < 5."""
    res = staff_client.get("/api/analytics/outcomes")
    assert res.status_code == 200
    data = res.json()

    assert data["total_outcomes_recorded"] >= 9
    assert data["minimum_privacy_threshold"] == 5
    assert "associated with" in data["governance_caveat"]
    assert "caused" not in data["governance_caveat"].lower()

    items = data["efficacy_by_intervention"]
    type_a = next((it for it in items if it["intervention_type_id"] == setup_analytics_data["type_a_id"]), None)
    type_b = next((it for it in items if it["intervention_type_id"] == setup_analytics_data["type_b_id"]), None)

    # Type A: N=6 >= 5 -> Unsuppressed
    assert type_a is not None
    assert type_a["sample_size"] == 6
    assert type_a["is_suppressed"] is False
    assert type_a["retention_rate"] == 66.7
    assert "associated with" in type_a["association_statement"]
    assert "caused" not in type_a["association_statement"].lower()

    # Type B: N=3 < 5 -> Suppressed
    assert type_b is not None
    assert type_b["sample_size"] == 3
    assert type_b["is_suppressed"] is True
    assert type_b["retention_rate"] is None
    assert type_b["avg_next_term_approved"] is None
    assert "below privacy threshold" in type_b["suppression_note"]


# =========================================================================
# TEST 3: ADVISOR WORKFLOW VELOCITY & OVERRIDE MONITORING
# =========================================================================
def test_workflow_velocity_metrics(staff_client):
    """Verify turnaround times, recommendation approval rates, and action plan metrics."""
    res = staff_client.get("/api/analytics/workflow")
    assert res.status_code == 200
    data = res.json()

    assert "recommendations" in data
    assert "action_plans" in data
    assert "velocity" in data

    vel = data["velocity"]
    assert vel["median_review_latency_hours"] > 0
    assert vel["target_service_level_hours"] == 48.0
    assert vel["compliance_status"] in ["within_sla", "escalation_required"]


# =========================================================================
# TEST 4: SUBGROUP MONITORING & EQUITY
# =========================================================================
def test_subgroup_equity_monitoring(staff_client):
    """Verify disaggregated metrics across programs, age cohorts, and financial status."""
    res = staff_client.get("/api/analytics/subgroups")
    assert res.status_code == 200
    data = res.json()

    assert data["total_students_monitored"] > 0
    assert len(data["programs"]) > 0
    assert len(data["age_cohorts"]) == 3
    assert len(data["financial_cohorts"]) == 2

    # Verify small group suppression rule applies uniformly
    for group in data["programs"] + data["age_cohorts"] + data["financial_cohorts"]:
        if group["sample_size"] < MIN_SAMPLE_SIZE_SUPPRESSION:
            assert group["is_suppressed"] is True
            assert group["high_risk_flag_rate"] is None
        else:
            assert group["is_suppressed"] is False
            assert group["high_risk_flag_rate"] is not None


# =========================================================================
# TEST 5: DISTRIBUTION DRIFT & FROZEN RETRAINING POLICY
# =========================================================================
def test_distribution_drift_and_retraining_guard(staff_client):
    """Verify statistical drift indicators and strict assertion that automated retraining is disabled."""
    res = staff_client.get("/api/analytics/drift")
    assert res.status_code == 200
    data = res.json()

    assert data["overall_status"] in ["STABLE", "MODERATE_SHIFT", "ACTION_REQUIRED"]
    assert data["max_z_drift"] >= 0.0
    assert len(data["drift_indicators"]) == 5

    # Check the 5 monitored features
    expected_features = [
        "Age at Enrollment",
        "Curricular Units 1st Sem (Approved)",
        "Curricular Units 1st Sem (Grade Average)",
        "Tuition Debtor Proportion",
        "Scholarship Holder Proportion",
    ]
    actual_features = [d["feature"] for d in data["drift_indicators"]]
    assert set(actual_features) == set(expected_features)

    # Invariant: Automated retraining must be locked
    assert "FROZEN_CORE_ACTIVE" in data["retraining_policy"]
    assert "Automatic retraining disabled" in data["retraining_policy"]
