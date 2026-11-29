"""Simulation service for What-If intervention scenarios."""
from typing import Any, Dict

import numpy as np

from backend.core.artifacts import artifacts
from backend.services.scoring_service import validate_student_input
from src.predict import score_student


def simulate_student_intervention(
    tag: str,
    baseline_values: Dict[str, Any],
    tutoring_boost: int = 1,
    grant_relief: bool = True,
    grade_boost: float = 1.0
) -> Dict[str, Any]:
    """Simulate intervention packages on a student profile and calculate predicted risk reduction."""
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]

    # Validate baseline inputs
    baseline_vals = validate_student_input(baseline_values, art.features)
    sim_vals = dict(baseline_vals)

    # 1. Academic Tutoring constraint
    base_enrolled = baseline_vals.get("Curricular units 1st sem (enrolled)", 0)
    base_approved = baseline_vals.get("Curricular units 1st sem (approved)", 0)

    if base_enrolled > 0:
        max_possible_boost = max(0, base_enrolled - base_approved)
        applied_boost = min(max(0, tutoring_boost), max_possible_boost)
        sim_vals["Curricular units 1st sem (approved)"] = base_approved + applied_boost
        sim_vals["Curricular units 1st sem (evaluations)"] = max(
            sim_vals.get("Curricular units 1st sem (evaluations)", 0),
            sim_vals["Curricular units 1st sem (approved)"]
        )
        if sim_vals["Curricular units 1st sem (approved)"] > 0 and sim_vals.get("Curricular units 1st sem (grade)", 0.0) < 10.0:
            sim_vals["Curricular units 1st sem (grade)"] = 11.5

    # 2. Financial Grant
    if grant_relief:
        sim_vals["Tuition fees up to date"] = 1
        sim_vals["Debtor"] = 0

    # 3. Grade boost
    if grade_boost > 0:
        applied_grade_boost = min(max(0.0, grade_boost), 5.0)
        sim_vals["Curricular units 1st sem (grade)"] = min(
            20.0, sim_vals.get("Curricular units 1st sem (grade)", 0.0) + applied_grade_boost
        )

    # Maintain consistency in 2nd sem if full mode
    if target_tag == "full" and "Curricular units 2nd sem (enrolled)" in sim_vals:
        enr2 = sim_vals.get("Curricular units 2nd sem (enrolled)", 0)
        app2 = sim_vals.get("Curricular units 2nd sem (approved)", 0)
        if enr2 > 0 and tutoring_boost > 0:
            max_boost2 = max(0, enr2 - app2)
            applied2 = min(tutoring_boost, max_boost2)
            sim_vals["Curricular units 2nd sem (approved)"] = app2 + applied2
            sim_vals["Curricular units 2nd sem (evaluations)"] = max(
                sim_vals.get("Curricular units 2nd sem (evaluations)", 0),
                sim_vals["Curricular units 2nd sem (approved)"]
            )
            if sim_vals["Curricular units 2nd sem (approved)"] > 0 and sim_vals.get("Curricular units 2nd sem (grade)", 0.0) < 10.0:
                sim_vals["Curricular units 2nd sem (grade)"] = 11.5

    base_score = score_student(art, baseline_vals)
    sim_score = score_student(art, sim_vals)

    base_risk = float(base_score["risk"])
    sim_risk = float(sim_score["risk"])

    clean_vals = {
        k: int(v) if isinstance(v, (np.integer, int)) else float(v) if isinstance(v, (np.floating, float)) else v
        for k, v in sim_vals.items()
    }

    return {
        "baseline_risk": round(base_risk, 4),
        "baseline_tier": base_score["tier"],
        "simulated_risk": round(sim_risk, 4),
        "simulated_tier": sim_score["tier"],
        "risk_diff": round(sim_risk - base_risk, 4),
        "validated_values": clean_vals
    }
