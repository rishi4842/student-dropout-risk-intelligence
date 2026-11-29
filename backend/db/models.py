"""SQLAlchemy ORM models for institutional student records, authentication, access control, and governance."""
import datetime
from sqlalchemy import (Boolean, Column, DateTime, Float, ForeignKey, Integer,
                        String, Text)
from sqlalchemy.orm import relationship

from backend.db.session import Base


# ==============================================================================
# AUTHENTICATION & ACCESS CONTROL (PHASE 3)
# ==============================================================================
class UserRole:
    SUPER_ADMIN = "super_admin"
    ADMIN = "admin"
    ADVISOR = "advisor"
    COUNSELOR = "counselor"

    ALL_ROLES = [SUPER_ADMIN, ADMIN, ADVISOR, COUNSELOR]


class User(Base):
    """Institutional staff user entity."""
    __tablename__ = "users"

    id = Column(Integer, primary_key=True, index=True)
    username = Column(String(64), unique=True, index=True, nullable=False)
    email = Column(String(128), unique=True, index=True, nullable=False)
    hashed_password = Column(String(256), nullable=False)
    role = Column(String(32), nullable=False)  # UserRole
    is_active = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    # Relationships
    sessions = relationship("UserSession", back_populates="user", cascade="all, delete-orphan")
    assigned_students = relationship("StudentAdvisorAssignment", back_populates="advisor", cascade="all, delete-orphan")
    counselor_referrals = relationship("StudentCounselorReferral", back_populates="counselor", cascade="all, delete-orphan")
    audit_logs = relationship("AuditLog", back_populates="user")
    reviews = relationship("Review", back_populates="reviewer")
    assigned_interventions = relationship("Intervention", back_populates="assigned_by")
    case_notes = relationship("CaseNote", back_populates="author")
    recorded_outcomes = relationship("Outcome", back_populates="recorded_by")
    uploaded_batches = relationship("ImportBatch", back_populates="uploaded_by")
    fairness_reports = relationship("FairnessReport", back_populates="generated_by")
    created_document_versions = relationship("DocumentVersion", back_populates="created_by")
    llm_runs = relationship("LLMRun", back_populates="user")
    agent_runs = relationship("AgentRun", back_populates="advisor")
    created_action_plans = relationship("ActionPlan", foreign_keys="ActionPlan.created_by_user_id", back_populates="created_by")
    reviewed_action_plans = relationship("ActionPlan", foreign_keys="ActionPlan.reviewer_user_id", back_populates="reviewer")


class UserSession(Base):
    """Server-side user session (revocable, HTTP-only cookie store)."""
    __tablename__ = "user_sessions"

    id = Column(Integer, primary_key=True, index=True)
    session_token = Column(String(128), unique=True, index=True, nullable=False)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    expires_at = Column(DateTime, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="sessions")


class StudentAdvisorAssignment(Base):
    """Caseload isolation: maps academic advisor to assigned students."""
    __tablename__ = "student_advisor_assignments"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    advisor_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    assigned_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="advisor_assignments")
    advisor = relationship("User", back_populates="assigned_students")


class StudentCounselorReferral(Base):
    """Caseload isolation: maps student to referred counselor/support staff."""
    __tablename__ = "student_counselor_referrals"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    counselor_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    reason = Column(String(256), nullable=False)
    referred_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="counselor_referrals")
    counselor = relationship("User", back_populates="counselor_referrals")


class AuditLog(Base):
    """Immutable audit trail of system access and actions."""
    __tablename__ = "audit_log"

    id = Column(Integer, primary_key=True, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    action = Column(String(64), nullable=False, index=True)
    resource_type = Column(String(64), nullable=False)
    resource_id = Column(String(64), nullable=True)
    detail_json = Column(Text, nullable=True)
    ip_address = Column(String(45), nullable=True)
    timestamp = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    user = relationship("User", back_populates="audit_logs")


# ==============================================================================
# STUDENT CORE ENTITIES (PHASE 2)
# ==============================================================================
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

    advisor_assignments = relationship("StudentAdvisorAssignment", back_populates="student", cascade="all, delete-orphan")
    counselor_referrals = relationship("StudentCounselorReferral", back_populates="student", cascade="all, delete-orphan")
    recommendations = relationship("Recommendation", back_populates="student", cascade="all, delete-orphan")
    interventions = relationship("Intervention", back_populates="student", cascade="all, delete-orphan")
    case_notes = relationship("CaseNote", back_populates="student", cascade="all, delete-orphan")
    llm_runs = relationship("LLMRun", back_populates="student", cascade="all, delete-orphan")
    agent_runs = relationship("AgentRun", back_populates="student", cascade="all, delete-orphan")
    action_plans = relationship("ActionPlan", back_populates="student", cascade="all, delete-orphan")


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
    fairness_reports = relationship("FairnessReport", back_populates="model_version")


class RiskPrediction(Base):
    """Immutable audit log of risk predictions."""
    __tablename__ = "risk_predictions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id"), nullable=False)

    risk = Column(Float, nullable=False)
    tier = Column(String(16), nullable=False)
    raw_p = Column(Float, nullable=False)
    input_snapshot = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="predictions")
    model_version = relationship("ModelVersion", back_populates="predictions")
    explanation = relationship("Explanation", back_populates="prediction", uselist=False, cascade="all, delete-orphan")


class Explanation(Base):
    """SHAP factor attributions for a risk prediction."""
    __tablename__ = "explanations"

    id = Column(Integer, primary_key=True, index=True)
    prediction_id = Column(Integer, ForeignKey("risk_predictions.id"), nullable=False, unique=True)
    factors_json = Column(Text, nullable=False)

    prediction = relationship("RiskPrediction", back_populates="explanation")


# ==============================================================================
# ADVISOR WORKFLOW & INTERVENTION SYSTEM (PHASE 4 - HUMAN-IN-THE-LOOP)
# ==============================================================================
class InterventionType(Base):
    """Institutional catalogue of approved interventions."""
    __tablename__ = "intervention_types"

    id = Column(Integer, primary_key=True, index=True)
    code = Column(String(64), unique=True, index=True, nullable=False)
    title = Column(String(128), nullable=False)
    category = Column(String(32), nullable=False)  # academic, financial, wellbeing, administrative
    description = Column(Text, nullable=True)
    default_duration_weeks = Column(Integer, default=4, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    recommendations = relationship("Recommendation", back_populates="suggested_intervention")
    interventions = relationship("Intervention", back_populates="intervention_type")


class Recommendation(Base):
    """Algorithmic recommendation proposed by rule-engine or manual advisor referral."""
    __tablename__ = "recommendations"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    suggested_intervention_id = Column(Integer, ForeignKey("intervention_types.id"), nullable=False, index=True)
    source = Column(String(32), default="rule_engine", nullable=False)  # rule_engine, manual
    risk_tier = Column(String(16), nullable=False)
    rationale = Column(Text, nullable=False)
    status = Column(String(32), default="pending", nullable=False)  # pending, approved, rejected, applied
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="recommendations")
    suggested_intervention = relationship("InterventionType", back_populates="recommendations")
    review = relationship("Review", back_populates="recommendation", uselist=False, cascade="all, delete-orphan")
    intervention = relationship("Intervention", back_populates="recommendation", uselist=False)
    citations = relationship("RecommendationCitation", back_populates="recommendation", cascade="all, delete-orphan")


class Review(Base):
    """Human-in-the-loop audit record: advisor review decision on a recommendation."""
    __tablename__ = "reviews"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id"), nullable=False, unique=True, index=True)
    reviewer_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    decision = Column(String(32), nullable=False)  # approved, rejected
    justification_note = Column(Text, nullable=False)
    reviewed_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    recommendation = relationship("Recommendation", back_populates="review")
    reviewer = relationship("User", back_populates="reviews")
    intervention = relationship("Intervention", back_populates="review", uselist=False)


class Intervention(Base):
    """Active or historical student intervention assignment."""
    __tablename__ = "interventions"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    intervention_type_id = Column(Integer, ForeignKey("intervention_types.id"), nullable=False, index=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id"), nullable=True, index=True)
    review_id = Column(Integer, ForeignKey("reviews.id"), nullable=True, index=True)
    assigned_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(32), default="planned", nullable=False)  # planned, active, completed, cancelled
    start_date = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    completion_date = Column(DateTime, nullable=True)
    notes = Column(Text, nullable=True)

    student = relationship("Student", back_populates="interventions")
    intervention_type = relationship("InterventionType", back_populates="interventions")
    recommendation = relationship("Recommendation", back_populates="intervention")
    review = relationship("Review", back_populates="intervention")
    assigned_by = relationship("User", back_populates="assigned_interventions")
    outcome = relationship("Outcome", back_populates="intervention", uselist=False, cascade="all, delete-orphan")


class CaseNote(Base):
    """Student advisory case notes with confidential protection for wellbeing/counseling."""
    __tablename__ = "case_notes"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    author_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    is_confidential = Column(Boolean, default=False, nullable=False)  # True = counselor/admin only
    title = Column(String(128), nullable=True)
    content = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="case_notes")
    author = relationship("User", back_populates="case_notes")


class Outcome(Base):
    """Recorded outcome tracking intervention effectiveness in subsequent term."""
    __tablename__ = "outcomes"

    id = Column(Integer, primary_key=True, index=True)
    intervention_id = Column(Integer, ForeignKey("interventions.id"), nullable=False, unique=True, index=True)
    recorded_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    next_term_enrolled = Column(Integer, default=0, nullable=False)
    next_term_approved = Column(Integer, default=0, nullable=False)
    next_term_grade = Column(Float, default=0.0, nullable=False)
    retained_status = Column(String(32), nullable=False)  # retained, dropped_out, graduated
    evaluation_notes = Column(Text, nullable=True)
    recorded_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    intervention = relationship("Intervention", back_populates="outcome")
    recorded_by = relationship("User", back_populates="recorded_outcomes")


# ==============================================================================
# DATA IMPORT & GOVERNANCE AUDITING (PHASE 6)
# ==============================================================================
class ImportBatch(Base):
    """Institutional batch data ingestion audit record."""
    __tablename__ = "import_batches"

    id = Column(Integer, primary_key=True, index=True)
    batch_ref = Column(String(64), unique=True, index=True, nullable=False)
    uploaded_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    filename = Column(String(256), nullable=False)
    total_rows = Column(Integer, default=0, nullable=False)
    valid_rows = Column(Integer, default=0, nullable=False)
    invalid_rows = Column(Integer, default=0, nullable=False)
    status = Column(String(32), default="completed", nullable=False)  # completed, failed, partially_imported
    error_summary = Column(Text, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    uploaded_by = relationship("User", back_populates="uploaded_batches")


class FairnessReport(Base):
    """Subgroup fairness and bias audit metrics across demographic cohorts."""
    __tablename__ = "fairness_reports"

    id = Column(Integer, primary_key=True, index=True)
    model_version_id = Column(Integer, ForeignKey("model_versions.id"), nullable=False, index=True)
    generated_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    tag = Column(String(16), nullable=False)  # early, full
    metrics_json = Column(Text, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    model_version = relationship("ModelVersion", back_populates="fairness_reports")
    generated_by = relationship("User", back_populates="fairness_reports")


# ==============================================================================
# RAG KNOWLEDGE BASE & POLICY CITATION SYSTEM (PHASE 7)
# ==============================================================================
class Document(Base):
    """Institutional academic, financial, attendance, and welfare regulation document."""
    __tablename__ = "documents"

    id = Column(Integer, primary_key=True, index=True)
    title = Column(String(256), nullable=False)
    category = Column(String(64), nullable=False, index=True)  # academic, financial, attendance, counselling, regulations
    owner_dept = Column(String(128), default="Academic Affairs", nullable=False)
    role_visibility = Column(String(32), default="all", nullable=False)  # all, advisor, counselor, admin
    is_synthetic = Column(Boolean, default=True, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    versions = relationship("DocumentVersion", back_populates="document", cascade="all, delete-orphan")


class DocumentVersion(Base):
    """Specific revision of an institutional policy with effective dates and publication state."""
    __tablename__ = "document_versions"

    id = Column(Integer, primary_key=True, index=True)
    document_id = Column(Integer, ForeignKey("documents.id"), nullable=False, index=True)
    version_tag = Column(String(32), nullable=False)  # e.g., v1.0, v2.1
    effective_date = Column(String(32), nullable=False)  # e.g., 2026-09-01
    status = Column(String(32), default="published", nullable=False, index=True)  # draft, published, archived
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    document = relationship("Document", back_populates="versions")
    created_by = relationship("User", back_populates="created_document_versions")
    chunks = relationship("DocumentChunk", back_populates="version", cascade="all, delete-orphan")


class DocumentChunk(Base):
    """Chunked policy passage with section heading, clause number, and vector embedding."""
    __tablename__ = "document_chunks"

    id = Column(Integer, primary_key=True, index=True)
    version_id = Column(Integer, ForeignKey("document_versions.id"), nullable=False, index=True)
    section_heading = Column(String(256), nullable=False)
    clause_number = Column(String(64), nullable=True)  # e.g., Section 3.2, Article 14
    content = Column(Text, nullable=False)
    token_count = Column(Integer, default=0, nullable=False)
    embedding_json = Column(Text, nullable=True)  # Dense vector representation stored as JSON float array
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    version = relationship("DocumentVersion", back_populates="chunks")
    citations = relationship("RecommendationCitation", back_populates="chunk", cascade="all, delete-orphan")


class RecommendationCitation(Base):
    """Exact policy clause citation linked to an advisor recommendation or action."""
    __tablename__ = "recommendation_citations"

    id = Column(Integer, primary_key=True, index=True)
    recommendation_id = Column(Integer, ForeignKey("recommendations.id"), nullable=True, index=True)
    chunk_id = Column(Integer, ForeignKey("document_chunks.id"), nullable=False, index=True)
    relevance_score = Column(Float, default=1.0, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    recommendation = relationship("Recommendation", back_populates="citations")
    chunk = relationship("DocumentChunk", back_populates="citations")


# ==============================================================================
# GENAI ADVISOR ASSISTANT & RUN AUDIT TRAIL (PHASE 8)
# ==============================================================================
class LLMRun(Base):
    """Immutable audit record of GenAI explanations, message drafting, and Q&A runs."""
    __tablename__ = "llm_runs"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    task_type = Column(String(32), nullable=False, index=True)  # summary, draft_message, explain_intervention, ask
    prompt_hash = Column(String(64), nullable=False)
    fields_sent_json = Column(Text, nullable=False)  # Audited allow-list features (guaranteed zero PII leakage)
    prompt_template = Column(Text, nullable=False)
    output_text = Column(Text, nullable=False)
    validation_passed = Column(Boolean, default=True, nullable=False)
    validation_notes = Column(Text, nullable=True)
    is_fallback = Column(Boolean, default=False, nullable=False)
    latency_ms = Column(Integer, default=0, nullable=False)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="llm_runs")
    user = relationship("User", back_populates="llm_runs")


# ==============================================================================
# CONTROLLED AGENT ORCHESTRATOR & ACTION PLAN SYSTEM (PHASE 9)
# ==============================================================================
class AgentRun(Base):
    """Execution trace of a multi-step advisor decision-support agent."""
    __tablename__ = "agent_runs"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    advisor_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(32), default="running", nullable=False, index=True)  # running, completed, failed
    total_steps = Column(Integer, default=0, nullable=False)
    error_message = Column(Text, nullable=True)
    started_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)
    completed_at = Column(DateTime, nullable=True)

    student = relationship("Student", back_populates="agent_runs")
    advisor = relationship("User", back_populates="agent_runs")
    steps = relationship("AgentStep", back_populates="run", cascade="all, delete-orphan", order_by="AgentStep.step_number")
    action_plans = relationship("ActionPlan", back_populates="run", cascade="all, delete-orphan")


class AgentStep(Base):
    """Immutable audit record of each atomic step executed by the agent."""
    __tablename__ = "agent_steps"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(Integer, ForeignKey("agent_runs.id"), nullable=False, index=True)
    step_number = Column(Integer, nullable=False)  # 1..8
    step_name = Column(String(64), nullable=False)  # e.g., LOAD_CONTEXT, READ_PREDICTION, RETRIEVE_POLICIES
    input_summary = Column(Text, nullable=False)
    output_summary = Column(Text, nullable=False)
    status = Column(String(32), default="completed", nullable=False)  # completed, failed, skipped
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    run = relationship("AgentRun", back_populates="steps")


class ActionPlan(Base):
    """Integrated advisor action plan draft synthesized by the agent, awaiting human review."""
    __tablename__ = "action_plans"

    id = Column(Integer, primary_key=True, index=True)
    student_id = Column(Integer, ForeignKey("students.id"), nullable=False, index=True)
    agent_run_id = Column(Integer, ForeignKey("agent_runs.id"), nullable=False, index=True)
    created_by_user_id = Column(Integer, ForeignKey("users.id"), nullable=False, index=True)
    status = Column(String(32), default="pending_review", nullable=False, index=True)  # pending_review, approved, partially_approved, rejected
    summary = Column(Text, nullable=False)
    items_json = Column(Text, nullable=False)  # JSON array of proposed intervention items with rationale & policy citation
    review_notes = Column(Text, nullable=True)
    reviewer_user_id = Column(Integer, ForeignKey("users.id"), nullable=True, index=True)
    reviewed_at = Column(DateTime, nullable=True)
    created_at = Column(DateTime, default=datetime.datetime.utcnow, nullable=False)

    student = relationship("Student", back_populates="action_plans")
    run = relationship("AgentRun", back_populates="action_plans")
    created_by = relationship("User", foreign_keys=[created_by_user_id], back_populates="created_action_plans")
    reviewer = relationship("User", foreign_keys=[reviewer_user_id], back_populates="reviewed_action_plans")



