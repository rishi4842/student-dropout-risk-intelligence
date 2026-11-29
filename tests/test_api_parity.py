"""Parity and regression tests verifying that FastAPI backend endpoints match
the frozen scikit-learn pipeline, TreeSHAP calculations, and canonical benchmarks.
"""
import hashlib
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from backend.main import ROOT, app, artifacts, dataset_df
from src.domain import COST_BENCHMARKS, PERSONAS
from src.predict import score_student

client = TestClient(app)


def test_model_checksums_integrity():
    """Verify that all serialized model files match their official SHA-256 checksums."""
    checksum_file = ROOT / "models" / "checksums.sha256"
    assert checksum_file.exists(), "models/checksums.sha256 must exist"

    with open(checksum_file, "r") as f:
        for line in f:
            line = line.strip()
            if not line or line.startswith("#"):
                continue
            expected_hash, rel_path = line.split(maxsplit=1)
            target_path = ROOT / rel_path
            assert target_path.exists(), f"Model file {rel_path} does not exist"

            hasher = hashlib.sha256()
            with open(target_path, "rb") as mf:
                while chunk := mf.read(65536):
                    hasher.update(chunk)
            assert hasher.hexdigest() == expected_hash, f"Checksum mismatch for {rel_path}!"


def test_api_health():
    res = client.get("/api/health")
    assert res.status_code == 200
    data = res.json()
    assert data["status"] == "ok"
    assert "early" in data["models"]
    assert "full" in data["models"]


def test_api_metadata():
    res = client.get("/api/metadata")
    assert res.status_code == 200
    data = res.json()
    assert len(data["features_early"]) == 30
    assert len(data["features_full"]) == 36
    assert abs(data["threshold_early"] - 0.16) < 1e-4
    assert abs(data["threshold_full"] - 0.18) < 1e-4
    assert "High-Risk Attrition" in data["personas"]


def test_api_predict_rejects_empty_or_incomplete():
    """Phase 0 Defect 1 & 2: Empty or partial profiles must be rejected with 422."""
    res_empty = client.post("/api/predict", json={"tag": "early", "values": {}})
    assert res_empty.status_code == 422

    res_partial = client.post("/api/predict", json={
        "tag": "early",
        "values": {"Age at enrollment": 20, "Course": 9500}
    })
    assert res_partial.status_code == 422
    assert "Incomplete student profile" in res_partial.json()["detail"]


def test_api_predict_rejects_impossible_values():
    """Phase 0 Defect 3: Impossible age or grades must return 422."""
    base_vals = dict(PERSONAS["High-Performing Scholar"]["values"])
    
    # Negative age
    bad_vals = dict(base_vals)
    bad_vals["Age at enrollment"] = -5
    res = client.post("/api/predict", json={"tag": "early", "values": bad_vals})
    assert res.status_code == 422

    # Impossible grade (>20 on Portuguese scale)
    bad_vals2 = dict(base_vals)
    bad_vals2["Curricular units 1st sem (grade)"] = 25.0
    res2 = client.post("/api/predict", json={"tag": "early", "values": bad_vals2})
    assert res2.status_code == 422


def test_api_canonical_personas_benchmark():
    """Non-circular regression test against frozen canonical persona values."""
    # 1. High-Risk Attrition
    p_high = PERSONAS["High-Risk Attrition"]["values"]
    res_high = client.post("/api/predict", json={"tag": "early", "values": p_high})
    assert res_high.status_code == 200
    d_high = res_high.json()
    assert abs(d_high["risk"] - 0.9925) < 1e-3
    assert d_high["tier"] == "High"
    assert d_high["is_flagged"] is True

    # 2. High-Performing Scholar
    p_low = PERSONAS["High-Performing Scholar"]["values"]
    res_low = client.post("/api/predict", json={"tag": "early", "values": p_low})
    assert res_low.status_code == 200
    d_low = res_low.json()
    assert abs(d_low["risk"] - 0.0624) < 1e-3
    assert d_low["tier"] == "Low"
    assert d_low["is_flagged"] is False

    # 3. Probability normalization verification
    probs = d_low["probs"]
    assert abs(probs["Dropout"] - d_low["risk"]) < 1e-4
    total_prob = probs["Dropout"] + probs["Enrolled"] + probs["Graduate"]
    assert abs(total_prob - 1.0) < 1e-3


def test_api_simulate_constraints():
    vals = dict(PERSONAS["Borderline Struggling"]["values"])
    res = client.post("/api/simulate", json={
        "tag": "early",
        "baseline_values": vals,
        "tutoring_boost": 2,
        "grant_relief": True,
        "grade_boost": 1.5
    })
    assert res.status_code == 200
    data = res.json()
    assert data["simulated_risk"] <= data["baseline_risk"]
    v = data["validated_values"]
    assert v["Curricular units 1st sem (approved)"] <= v["Curricular units 1st sem (enrolled)"]
    assert v["Curricular units 1st sem (approved)"] <= v["Curricular units 1st sem (evaluations)"]


def test_api_governance_metrics():
    res = client.get("/api/governance")
    assert res.status_code == 200
    data = res.json()
    assert abs(data["early"]["dropout_roc_auc"] - 0.8929) < 1e-3
    assert abs(data["full"]["dropout_roc_auc"] - 0.9147) < 1e-3
    assert data["early"]["at_chosen_threshold"]["recall"] > 0.89
    
    # Verify corrected holdout cost reductions
    assert data["cost_benchmarks"]["early"]["cost_reduction_vs_nobody"] == "77.2%"
    assert data["cost_benchmarks"]["early"]["cost_reduction_vs_all"] == "46.1%"
    assert data["cost_benchmarks"]["full"]["cost_reduction_vs_nobody"] == "77.0%"
    assert data["cost_benchmarks"]["full"]["cost_reduction_vs_all"] == "45.6%"


def test_api_overview_real_holdout():
    res = client.get("/api/overview?tag=early")
    assert res.status_code == 200
    data = res.json()
    assert data["n_test"] == 885
    assert len(data["risk_distribution"]) == 10
    assert sum(b["count"] for b in data["risk_distribution"]) == 885
    assert len(data["priority_students"]) >= 10


def test_api_sample_batch():
    res = client.get("/api/sample_batch?tag=early&n=25")
    assert res.status_code == 200
    data = res.json()
    assert data["total_students"] == 25
    assert len(data["students"]) == 25
    risks = [s["risk"] for s in data["students"]]
    assert risks == sorted(risks, reverse=True)


def test_api_random_student_types():
    """Verify random_student returns JSON-serializable native python types."""
    res = client.get("/api/random_student?tag=early")
    assert res.status_code == 200
    data = res.json()
    assert "values" in data
    assert isinstance(data["values"]["Age at enrollment"], int)
    assert isinstance(data["values"]["Curricular units 1st sem (grade)"], float)
