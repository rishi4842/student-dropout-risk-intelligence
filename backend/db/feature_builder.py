"""Deterministic FeatureBuilder: reconstructs model feature dictionaries directly from relational database tables."""
from typing import Any, Dict

from sqlalchemy.orm import Session

from backend.db.models import (CohortContext, FinancialStatus, Student,
                               StudentBackground, TermRecord)


class FeatureBuilderError(Exception):
    """Raised when required records or fields are missing in database."""
    pass


def build_features_from_db(db: Session, student_ref: str, tag: str = "early") -> Dict[str, Any]:
    """Query relational database and assemble exact feature dictionary required by frozen model."""
    student = db.query(Student).filter(Student.student_ref == student_ref).first()
    if not student:
        raise FeatureBuilderError(f"Student with reference '{student_ref}' not found in database.")

    bg = student.background
    if not bg:
        raise FeatureBuilderError(f"Missing background records for student '{student_ref}'.")

    # Semester 1 term record
    term1 = next((t for t in student.terms if t.semester == 1), None)
    if not term1:
        raise FeatureBuilderError(f"Missing Semester 1 term records for student '{student_ref}'.")

    # Financial status (latest record)
    fin = student.financials[-1] if student.financials else None
    if not fin:
        raise FeatureBuilderError(f"Missing financial status records for student '{student_ref}'.")

    # Macroeconomic cohort context
    ctx = student.context
    if not ctx:
        raise FeatureBuilderError(f"Missing cohort context for student '{student_ref}'.")

    features: Dict[str, Any] = {
        # Academic Semester 1
        "Curricular units 1st sem (credited)": int(term1.credited),
        "Curricular units 1st sem (enrolled)": int(term1.enrolled),
        "Curricular units 1st sem (evaluations)": int(term1.evaluations),
        "Curricular units 1st sem (approved)": int(term1.approved),
        "Curricular units 1st sem (grade)": float(term1.grade),
        "Curricular units 1st sem (without evaluations)": int(term1.without_evaluations),

        # Financial Status
        "Tuition fees up to date": int(fin.tuition_fees_up_to_date),
        "Debtor": int(fin.debtor),
        "Scholarship holder": int(fin.scholarship_holder),

        # Demographics & Personal
        "Age at enrollment": int(student.age_at_enrollment),
        "Gender": int(bg.gender),
        "Marital status": int(bg.marital_status),
        "Nacionality": int(bg.nacionality),
        "Displaced": int(bg.displaced),
        "Educational special needs": int(bg.educational_special_needs),
        "International": int(bg.international),
        "Daytime/evening attendance": int(bg.daytime_evening_attendance),

        # Admission & Prior Education
        "Course": int(student.course_id),
        "Admission grade": float(bg.admission_grade),
        "Previous qualification": int(bg.previous_qualification),
        "Previous qualification (grade)": float(bg.previous_qualification_grade),
        "Application mode": int(bg.application_mode),
        "Application order": int(bg.application_order),

        # Parental Education & Occupation
        "Mother's qualification": int(bg.mother_qualification),
        "Father's qualification": int(bg.father_qualification),
        "Mother's occupation": int(bg.mother_occupation),
        "Father's occupation": int(bg.father_occupation),

        # Macroeconomic Indicators
        "Unemployment rate": float(ctx.unemployment_rate),
        "Inflation rate": float(ctx.inflation_rate),
        "GDP": float(ctx.gdp),
    }

    # Semester 2 records (only included if tag == 'full')
    if tag == "full":
        term2 = next((t for t in student.terms if t.semester == 2), None)
        if not term2:
            raise FeatureBuilderError(f"Missing Semester 2 term records for student '{student_ref}' in full curriculum mode.")

        features.update({
            "Curricular units 2nd sem (credited)": int(term2.credited),
            "Curricular units 2nd sem (enrolled)": int(term2.enrolled),
            "Curricular units 2nd sem (evaluations)": int(term2.evaluations),
            "Curricular units 2nd sem (approved)": int(term2.approved),
            "Curricular units 2nd sem (grade)": float(term2.grade),
            "Curricular units 2nd sem (without evaluations)": int(term2.without_evaluations),
        })

    return features
