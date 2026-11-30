"""Seed database with official holdout test cohort (885 synthetic demo records)."""
import json
from pathlib import Path

from backend.core.artifacts import artifacts, dataset_df
from backend.core.config import MODELS_DIR, ROOT_DIR
from backend.db.models import (CohortContext, FinancialStatus, ModelVersion,
                               RiskPrediction, Student, StudentBackground,
                               TermRecord)
from backend.db.session import Base, SessionLocal, engine
from src.evaluate import apply_calibrator
from src.explain import tier as compute_tier
from src.pipeline import make_split


def ensure_demo_staff_and_caseload(db):
    """Guarantees that demo staff accounts (superadmin, admin, advisor1, counselor1)
    and demo caseload assignments (advisor1 assigned to students 1-25) exist.
    Idempotent and safe to call on startup or any time.
    """
    from backend.core.security import hash_password
    from backend.db.models import (
        User, UserRole, Student, StudentAdvisorAssignment, StudentCounselorReferral
    )

    staff_data = [
        ("superadmin", "superadmin@institution.edu", "AdminPass123!", UserRole.SUPER_ADMIN),
        ("admin", "admin@institution.edu", "admin123", UserRole.ADMIN),
        ("advisor1", "advisor1@institution.edu", "advisor123", UserRole.ADVISOR),
        ("counselor1", "counselor1@institution.edu", "counselor123", UserRole.COUNSELOR),
    ]
    users = {}
    for username, email, pwd, role in staff_data:
        existing = db.query(User).filter(User.username == username).first()
        if not existing:
            u = User(
                username=username,
                email=email,
                hashed_password=hash_password(pwd),
                role=role,
                is_active=True
            )
            db.add(u)
            db.flush()
            users[username] = u
        else:
            users[username] = existing

    # Assign first 25 students to advisor1
    first_students = db.query(Student).order_by(Student.id.asc()).limit(25).all()
    adv = users.get("advisor1")
    if adv and first_students:
        for s in first_students:
            if not db.query(StudentAdvisorAssignment).filter(
                StudentAdvisorAssignment.student_id == s.id,
                StudentAdvisorAssignment.advisor_user_id == adv.id
            ).first():
                db.add(StudentAdvisorAssignment(student_id=s.id, advisor_user_id=adv.id))

    # Refer students 20-25 to counselor1
    coun = users.get("counselor1")
    if coun and len(first_students) >= 25:
        for s in first_students[20:25]:
            if not db.query(StudentCounselorReferral).filter(
                StudentCounselorReferral.student_id == s.id,
                StudentCounselorReferral.counselor_user_id == coun.id
            ).first():
                db.add(StudentCounselorReferral(
                    student_id=s.id,
                    counselor_user_id=coun.id,
                    reason="Academic distress referral"
                ))

    db.commit()


def seed_database(reset: bool = True):
    """Create tables and populate with holdout test cohort."""
    if reset:
        Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    db = SessionLocal()
    try:
        # Check if already seeded with student data
        if db.query(Student).count() >= 885:
            print("Database already seeded with 885 holdout demo students.")
            ensure_demo_staff_and_caseload(db)
            print("✓ Verified demo staff accounts and caseload assignments.")
            return

        # 1. Register model versions
        checksum_file = MODELS_DIR / "checksums.sha256"
        hashes = {}
        if checksum_file.exists():
            with open(checksum_file, "r") as f:
                for line in f:
                    if line.strip() and not line.startswith("#"):
                        h, p = line.strip().split(maxsplit=1)
                        hashes[p] = h

        mv_early = ModelVersion(
            version_tag="xgboost_early_v1.0",
            sha256_hash=hashes.get("models/xgboost_early.joblib", "unknown"),
            threshold=artifacts["early"].threshold,
            is_active=True
        )
        mv_full = ModelVersion(
            version_tag="xgboost_full_v1.0",
            sha256_hash=hashes.get("models/xgboost_full.joblib", "unknown"),
            threshold=artifacts["full"].threshold,
            is_active=True
        )
        db.add(mv_early)
        db.add(mv_full)
        db.commit()

        # 2. Extract holdout test cohort (885 students)
        _, X_te, _, y_te = make_split(dataset_df, early=False)

        # Precompute holdout scores for verification
        art_early = artifacts["early"]
        p_raw_early = art_early.pipe.predict_proba(X_te[art_early.features])[:, 0]
        risks_early = apply_calibrator(art_early.method, art_early.calibrator, p_raw_early)

        print(f"Seeding {len(X_te)} holdout students into database...")
        for i, (row_idx, row) in enumerate(X_te.iterrows()):
            ref = f"DEMO-TEST-{i + 1:04d}"

            student = Student(
                student_ref=ref,
                course_id=int(row["Course"]),
                age_at_enrollment=int(row["Age at enrollment"]),
                is_synthetic=True
            )
            db.add(student)
            db.flush()

            # Background
            bg = StudentBackground(
                student_id=student.id,
                gender=int(row["Gender"]),
                marital_status=int(row["Marital status"]),
                nacionality=int(row["Nacionality"]),
                displaced=int(row["Displaced"]),
                educational_special_needs=int(row["Educational special needs"]),
                international=int(row["International"]),
                daytime_evening_attendance=int(row["Daytime/evening attendance"]),
                admission_grade=float(row["Admission grade"]),
                previous_qualification=int(row["Previous qualification"]),
                previous_qualification_grade=float(row["Previous qualification (grade)"]),
                application_mode=int(row["Application mode"]),
                application_order=int(row["Application order"]),
                mother_qualification=int(row["Mother's qualification"]),
                father_qualification=int(row["Father's qualification"]),
                mother_occupation=int(row["Mother's occupation"]),
                father_occupation=int(row["Father's occupation"]),
            )
            db.add(bg)

            # Terms
            term1 = TermRecord(
                student_id=student.id,
                semester=1,
                credited=int(row["Curricular units 1st sem (credited)"]),
                enrolled=int(row["Curricular units 1st sem (enrolled)"]),
                evaluations=int(row["Curricular units 1st sem (evaluations)"]),
                approved=int(row["Curricular units 1st sem (approved)"]),
                grade=float(row["Curricular units 1st sem (grade)"]),
                without_evaluations=int(row["Curricular units 1st sem (without evaluations)"]),
            )
            term2 = TermRecord(
                student_id=student.id,
                semester=2,
                credited=int(row["Curricular units 2nd sem (credited)"]),
                enrolled=int(row["Curricular units 2nd sem (enrolled)"]),
                evaluations=int(row["Curricular units 2nd sem (evaluations)"]),
                approved=int(row["Curricular units 2nd sem (approved)"]),
                grade=float(row["Curricular units 2nd sem (grade)"]),
                without_evaluations=int(row["Curricular units 2nd sem (without evaluations)"]),
            )
            db.add(term1)
            db.add(term2)

            # Financials
            fin = FinancialStatus(
                student_id=student.id,
                tuition_fees_up_to_date=int(row["Tuition fees up to date"]),
                debtor=int(row["Debtor"]),
                scholarship_holder=int(row["Scholarship holder"]),
            )
            db.add(fin)

            # Context
            ctx = CohortContext(
                student_id=student.id,
                unemployment_rate=float(row["Unemployment rate"]),
                inflation_rate=float(row["Inflation rate"]),
                gdp=float(row["GDP"]),
            )
            db.add(ctx)

            # Store baseline prediction
            r = float(risks_early[i])
            pred = RiskPrediction(
                student_id=student.id,
                model_version_id=mv_early.id,
                risk=r,
                tier=compute_tier(r, mv_early.threshold),
                raw_p=float(p_raw_early[i]),
                input_snapshot=json.dumps({"student_ref": ref, "row_idx": int(row_idx)})
            )
            db.add(pred)

        db.commit()
        print(f"✓ Successfully seeded {len(X_te)} students and predictions.")

        # 3. Seed standard intervention types
        from backend.services.intervention_service import seed_default_intervention_types
        seed_default_intervention_types(db)
        print("✓ Successfully seeded intervention catalogue.")

        # 4. Seed demo institutional staff accounts & caseload assignments
        ensure_demo_staff_and_caseload(db)
        print("✓ Successfully seeded staff accounts and initial caseload assignments.")

        db.commit()
        print("✓ Successfully seeded staff accounts and initial caseload assignments.")
    finally:
        db.close()


if __name__ == "__main__":
    seed_database(reset=True)
