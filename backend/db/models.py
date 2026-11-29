"""SQLAlchemy ORM models for institutional student records, predictions, and governance."""
import datetime
from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer,
                        String, Text)
from sqlalchemy.orm import relationship

from backend.db.session import Base


class Student(Base):
    """Core student entity."""
    __tablename__ = "students"

    id = Column(Integer, primary_key=True, index=True)
    student_ref = Column(String(64), unique=True, index=True, nullable=False)
    course_id = Column(Integer, nullable=False)
    age_at_enrollment = Column(Integer, nullable=False)
    is_synthetic = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    # Relationships
    background = relationship("StudentBackground", back_populates="student", uselist=False, cascade="all, delete-orphan")
    terms = relationship("TermRecord", back_populates="student", cascade="all, delete-orphan")
    financials = relationship("FinancialStatus", back_populates="student", cascade="all, delete-orphan")
    context = relationship("CohortContext", back_populates="student", uselist=False, cascade="all, delete-orphan")
    predictions = relationship("RiskPrediction", back_populates="student", cascade="all, delete-orphan")


class StudentBackground(Base):
    """Demographic, admission, and family attributes."""
    __tablename__ = "student_background"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, unique=True)

    gender = Column(Integer, nullable=False)  # 0: Female, 1: Male
    marital_status = Column(Integer, nullable=False)
    nacionality = Column(Integer, nullable=False)
    displaced = Column(Integer, nullable=False)
    educational_special_needs = Column(Integer, nullable=False)
    international = Column(Integer, nullable=False)
    daytime_evening_attendance = Column(Integer, nullable=False)

    admission_grade = Column(Float, nullable=False)
    previous_qualification = Column(Integer, nullable=False)
    previous_qualification_grade = Column(Float, nullable=False)
    application_mode = Column(Integer, nullable=False)
    application_order = Column(Integer, nullable=False)

    mother_qualification = Column(Integer, nullable=False)
    father_qualification = Column(Integer, nullable=False)
    mother_occupation = Column(Integer, nullable=False)
    father_occupation = Column(Integer, nullable=False)

    student = relationship("Student", back_populates="background")


class TermRecord(Base):
    """Curricular units and performance per semester."""
    __tablename__ = "term_records"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    semester = Column(Integer, nullable=False)  # 1 or 2

    credited = Column(Integer, default=0, nullable=False)
    enrolled = Column(Integer, default=0, nullable=False)
    evaluations = Column(Integer, default=0, nullable=False)
    approved = Column(Integer, default=0, nullable=False)
    grade = Column(Float, default=0.0, nullable=False)
    without_evaluations = Column(Integer, default=0, nullable=False)

    student = relationship("Student", back_populates="terms")


class FinancialStatus(Base):
    """Financial status records."""
    __tablename__ = "financial_status"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)

    tuition_fees_up_to_date = Column(Integer, nullable=False)  # 1: Yes, 0: No
    debtor = Column(Integer, nullable=False)                   # 1: Yes, 0: No
    scholarship_holder = Column(Integer, nullable=False)       # 1: Yes, 0: No
    effective_date = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="financials")


class CohortContext(Base):
    """Macroeconomic indicators for the intake cohort."""
    __tablename__ = "cohort_context"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, unique=True)

    unemployment_rate = Column(Float, nullable=False)
    inflation_rate = Column(Float, nullable=False)
    gdp = Column(Float, nullable=False)

    student = relationship("Student", back_populates="context")


class ModelVersion(Base):
    """Registered and verified machine learning model versions."""
    __tablename__ = "model_versions"

    id = Column(Integer, primary_key=True, index=True)
    version_tag = Column(String(64), unique=True, nullable=False)
    sha256_hash = Column(String(64), nullable=False)
    threshold = Column(Float, nullable=False)
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    predictions = relationship("RiskPrediction", back_populates="model_version")


class RiskPrediction(Base):
    """Immutable audit log of risk predictions."""
    __tablename__ = "risk_predictions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id"), nullable=False)

    risk = Column(Float, nullable=False)
    tier = Column(String(16), nullable=False)
    raw_p = Column(Float, nullable=False)
    input_snapshot = Column(Text, nullable=False)  # JSON snapshot of inputs
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="predictions")
    model_version = relationship("ModelVersion", back_populates="predictions")
    explanation = relationship("Explanation", back_populates="prediction", uselist=False, cascade="all, delete-orphan")


class Explanation(Base):
    """SHAP factor attributions for a risk prediction."""
    __tablename__ = "explanations"

    id = Column(Integer, primary_key=True, index=True)
    prediction_id = Column(Integer, ForeignKey("risk_predictions.id"), nullable=False, unique=True)
    factors_json = Column(Text, nullable=False)  # JSON list of top SHAP factors

    prediction = relationship("RiskPrediction", back_populates="explanation")
