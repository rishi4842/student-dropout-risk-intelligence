"""Scoring and validation service for individual student profiles."""
from typing import Any, Dict, List

from fastapi import HTTPException

from backend.core.artifacts import artifacts
from src.domain import friendly_feature_label
from src.predict import TIER_ACTIONS, score_student


# Protected demographic attributes filtered from advisor-facing SHAP display
# (ML model calculations, weights, and feature vectors remain 100% frozen and untouched)
PROTECTED_ATTRIBUTES = {
    "Gender",
    "Marital status",
    "Nacionality",
    "International",
    "Educational special needs",
}


def validate_student_input(values: Dict[str, Any], required_features: List[str]) -> Dict[str, Any]:
    """Strictly validate student profile. Rejects missing fields and impossible ranges."""
    if not values:
        raise HTTPException(
            status_code=422,
            detail="Student profile cannot be empty. All features required."
        )

    missing = [f for f in required_features if f not in values]
    if missing:
        raise HTTPException(
            status_code=422,
            detail=f"Incomplete student profile. Missing {len(missing)} required features: {missing}"
        )

    cleaned = {}
    for f in required_features:
        raw_val = values[f]
        try:
            val = float(raw_val)
        except (ValueError, TypeError):
            raise HTTPException(
                status_code=422,
                detail=f"Invalid value for feature '{f}': '{raw_val}'. Must be numeric."
            )

        # Range and type checks
        if f == "Age at enrollment" and (val < 15 or val > 100):
            raise HTTPException(status_code=422, detail=f"Age at enrollment must be between 15 and 100 (got {val}).")

        if "grade" in f.lower():
            if "admission" in f.lower() or "previous" in f.lower():
                if val < 0.0 or val > 200.0:
                    raise HTTPException(status_code=422, detail=f"Admission grade for '{f}' must be between 0.0 and 200.0 (got {val}).")
            else:
                if val < 0.0 or val > 20.0:
                    raise HTTPException(status_code=422, detail=f"Curricular unit grade for '{f}' must be between 0.0 and 20.0 (got {val}).")

        if any(w in f.lower() for w in ["enrolled", "approved", "credited", "evaluations"]):
            if val < 0 or val > 100:
                raise HTTPException(status_code=422, detail=f"Unit count for '{f}' must be between 0 and 100 (got {val}).")

        is_integer_field = not ("grade" in f.lower() or "rate" in f.lower() or f == "GDP")
        cleaned[f] = int(val) if is_integer_field else float(val)

    # Validate logical Semester 1 academic constraints
    enr1 = cleaned.get("Curricular units 1st sem (enrolled)", 0)
    app1 = cleaned.get("Curricular units 1st sem (approved)", 0)
    eval1 = cleaned.get("Curricular units 1st sem (evaluations)", 0)
    if enr1 > 0 and app1 > enr1:
        raise HTTPException(status_code=422, detail=f"Semester 1 approved units ({app1}) cannot exceed enrolled units ({enr1}).")
    if app1 > eval1:
        raise HTTPException(status_code=422, detail=f"Semester 1 approved units ({app1}) cannot exceed evaluation moments ({eval1}).")

    # Validate Semester 2 academic constraints if full mode
    if "Curricular units 2nd sem (enrolled)" in cleaned:
        enr2 = cleaned.get("Curricular units 2nd sem (enrolled)", 0)
        app2 = cleaned.get("Curricular units 2nd sem (approved)", 0)
        eval2 = cleaned.get("Curricular units 2nd sem (evaluations)", 0)
        if enr2 > 0 and app2 > enr2:
            raise HTTPException(status_code=422, detail=f"Semester 2 approved units ({app2}) cannot exceed enrolled units ({enr2}).")
        if app2 > eval2:
            raise HTTPException(status_code=422, detail=f"Semester 2 approved units ({app2}) cannot exceed evaluation moments ({eval2}).")

    return cleaned


def score_student_profile(tag: str, raw_values: Dict[str, Any]) -> Dict[str, Any]:
    """Score validated student values, compute TreeSHAP, and construct advisor talking points."""
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]

    # Validate inputs
    vals = validate_student_input(raw_values, art.features)

    res = score_student(art, vals)
    risk = float(res["risk"])
    tier = str(res["tier"])
    raw = float(res["raw"])
    raw_probs = res.get("probs", {"Dropout": risk, "Enrolled": 0.18, "Graduate": max(0.0, 1.0 - risk - 0.18)})

    # Normalized multiclass probabilities: Dropout matches headline calibrated risk exactly; sum = 1.0
    p_drop = risk
    raw_enr = float(raw_probs.get("Enrolled", 0.0))
    raw_grad = float(raw_probs.get("Graduate", 0.0))
    sum_other = raw_enr + raw_grad
    rem = max(0.0, 1.0 - p_drop)
    if sum_other > 0:
        p_enr = rem * (raw_enr / sum_other)
        p_grad = rem * (raw_grad / sum_other)
    else:
        p_enr = 0.0
        p_grad = rem

    probs = {
        "Dropout": round(p_drop, 4),
        "Enrolled": round(p_enr, 4),
        "Graduate": round(p_grad, 4)
    }

    # Format SHAP contributions for clean display (filter protected attributes from advisor display)
    contrib = res["contributions"]
    display_contrib = contrib[~contrib.index.isin(PROTECTED_ATTRIBUTES)]

    top_items = []
    for f in display_contrib.head(8).index:
        v = vals.get(f, 0)
        display_label = friendly_feature_label(f, v)
        impact = float(display_contrib[f])
        top_items.append({
            "feature": f,
            "display": display_label,
            "impact": round(impact, 4),
            "direction": "Increases Risk" if impact > 0 else "Reduces Risk"
        })

    if len(display_contrib) > 8:
        rest_val = float(display_contrib.iloc[8:].sum())
        top_items.append({
            "feature": "other",
            "display": f"{len(display_contrib) - 8} Other Features Combined",
            "impact": round(rest_val, 4),
            "direction": "Increases Risk" if rest_val > 0 else "Reduces Risk"
        })

    # Advisor talking points
    enrolled = vals.get("Curricular units 1st sem (enrolled)", 0)
    approved = vals.get("Curricular units 1st sem (approved)", 0)
    grade = vals.get("Curricular units 1st sem (grade)", 0.0)

    talking_points = []
    if enrolled == 0:
        talking_points.append("Registration Status: Student has 0 enrolled units in Semester 1. Address matriculation, administrative holds, or leave of absence.")
    elif approved < enrolled:
        talking_points.append(f"Academic Recovery: Student did not pass {enrolled - approved} of {enrolled} enrolled units. Connect with course coordinators for remedial tutoring.")
    else:
        talking_points.append(f"Academic Momentum: Passed all {enrolled} enrolled units with an average grade of {grade:.1f}/20. Discuss honors coursework or degree pacing.")

    if vals.get("Tuition fees up to date", 1) == 0:
        talking_points.append("Financial Status: Overdue tuition payments detected. Discuss institutional emergency hardship funds or installment plans.")
    if vals.get("Debtor", 0) == 1:
        talking_points.append("Institutional Debt: Active unpaid student debts on record. Prioritize financial aid counseling.")
    if vals.get("Age at enrollment", 20) > 25:
        talking_points.append("Mature Student Support: Discuss work-life-study scheduling flexibility and adult learner peer networks.")

    review_window = "Within 7 calendar days" if tier == "High" else ("Within 30 calendar days" if tier == "Medium" else "Regular semester milestone")

    return {
        "risk": round(risk, 4),
        "tier": tier,
        "raw_p": round(raw, 4),
        "threshold": art.threshold,
        "is_flagged": risk >= art.threshold,
        "risk_gap_pp": round((risk - art.threshold) * 100, 1),
        "probs": probs,
        "contributions": top_items,
        "talking_points": talking_points,
        "suggested_action": TIER_ACTIONS[tier],
        "review_window": review_window,
        "model_version": f"xgboost_{target_tag}_v1.0"
    }
