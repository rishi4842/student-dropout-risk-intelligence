"""Data import and batch ingestion router for institutional SIS synchronization."""
import csv
import io
import json
import uuid
from typing import Any, Dict, List

from fastapi import APIRouter, Depends, File, HTTPException, UploadFile
from sqlalchemy.orm import Session

from backend.core.artifacts import artifacts
from backend.core.auth import (get_current_user, record_audit_log,
                               require_role)
from backend.db.models import (CohortContext, Explanation, FinancialStatus,
                               ImportBatch, ModelVersion, RiskPrediction,
                               Student, StudentBackground, TermRecord, User,
                               UserRole)
from backend.db.session import get_db
from backend.schemas.imports import (ImportBatchResponse,
                                     ImportValidationErrorItem,
                                     ImportValidationResponse)
from backend.services.scoring_service import (score_student_profile,
                                              validate_student_input)

router = APIRouter(prefix="/api/imports", tags=["Data Import & SIS Sync"])


def _parse_csv_file(file_content: bytes) -> tuple[List[Dict[str, Any]], List[str]]:
    """Decode raw bytes and parse CSV rows into list of dictionaries with normalized headers."""
    try:
        text = file_content.decode("utf-8-sig")
    except UnicodeDecodeError:
        text = file_content.decode("latin-1")

    # Determine delimiter from header
    first_line = text.split("\n", 1)[0]
    delimiter = ";" if ";" in first_line else ","

    reader = csv.DictReader(io.StringIO(text), delimiter=delimiter)
    if not reader.fieldnames:
        return [], []

    # Clean fieldnames (remove whitespace, tabs, quotes)
    cleaned_fields = [f.strip().strip('"').strip("'") for f in reader.fieldnames]
    
    rows = []
    for r in reader:
        cleaned_row = {}
        for orig_key, val in r.items():
            if orig_key is not None:
                clean_key = orig_key.strip().strip('"').strip("'")
                cleaned_row[clean_key] = val.strip() if isinstance(val, str) else val
        rows.append(cleaned_row)

    return rows, cleaned_fields


def _detect_required_features(headers: List[str]) -> tuple[str, List[str]]:
    """Detect whether file corresponds to Early Warning (30) or Full Cohort (36) features."""
    art_early = artifacts["early"]
    art_full = artifacts["full"]

    has_sem2 = any("2nd sem" in col.lower() for col in headers)
    if has_sem2:
        return "full", art_full.features
    return "early", art_early.features


@router.get("/batches", response_model=List[ImportBatchResponse])
def list_import_batches(
    limit: int = 50,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """List historical data ingestion batches with validation tallies and audit references."""
    batches = db.query(ImportBatch).order_by(ImportBatch.id.desc()).limit(min(limit, 200)).all()
    results = []
    for b in batches:
        results.append(ImportBatchResponse(
            id=b.id,
            batch_ref=b.batch_ref,
            filename=b.filename,
            uploaded_by_username=b.uploaded_by.username if b.uploaded_by else "system",
            total_rows=b.total_rows,
            valid_rows=b.valid_rows,
            invalid_rows=b.invalid_rows,
            status=b.status,
            error_summary=b.error_summary,
            created_at=b.created_at
        ))
    return results


@router.post("/validate", response_model=ImportValidationResponse)
async def validate_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN))
):
    """Dry-run validation of student CSV records against ML schema and range constraints."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    rows, headers = _parse_csv_file(content)
    if not rows:
        raise HTTPException(status_code=400, detail="Uploaded CSV contains no data rows.")

    tag, required_features = _detect_required_features(headers)
    missing_headers = [f for f in required_features if f not in headers]

    errors: List[ImportValidationErrorItem] = []
    if missing_headers:
        errors.append(ImportValidationErrorItem(
            row_number=0,
            error=f"Missing {len(missing_headers)} required column headers: {', '.join(missing_headers)}"
        ))
        return ImportValidationResponse(
            filename=file.filename or "unknown.csv",
            total_rows=len(rows),
            valid_rows=0,
            invalid_rows=len(rows),
            is_ready_for_import=False,
            errors=errors
        )

    valid_count = 0
    invalid_count = 0

    for idx, row in enumerate(rows, start=1):
        try:
            validate_student_input(row, required_features)
            valid_count += 1
        except HTTPException as exc:
            invalid_count += 1
            if len(errors) < 100:  # Cap preview errors
                errors.append(ImportValidationErrorItem(
                    row_number=idx,
                    error=str(exc.detail)
                ))
        except Exception as exc:
            invalid_count += 1
            if len(errors) < 100:
                errors.append(ImportValidationErrorItem(
                    row_number=idx,
                    error=f"Unexpected parsing error: {str(exc)}"
                ))

    return ImportValidationResponse(
        filename=file.filename or "unknown.csv",
        total_rows=len(rows),
        valid_rows=valid_count,
        invalid_rows=invalid_count,
        is_ready_for_import=(invalid_count == 0 and valid_count > 0),
        errors=errors
    )


@router.post("/upload", response_model=ImportBatchResponse)
async def upload_csv(
    file: UploadFile = File(...),
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN)),
    db: Session = Depends(get_db)
):
    """Institutional CSV ingestion: validates records, inserts student entities, and runs baseline scoring."""
    content = await file.read()
    if not content:
        raise HTTPException(status_code=400, detail="Uploaded file is empty.")

    rows, headers = _parse_csv_file(content)
    if not rows:
        raise HTTPException(status_code=400, detail="Uploaded CSV contains no data rows.")

    tag, required_features = _detect_required_features(headers)
    missing_headers = [f for f in required_features if f not in headers]
    if missing_headers:
        raise HTTPException(
            status_code=422,
            detail=f"Cannot import: CSV is missing required headers: {missing_headers}"
        )

    mv_early = db.query(ModelVersion).filter(ModelVersion.version_tag == "xgboost_early_v1.0").first()
    mv_full = db.query(ModelVersion).filter(ModelVersion.version_tag == "xgboost_full_v1.0").first()
    active_mv = mv_full if tag == "full" and mv_full else mv_early

    batch_ref = f"BATCH-{uuid.uuid4().hex[:8].upper()}"
    valid_rows = 0
    invalid_rows = 0
    row_errors = []

    for idx, row in enumerate(rows, start=1):
        try:
            cleaned = validate_student_input(row, required_features)
        except HTTPException as exc:
            invalid_rows += 1
            if len(row_errors) < 20:
                row_errors.append(f"Row {idx}: {exc.detail}")
            continue
        except Exception as exc:
            invalid_rows += 1
            if len(row_errors) < 20:
                row_errors.append(f"Row {idx}: {str(exc)}")
            continue

        # Generate student reference
        student_ref = row.get("student_ref") or f"IMP-{uuid.uuid4().hex[:6].upper()}-{idx:04d}"
        
        # Check existing student
        existing = db.query(Student).filter(Student.student_ref == student_ref).first()
        if existing:
            student_ref = f"IMP-{uuid.uuid4().hex[:8].upper()}"

        course_id = int(cleaned.get("Course", 9119))
        age = int(cleaned.get("Age at enrollment", 20))

        student = Student(
            student_ref=student_ref,
            course_id=course_id,
            age_at_enrollment=age,
            is_synthetic=False
        )
        db.add(student)
        db.flush()

        # Background
        bg = StudentBackground(
            student_id=student.id,
            gender=int(cleaned.get("Gender", 0)),
            marital_status=int(cleaned.get("Marital status", 1)),
            nacionality=int(cleaned.get("Nacionality", 1)),
            displaced=int(cleaned.get("Displaced", 0)),
            educational_special_needs=int(cleaned.get("Educational special needs", 0)),
            international=int(cleaned.get("International", 0)),
            daytime_evening_attendance=int(cleaned.get("Daytime/evening attendance\t", cleaned.get("Daytime/evening attendance", 1))),
            admission_grade=float(cleaned.get("Admission grade", 120.0)),
            previous_qualification=int(cleaned.get("Previous qualification", 1)),
            previous_qualification_grade=float(cleaned.get("Previous qualification (grade)", 120.0)),
            application_mode=int(cleaned.get("Application mode", 1)),
            application_order=int(cleaned.get("Application order", 1)),
            mother_qualification=int(cleaned.get("Mother's qualification", 1)),
            father_qualification=int(cleaned.get("Father's qualification", 1)),
            mother_occupation=int(cleaned.get("Mother's occupation", 1)),
            father_occupation=int(cleaned.get("Father's occupation", 1))
        )
        db.add(bg)

        # Semester 1 Term Record
        t1 = TermRecord(
            student_id=student.id,
            semester=1,
            credited=int(cleaned.get("Curricular units 1st sem (credited)", 0)),
            enrolled=int(cleaned.get("Curricular units 1st sem (enrolled)", 0)),
            evaluations=int(cleaned.get("Curricular units 1st sem (evaluations)", 0)),
            approved=int(cleaned.get("Curricular units 1st sem (approved)", 0)),
            grade=float(cleaned.get("Curricular units 1st sem (grade)", 0.0)),
            without_evaluations=int(cleaned.get("Curricular units 1st sem (without evaluations)", 0))
        )
        db.add(t1)

        # Semester 2 Term Record if available
        if tag == "full" or "Curricular units 2nd sem (enrolled)" in cleaned:
            t2 = TermRecord(
                student_id=student.id,
                semester=2,
                credited=int(cleaned.get("Curricular units 2nd sem (credited)", 0)),
                enrolled=int(cleaned.get("Curricular units 2nd sem (enrolled)", 0)),
                evaluations=int(cleaned.get("Curricular units 2nd sem (evaluations)", 0)),
                approved=int(cleaned.get("Curricular units 2nd sem (approved)", 0)),
                grade=float(cleaned.get("Curricular units 2nd sem (grade)", 0.0)),
                without_evaluations=int(cleaned.get("Curricular units 2nd sem (without evaluations)", 0))
            )
            db.add(t2)

        # Financial Status
        fin = FinancialStatus(
            student_id=student.id,
            debtor=int(cleaned.get("Debtor", 0)),
            tuition_fees_up_to_date=int(cleaned.get("Tuition fees up to date", 1)),
            scholarship_holder=int(cleaned.get("Scholarship holder", 0))
        )
        db.add(fin)

        # Context
        ctx = CohortContext(
            student_id=student.id,
            unemployment_rate=float(cleaned.get("Unemployment rate", 10.0)),
            inflation_rate=float(cleaned.get("Inflation rate", 1.4)),
            gdp=float(cleaned.get("GDP", 1.74))
        )
        db.add(ctx)

        # Compute initial risk score
        try:
            score_res = score_student_profile(tag, cleaned)
            if active_mv:
                pred = RiskPrediction(
                    student_id=student.id,
                    model_version_id=active_mv.id,
                    risk=float(score_res["risk"]),
                    tier=str(score_res["tier"]),
                    raw_p=float(score_res["raw"]),
                    input_snapshot=json.dumps(cleaned)
                )
                db.add(pred)
                db.flush()

                exp = Explanation(
                    prediction_id=pred.id,
                    factors_json=json.dumps(score_res.get("factors", []))
                )
                db.add(exp)
        except Exception:
            pass  # Prediction error should not abort ingestion

        valid_rows += 1

    if valid_rows == 0:
        db.rollback()
        raise HTTPException(
            status_code=400,
            detail=f"Import failed: all {len(rows)} rows had validation errors. Preview: {'; '.join(row_errors[:5])}"
        )

    # Record batch
    error_summary = "; ".join(row_errors) if row_errors else None
    status = "completed" if invalid_rows == 0 else "partially_imported"

    batch = ImportBatch(
        batch_ref=batch_ref,
        uploaded_by_user_id=current_user.id,
        filename=file.filename or "uploaded.csv",
        total_rows=len(rows),
        valid_rows=valid_rows,
        invalid_rows=invalid_rows,
        status=status,
        error_summary=error_summary
    )
    db.add(batch)
    db.commit()
    db.refresh(batch)

    record_audit_log(
        db=db,
        user=current_user,
        action="IMPORT_STUDENTS",
        resource_type="import_batch",
        resource_id=batch.batch_ref,
        detail={
            "filename": batch.filename,
            "total_rows": len(rows),
            "valid_rows": valid_rows,
            "invalid_rows": invalid_rows
        }
    )

    return ImportBatchResponse(
        id=batch.id,
        batch_ref=batch.batch_ref,
        filename=batch.filename,
        uploaded_by_username=current_user.username,
        total_rows=batch.total_rows,
        valid_rows=batch.valid_rows,
        invalid_rows=batch.invalid_rows,
        status=batch.status,
        error_summary=batch.error_summary,
        created_at=batch.created_at
    )
