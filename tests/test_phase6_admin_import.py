"""Phase 6 Automated Verification Tests: SIS Data Import, Admin Caseload, and Demographic Fairness Governance."""
import io
import json
import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from backend.core.artifacts import artifacts
from backend.core.security import hash_password
from backend.db.models import (FairnessReport, ImportBatch, ModelVersion,
                               Student, User, UserRole, UserSession)
from backend.db.session import SessionLocal
from backend.main import app
from scripts.backup_db import backup_database
from scripts.restore_db import restore_database


@pytest.fixture(scope="module")
def client():
    return TestClient(app)


@pytest.fixture(scope="module")
def admin_cookie(client: TestClient):
    """Obtain session cookie for administrator."""
    db = SessionLocal()
    admin = db.query(User).filter(User.username == "admin").first()
    if not admin:
        admin = User(
            username="admin",
            email="admin@institution.edu",
            hashed_password=hash_password("admin_pass"),
            role=UserRole.ADMIN,
            is_active=True
        )
        db.add(admin)
        db.commit()
    db.close()

    res = client.post("/api/auth/login", json={"username": "admin", "password": "secure_admin_password_2026"})
    if res.status_code != 200:
        # Fallback if password differed
        db = SessionLocal()
        admin = db.query(User).filter(User.username == "admin").first()
        admin.hashed_password = hash_password("admin123")
        db.commit()
        db.close()
        res = client.post("/api/auth/login", json={"username": "admin", "password": "admin123"})
    assert res.status_code == 200
    return res.cookies


@pytest.fixture(scope="module")
def advisor_cookie(client: TestClient):
    """Obtain session cookie for advisor."""
    res = client.post("/api/auth/login", json={"username": "advisor1", "password": "secure_advisor_password_2026"})
    if res.status_code != 200:
        db = SessionLocal()
        adv = db.query(User).filter(User.username == "advisor1").first()
        adv.hashed_password = hash_password("advisor123")
        db.commit()
        db.close()
        res = client.post("/api/auth/login", json={"username": "advisor1", "password": "advisor123"})
    assert res.status_code == 200
    return res.cookies


def _create_sample_csv(rows_data, delimiter=";") -> io.BytesIO:
    """Helper to format in-memory CSV buffer."""
    if not rows_data:
        return io.BytesIO(b"")
    headers = list(rows_data[0].keys())
    lines = [delimiter.join(headers)]
    for r in rows_data:
        lines.append(delimiter.join(str(r[h]) for h in headers))
    return io.BytesIO("\n".join(lines).encode("utf-8"))


def test_import_validate_csv_success(client: TestClient, admin_cookie):
    """Verify dry-run CSV validation accepts valid student rows."""
    early_features = artifacts["early"].features
    valid_row = {f: 1 for f in early_features}
    valid_row["Age at enrollment"] = 20
    valid_row["Admission grade"] = 125.5
    valid_row["Previous qualification (grade)"] = 120.0
    valid_row["Curricular units 1st sem (enrolled)"] = 5
    valid_row["Curricular units 1st sem (evaluations)"] = 5
    valid_row["Curricular units 1st sem (approved)"] = 4
    valid_row["Curricular units 1st sem (grade)"] = 14.5

    csv_buf = _create_sample_csv([valid_row, valid_row])
    res = client.post(
        "/api/imports/validate",
        files={"file": ("test_cohort.csv", csv_buf, "text/csv")},
        cookies=admin_cookie
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_rows"] == 2
    assert data["valid_rows"] == 2
    assert data["invalid_rows"] == 0
    assert data["is_ready_for_import"] is True
    assert len(data["errors"]) == 0


def test_import_validate_csv_range_constraints(client: TestClient, admin_cookie):
    """Verify CSV validation rejects invalid age, out-of-range grade, and approved > enrolled."""
    early_features = artifacts["early"].features
    bad_row = {f: 1 for f in early_features}
    bad_row["Age at enrollment"] = 140  # Invalid age > 100
    bad_row["Curricular units 1st sem (grade)"] = 25.0  # Invalid grade > 20
    bad_row["Curricular units 1st sem (enrolled)"] = 4
    bad_row["Curricular units 1st sem (evaluations)"] = 4
    bad_row["Curricular units 1st sem (approved)"] = 6  # Approved > enrolled

    csv_buf = _create_sample_csv([bad_row])
    res = client.post(
        "/api/imports/validate",
        files={"file": ("invalid_cohort.csv", csv_buf, "text/csv")},
        cookies=admin_cookie
    )
    assert res.status_code == 200
    data = res.json()
    assert data["total_rows"] == 1
    assert data["valid_rows"] == 0
    assert data["invalid_rows"] == 1
    assert data["is_ready_for_import"] is False
    assert len(data["errors"]) > 0


def test_import_validate_csv_missing_headers(client: TestClient, admin_cookie):
    """Verify validation flags missing required feature headers."""
    csv_buf = io.BytesIO(b"Course;Age at enrollment\n9119;20\n")
    res = client.post(
        "/api/imports/validate",
        files={"file": ("incomplete.csv", csv_buf, "text/csv")},
        cookies=admin_cookie
    )
    assert res.status_code == 200
    data = res.json()
    assert data["is_ready_for_import"] is False
    assert data["errors"][0]["row_number"] == 0
    assert "Missing" in data["errors"][0]["error"]


def test_import_upload_bulk_ingestion(client: TestClient, admin_cookie, advisor_cookie):
    """Verify admin can ingest students, assign predictions, and record batch."""
    # Advisors cannot upload
    early_features = artifacts["early"].features
    valid_row = {f: 1 for f in early_features}
    valid_row["Course"] = 9119
    valid_row["Age at enrollment"] = 22
    valid_row["Admission grade"] = 130.0
    valid_row["Previous qualification (grade)"] = 125.0
    valid_row["Curricular units 1st sem (enrolled)"] = 6
    valid_row["Curricular units 1st sem (evaluations)"] = 6
    valid_row["Curricular units 1st sem (approved)"] = 5
    valid_row["Curricular units 1st sem (grade)"] = 13.0

    csv_buf = _create_sample_csv([valid_row])
    adv_res = client.post(
        "/api/imports/upload",
        files={"file": ("ingest.csv", csv_buf, "text/csv")},
        cookies=advisor_cookie
    )
    assert adv_res.status_code == 403

    # Admin upload succeeds
    csv_buf.seek(0)
    admin_res = client.post(
        "/api/imports/upload",
        files={"file": ("ingest.csv", csv_buf, "text/csv")},
        cookies=admin_cookie
    )
    assert admin_res.status_code == 200
    batch_data = admin_res.json()
    assert batch_data["batch_ref"].startswith("BATCH-")
    assert batch_data["valid_rows"] == 1
    assert batch_data["status"] == "completed"

    # Verify batch is listed in /api/imports/batches
    batches_res = client.get("/api/imports/batches", cookies=admin_cookie)
    assert batches_res.status_code == 200
    batches = batches_res.json()
    assert any(b["batch_ref"] == batch_data["batch_ref"] for b in batches)


def test_governance_fairness_report_api(client: TestClient, admin_cookie):
    """Verify fairness endpoint computes disparate impact ratios and persists report."""
    res = client.get("/api/governance/fairness?tag=early", cookies=admin_cookie)
    assert res.status_code == 200
    data = res.json()
    assert data["tag"] == "early"
    assert data["model_version"] == "xgboost_early_v1.0"
    assert "metrics" in data
    assert len(data["metrics"]) > 0

    # Check that demographic cohorts and 4/5ths compliance are present
    features_present = {m["feature"] for m in data["metrics"]}
    assert "Gender" in features_present
    assert "Daytime/evening attendance" in features_present
    assert "Scholarship holder" in features_present

    # Verify report is stored in database
    db = SessionLocal()
    report = db.query(FairnessReport).filter(FairnessReport.id == data["report_id"]).first()
    assert report is not None
    assert report.tag == "early"
    db.close()


def test_admin_user_management(client: TestClient, admin_cookie):
    """Verify admin listing, toggle active, and advisor caseload endpoints."""
    # List advisors with caseload
    adv_res = client.get("/api/admin/advisors", cookies=admin_cookie)
    assert adv_res.status_code == 200
    advisors = adv_res.json()
    assert len(advisors) >= 1
    assert "caseload_count" in advisors[0]

    # Toggle active on advisor
    target_id = advisors[0]["id"]
    initial_active = advisors[0]["is_active"]
    toggle_res = client.post(f"/api/admin/users/{target_id}/toggle-active", cookies=admin_cookie)
    assert toggle_res.status_code == 200
    assert toggle_res.json()["is_active"] is not initial_active

    # Revert toggle
    revert_res = client.post(f"/api/admin/users/{target_id}/toggle-active", cookies=admin_cookie)
    assert revert_res.status_code == 200
    assert revert_res.json()["is_active"] is initial_active


def test_backup_and_restore_cycle(tmp_path):
    """Verify backup creation and disaster recovery restore with exact parity check."""
    backup_file = backup_database(dest_dir=tmp_path)
    assert backup_file.exists()

    success = restore_database(backup_file, run_parity_drill=True)
    assert success is True
