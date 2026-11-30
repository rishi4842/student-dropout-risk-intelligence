#!/usr/bin/env python3
"""Institutional Retention Database Restore and Disaster Recovery Parity Drill Utility."""
import argparse
import datetime
import os
import shutil
import sqlite3
import sys
from pathlib import Path

# Add project root to path
ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from backend.core.artifacts import artifacts
from backend.core.config import ROOT_DIR
from backend.db.feature_builder import build_features_from_db
from backend.db.models import ModelVersion, RiskPrediction, Student
from backend.db.session import DATABASE_URL, SessionLocal
from src.predict import score_student


def restore_database(backup_path: Path, run_parity_drill: bool = True) -> bool:
    """Restore database from point-in-time snapshot and verify numerical parity."""
    if not backup_path.exists():
        raise FileNotFoundError(f"Backup file not found at: {backup_path}")

    print(f"Starting restoration from snapshot: {backup_path}")

    if DATABASE_URL.startswith("sqlite"):
        db_path_str = DATABASE_URL.replace("sqlite:///", "")
        dest_db_path = Path(db_path_str)
        if not dest_db_path.is_absolute():
            dest_db_path = ROOT_DIR / dest_db_path

        # Preserve pre-restore copy
        if dest_db_path.exists():
            pre_bak = dest_db_path.with_suffix(".pre_restore.bak")
            shutil.copy2(dest_db_path, pre_bak)
            print(f"Preserved current active database as: {pre_bak}")

        # Online restore via SQLite backup API for clean transactional copy
        src_conn = sqlite3.connect(str(backup_path))
        dest_conn = sqlite3.connect(str(dest_db_path))
        try:
            with dest_conn:
                src_conn.backup(dest_conn, pages=100)
        finally:
            dest_conn.close()
            src_conn.close()

        print(f"✓ Database restored successfully to {dest_db_path}")

    elif DATABASE_URL.startswith("postgresql"):
        print(f"Restoring PostgreSQL from: {backup_path}")
        cmd = f"psql {DATABASE_URL} -f {backup_path}"
        res = os.system(cmd)
        if res != 0:
            raise RuntimeError(f"psql restore failed with exit code {res}")
        print("✓ PostgreSQL restore completed.")
    else:
        raise ValueError(f"Unsupported database scheme in DATABASE_URL: {DATABASE_URL}")

    if run_parity_drill:
        print("\n--- Executing Disaster Recovery Parity Drill ---")
        db = SessionLocal()
        try:
            student_count = db.query(Student).count()
            print(f"Restored student records in DB: {student_count}")
            if student_count < 885:
                raise AssertionError(f"Expected at least 885 students, found {student_count}")

            mv_early = db.query(ModelVersion).filter(ModelVersion.version_tag == "xgboost_early_v1.0").first()
            if not mv_early:
                raise AssertionError("Model version 'xgboost_early_v1.0' not found in restored database.")

            art_early = artifacts["early"]
            students = db.query(Student).filter(Student.student_ref.like("DEMO-TEST-%")).order_by(Student.id).all()
            print(f"Evaluating {len(students)} holdout demo students for numerical score parity...")

            max_diff = 0.0
            mismatches = 0
            for s in students:
                db_features = build_features_from_db(db, s.student_ref, tag="early")
                scored = score_student(art_early, db_features)
                computed_risk = float(scored["risk"])

                stored_pred = db.query(RiskPrediction).filter(
                    RiskPrediction.student_id == s.id,
                    RiskPrediction.model_version_id == mv_early.id
                ).first()

                if not stored_pred:
                    mismatches += 1
                    continue

                diff = abs(computed_risk - stored_pred.risk)
                if diff > max_diff:
                    max_diff = diff
                if diff > 1e-5:
                    mismatches += 1

            if mismatches > 0 or max_diff >= 1e-5:
                print(f"✗ PARITY DRILL FAILED: {mismatches} mismatches, max difference: {max_diff:.8f}")
                return False

            print(f"✓ DISASTER RECOVERY PARITY DRILL PASSED: 0 mismatches across {len(students)} students.")
            print(f"  Maximum absolute difference: {max_diff:.10f} (tolerance 1e-5).")
            return True
        finally:
            db.close()

    return True


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Institutional Retention Database Restore Utility")
    parser.add_argument("backup_file", type=str, help="Path to database backup snapshot file")
    parser.add_argument("--skip-parity", action="store_true", help="Skip the 885-student parity drill")
    args = parser.parse_args()

    success = restore_database(Path(args.backup_file), run_parity_drill=not args.skip_parity)
    if not success:
        sys.exit(1)
