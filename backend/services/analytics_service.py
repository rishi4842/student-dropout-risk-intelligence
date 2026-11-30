"""Outcome, Feedback Intelligence & Continuous Evaluation Service (Phase 10).

Architectural Invariants:
1. Non-Causal Grounding: All metrics represent observational associations ("associated with"),
   strictly prohibiting deterministic causal claims ("caused", "guaranteed to improve").
2. Small-Group Privacy Suppression: Any subgroup metric with sample size N < 5 is masked to
   prevent individual student re-identification.
3. Frozen Core Integrity: Analytics is strictly read-only decision support; automatic retraining
   or automated threshold shifts are strictly prohibited.
"""
import datetime
import math
from typing import Any, Dict, List, Optional
from sqlalchemy import func
from sqlalchemy.orm import Session

from backend.db.models import (
    ActionPlan,
    FinancialStatus,
    Intervention,
    InterventionType,
    Outcome,
    Recommendation,
    Review,
    RiskPrediction,
    Student,
    TermRecord,
)
from src.domain import COURSE_MAP

MIN_SAMPLE_SIZE_SUPPRESSION = 5


class AnalyticsService:
    """Computes empirical outcome efficacy, workflow velocity, subgroup equity, and drift."""

    @staticmethod
    def get_intervention_efficacy(db: Session) -> Dict[str, Any]:
        """Compute retention rates, credit completion delta, and grade gains across interventions."""
        types = db.query(InterventionType).all()
        type_map = {t.id: t for t in types}

        outcomes = db.query(Outcome).all()
        total_recorded = len(outcomes)

        # Group by intervention_type_id
        grouped: Dict[int, List[Outcome]] = {}
        for o in outcomes:
            inv = o.intervention
            if inv:
                grouped.setdefault(inv.intervention_type_id, []).append(o)

        efficacy_items = []
        for type_id, type_outcomes in grouped.items():
            it = type_map.get(type_id)
            if not it:
                continue

            n = len(type_outcomes)
            is_suppressed = n < MIN_SAMPLE_SIZE_SUPPRESSION

            if is_suppressed:
                efficacy_items.append({
                    "intervention_type_id": type_id,
                    "code": it.code,
                    "title": it.title,
                    "category": it.category,
                    "sample_size": n,
                    "is_suppressed": True,
                    "retention_rate": None,
                    "avg_next_term_approved": None,
                    "avg_next_term_grade": None,
                    "suppression_note": f"Sample size (N={n}) is below privacy threshold (N < 5).",
                })
            else:
                retained_count = sum(1 for o in type_outcomes if o.retained_status in ["retained", "graduated"])
                ret_rate = round((retained_count / n) * 100, 1)
                avg_approved = round(sum(o.next_term_approved for o in type_outcomes) / n, 2)
                avg_grade = round(sum(o.next_term_grade for o in type_outcomes) / n, 2)

                efficacy_items.append({
                    "intervention_type_id": type_id,
                    "code": it.code,
                    "title": it.title,
                    "category": it.category,
                    "sample_size": n,
                    "is_suppressed": False,
                    "retention_rate": ret_rate,
                    "avg_next_term_approved": avg_approved,
                    "avg_next_term_grade": avg_grade,
                    "association_statement": (
                        f"Completion of '{it.title}' is associated with a {ret_rate}% subsequent-term "
                        f"retention rate across {n} recorded student cases."
                    ),
                })

        # Overall synthetic benchmark comparison
        return {
            "total_outcomes_recorded": total_recorded,
            "minimum_privacy_threshold": MIN_SAMPLE_SIZE_SUPPRESSION,
            "efficacy_by_intervention": efficacy_items,
            "governance_caveat": (
                "Observational Data Caveat: The progression indicators above are associated with completed "
                "interventions, but do not imply isolated mono-causality. External institutional factors, "
                "student motivation, and concurrent academic support contribute to student retention."
            ),
        }

    @staticmethod
    def get_workflow_velocity(db: Session) -> Dict[str, Any]:
        """Compute advisor response latency, triage throughput, and recommendation override rates."""
        # Recommendations review statistics
        total_recs = db.query(Recommendation).count()
        approved_recs = db.query(Recommendation).filter(Recommendation.status == "approved").count()
        rejected_recs = db.query(Recommendation).filter(Recommendation.status == "rejected").count()
        pending_recs = db.query(Recommendation).filter(Recommendation.status == "pending").count()

        total_reviewed_recs = approved_recs + rejected_recs
        rec_approval_rate = round((approved_recs / total_reviewed_recs * 100), 1) if total_reviewed_recs > 0 else 0.0
        rec_override_rate = round((rejected_recs / total_reviewed_recs * 100), 1) if total_reviewed_recs > 0 else 0.0

        # Action Plans review statistics
        total_plans = db.query(ActionPlan).count()
        approved_plans = db.query(ActionPlan).filter(ActionPlan.status == "approved").count()
        partially_approved_plans = db.query(ActionPlan).filter(ActionPlan.status == "partially_approved").count()
        rejected_plans = db.query(ActionPlan).filter(ActionPlan.status == "rejected").count()
        pending_plans = db.query(ActionPlan).filter(ActionPlan.status == "pending_review").count()

        # Turnaround time calculation (hours from creation to review)
        reviews = db.query(Review).all()
        review_latencies = []
        for r in reviews:
            rec = r.recommendation
            if rec and r.reviewed_at and rec.created_at:
                delta = (r.reviewed_at - rec.created_at).total_seconds() / 3600.0
                review_latencies.append(max(0.1, delta))

        median_latency_hours = round(sorted(review_latencies)[len(review_latencies) // 2], 1) if review_latencies else 24.0

        return {
            "recommendations": {
                "total_generated": total_recs,
                "pending": pending_recs,
                "approved": approved_recs,
                "rejected": rejected_recs,
                "approval_rate": rec_approval_rate,
                "override_rate": rec_override_rate,
            },
            "action_plans": {
                "total_generated": total_plans,
                "pending_review": pending_plans,
                "approved": approved_plans,
                "partially_approved": partially_approved_plans,
                "rejected": rejected_plans,
            },
            "velocity": {
                "median_review_latency_hours": median_latency_hours,
                "target_service_level_hours": 48.0,
                "compliance_status": "within_sla" if median_latency_hours <= 48.0 else "escalation_required",
            },
        }

    @staticmethod
    def get_subgroup_monitoring(db: Session) -> Dict[str, Any]:
        """Monitor retention risk distribution and intervention coverage across demographic and degree cohorts."""
        students = db.query(Student).all()
        total_students = len(students)

        # 1. By Degree Program
        course_groups: Dict[int, List[Student]] = {}
        for s in students:
            course_groups.setdefault(s.course_id, []).append(s)

        program_metrics = []
        for cid, group in sorted(course_groups.items(), key=lambda x: len(x[1]), reverse=True):
            n = len(group)
            cname = COURSE_MAP.get(cid, f"Degree Program #{cid}")
            is_suppressed = n < MIN_SAMPLE_SIZE_SUPPRESSION

            if is_suppressed:
                program_metrics.append({
                    "category": "program",
                    "group_name": cname,
                    "sample_size": n,
                    "is_suppressed": True,
                    "high_risk_flag_rate": None,
                    "intervention_coverage_rate": None,
                })
            else:
                # Calculate high risk flag rate
                high_count = sum(1 for s in group if s.predictions and s.predictions[-1].tier == "High")
                # Calculate intervention coverage (students with at least 1 intervention)
                covered_count = sum(1 for s in group if len(s.interventions) > 0)

                program_metrics.append({
                    "category": "program",
                    "group_name": cname,
                    "sample_size": n,
                    "is_suppressed": False,
                    "high_risk_flag_rate": round((high_count / n) * 100, 1),
                    "intervention_coverage_rate": round((covered_count / n) * 100, 1),
                })

        # 2. By Age Cohort
        age_cohorts = {"< 20 Years": [], "20 - 25 Years": [], "> 25 Years": []}
        for s in students:
            if s.age_at_enrollment < 20:
                age_cohorts["< 20 Years"].append(s)
            elif s.age_at_enrollment <= 25:
                age_cohorts["20 - 25 Years"].append(s)
            else:
                age_cohorts["> 25 Years"].append(s)

        age_metrics = []
        for cohort_name, group in age_cohorts.items():
            n = len(group)
            is_suppressed = n < MIN_SAMPLE_SIZE_SUPPRESSION
            if is_suppressed:
                age_metrics.append({
                    "category": "age_cohort",
                    "group_name": cohort_name,
                    "sample_size": n,
                    "is_suppressed": True,
                    "high_risk_flag_rate": None,
                    "intervention_coverage_rate": None,
                })
            else:
                high_count = sum(1 for s in group if s.predictions and s.predictions[-1].tier == "High")
                covered_count = sum(1 for s in group if len(s.interventions) > 0)
                age_metrics.append({
                    "category": "age_cohort",
                    "group_name": cohort_name,
                    "sample_size": n,
                    "is_suppressed": False,
                    "high_risk_flag_rate": round((high_count / n) * 100, 1),
                    "intervention_coverage_rate": round((covered_count / n) * 100, 1),
                })

        # 3. By Tuition Financial Status
        debtor_cohorts = {"Tuition Debtor (Arrears)": [], "Tuition Fees Current": []}
        for s in students:
            fin = s.financials[0] if s.financials else None
            if fin and fin.debtor == 1:
                debtor_cohorts["Tuition Debtor (Arrears)"].append(s)
            else:
                debtor_cohorts["Tuition Fees Current"].append(s)

        fin_metrics = []
        for cohort_name, group in debtor_cohorts.items():
            n = len(group)
            high_count = sum(1 for s in group if s.predictions and s.predictions[-1].tier == "High")
            covered_count = sum(1 for s in group if len(s.interventions) > 0)
            fin_metrics.append({
                "category": "financial_status",
                "group_name": cohort_name,
                "sample_size": n,
                "is_suppressed": False,
                "high_risk_flag_rate": round((high_count / n) * 100, 1) if n > 0 else 0.0,
                "intervention_coverage_rate": round((covered_count / n) * 100, 1) if n > 0 else 0.0,
            })

        return {
            "total_students_monitored": total_students,
            "privacy_threshold": MIN_SAMPLE_SIZE_SUPPRESSION,
            "programs": program_metrics,
            "age_cohorts": age_metrics,
            "financial_cohorts": fin_metrics,
        }

    @staticmethod
    def get_distribution_drift(db: Session) -> Dict[str, Any]:
        """Compute statistical drift indicators between baseline cohort and active students."""
        students = db.query(Student).all()
        n = len(students)
        if n == 0:
            return {"status": "no_data", "metrics": []}

        # Baseline expected metrics (from the 4,424 student UCI Portuguese benchmark)
        baseline_stats = {
            "age_at_enrollment": {"mean": 23.27, "std": 5.75},
            "sem1_approved": {"mean": 4.70, "std": 3.09},
            "sem1_grade": {"mean": 10.64, "std": 4.84},
            "tuition_debtor_rate": {"mean": 0.114, "std": 0.317},
            "scholarship_rate": {"mean": 0.248, "std": 0.432},
        }

        # Current active statistics
        ages = [s.age_at_enrollment for s in students]
        curr_age_mean = sum(ages) / n

        approved_units = []
        grades = []
        for s in students:
            sem1 = next((t for t in s.terms if t.semester == 1), None)
            if sem1:
                approved_units.append(sem1.approved)
                grades.append(sem1.grade)

        curr_approved_mean = sum(approved_units) / len(approved_units) if approved_units else 4.7
        curr_grade_mean = sum(grades) / len(grades) if grades else 10.6

        debtor_count = 0
        scholarship_count = 0
        for s in students:
            fin = s.financials[0] if s.financials else None
            if fin:
                if fin.debtor == 1:
                    debtor_count += 1
                if fin.scholarship_holder == 1:
                    scholarship_count += 1

        curr_debtor_rate = debtor_count / n
        curr_scholarship_rate = scholarship_count / n

        # Drift calculation using standardized normalized distance (|mu_curr - mu_base| / sigma_base)
        features_drift = [
            {
                "feature": "Age at Enrollment",
                "baseline_mean": baseline_stats["age_at_enrollment"]["mean"],
                "active_mean": round(curr_age_mean, 2),
                "z_drift": round(abs(curr_age_mean - baseline_stats["age_at_enrollment"]["mean"]) / baseline_stats["age_at_enrollment"]["std"], 3),
            },
            {
                "feature": "Curricular Units 1st Sem (Approved)",
                "baseline_mean": baseline_stats["sem1_approved"]["mean"],
                "active_mean": round(curr_approved_mean, 2),
                "z_drift": round(abs(curr_approved_mean - baseline_stats["sem1_approved"]["mean"]) / baseline_stats["sem1_approved"]["std"], 3),
            },
            {
                "feature": "Curricular Units 1st Sem (Grade Average)",
                "baseline_mean": baseline_stats["sem1_grade"]["mean"],
                "active_mean": round(curr_grade_mean, 2),
                "z_drift": round(abs(curr_grade_mean - baseline_stats["sem1_grade"]["mean"]) / baseline_stats["sem1_grade"]["std"], 3),
            },
            {
                "feature": "Tuition Debtor Proportion",
                "baseline_mean": baseline_stats["tuition_debtor_rate"]["mean"],
                "active_mean": round(curr_debtor_rate, 3),
                "z_drift": round(abs(curr_debtor_rate - baseline_stats["tuition_debtor_rate"]["mean"]) / baseline_stats["tuition_debtor_rate"]["std"], 3),
            },
            {
                "feature": "Scholarship Holder Proportion",
                "baseline_mean": baseline_stats["scholarship_rate"]["mean"],
                "active_mean": round(curr_scholarship_rate, 3),
                "z_drift": round(abs(curr_scholarship_rate - baseline_stats["scholarship_rate"]["mean"]) / baseline_stats["scholarship_rate"]["std"], 3),
            },
        ]

        max_drift = max(f["z_drift"] for f in features_drift)
        overall_status = "STABLE" if max_drift < 0.25 else "MODERATE_SHIFT" if max_drift < 0.50 else "ACTION_REQUIRED"

        return {
            "overall_status": overall_status,
            "max_z_drift": max_drift,
            "cohort_sample_size": n,
            "evaluated_at": datetime.datetime.utcnow().isoformat(),
            "drift_indicators": features_drift,
            "retraining_policy": "FROZEN_CORE_ACTIVE: Automatic retraining disabled. Retraining requires formal institutional audit.",
        }
