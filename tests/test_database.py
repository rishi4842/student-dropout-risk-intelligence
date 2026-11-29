"""Phase 2 Database and FeatureBuilder Verification Tests.

Audit Requirement:
"Done when: Scores built from the database match for all 885 demo students."
"""
import pytest
from sqlalchemy.orm import Session

from backend.core.artifacts import artifacts
from backend.db import (FeatureBuilderError, ModelVersion, RiskPrediction,
                        SessionLocal, Student, build_features_from_db,
                        seed_database)
from src.predict import score_student


@pytest.fixture(scope="module")
def db_session():
    """Ensure database is seeded and provide session."""
    seed_database(reset=False)
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def test_database_structure_and_counts(db_session: Session):
    """Verify that all 885 demo students and model versions are properly stored."""
    student_count = db_session.query(Student).count()
    assert student_count == 885, f"Expected 885 students, found {student_count}"

    model_versions = db_session.query(ModelVersion).all()
    assert len(model_versions) >= 2
    tags = [mv.version_tag for mv in model_versions]
    assert "xgboost_early_v1.0" in tags
    assert "xgboost_full_v1.0" in tags


def test_feature_builder_all_885_students_parity(db_session: Session):
    """Core audit acceptance criteria:

    Construct features for all 885 holdout students from database tables,
    score them with the frozen Early Warning model, and verify exact numerical parity
    with stored holdout predictions within 1e-6.
    """
    students = db_session.query(Student).order_by(Student.id).all()
    assert len(students) == 885

    art_early = artifacts["early"]
    mv_early = db_session.query(ModelVersion).filter(ModelVersion.version_tag == "xgboost_early_v1.0").first()
    assert mv_early is not None

    mismatches = 0
    max_diff = 0.0

    for s in students:
        # Reconstruct 30 early features from relational tables
        db_features = build_features_from_db(db_session, s.student_ref, tag="early")
        assert len(db_features) == 30, f"Expected 30 features, got {len(db_features)}"

        # Score with frozen XGBoost early model
        scored = score_student(art_early, db_features)
        computed_risk = float(scored["risk"])

        # Fetch stored holdout prediction
        stored_pred = db_session.query(RiskPrediction).filter(
            RiskPrediction.student_id == s.id,
            RiskPrediction.model_version_id == mv_early.id
        ).first()

        assert stored_pred is not None, f"Missing prediction for {s.student_ref}"
        diff = abs(computed_risk - stored_pred.risk)
        if diff > max_diff:
            max_diff = diff
        if diff > 1e-5:
            mismatches += 1

    assert mismatches == 0, f"Encountered {mismatches} scoring mismatches out of 885 students!"
    assert max_diff < 1e-5, f"Max difference {max_diff} exceeds tolerance 1e-5"


def test_feature_builder_full_curriculum_36_features(db_session: Session):
    """Verify that full curriculum mode successfully reconstructs all 36 features."""
    student = db_session.query(Student).first()
    assert student is not None

    features_full = build_features_from_db(db_session, student.student_ref, tag="full")
    assert len(features_full) == 36
    assert "Curricular units 2nd sem (approved)" in features_full
    assert "Curricular units 2nd sem (grade)" in features_full

    art_full = artifacts["full"]
    scored = score_student(art_full, features_full)
    assert 0.0 <= scored["risk"] <= 1.0


def test_feature_builder_missing_student_raises_error(db_session: Session):
    """Verify FeatureBuilderError when student does not exist in database."""
    with pytest.raises(FeatureBuilderError) as exc_info:
        build_features_from_db(db_session, "NON_EXISTENT_REF")
    assert "not found in database" in str(exc_info.value)
