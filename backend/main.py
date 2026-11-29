"""FastAPI backend service for Student Retention Intelligence SaaS.
Directly uses serialized joblib pipelines and TreeSHAP explainers.
Phase 0 Hardened: strict input validation, safe CORS, formula escaping,
consistent cost benchmarks, and native type serialization.
"""
import io
import json
import os
import sys
from pathlib import Path
from typing import Any, Dict, List, Optional

# Set matplotlib cache to writable directory
os.environ["MPLCONFIGDIR"] = os.getenv("MPLCONFIGDIR", "/tmp/matplotlib")

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

import numpy as np
import pandas as pd
from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from pydantic import BaseModel

from src.domain import (COST_BENCHMARKS, COURSE_MAP, PERSONAS,
                        friendly_feature_label, map_label)
from src.evaluate import apply_calibrator
from src.explain import HIGH_TIER, fmt_value, tier as compute_tier
from src.pipeline import load_data, make_split
from src.predict import (TIER_ACTIONS, feature_specs, load_artifacts,
                         random_student, score_student, top_changes)

app = FastAPI(
    title="Student Retention Intelligence API",
    description="Machine Learning early-warning inference, TreeSHAP explainability, and intervention simulation engine",
    version="2.1.0"
)

# ------------------------------------------------------------------ SECURITY & CORS
# Configurable allowed origins; never wildcard with credentials
cors_origins_env = os.getenv("CORS_ORIGINS", "http://localhost:3000,http://127.0.0.1:3000")
allowed_origins = [o.strip() for o in cors_origins_env.split(",") if o.strip()]

app.add_middleware(
    CORSMiddleware,
    allow_origins=allowed_origins,
    allow_credentials=True,
    allow_methods=["GET", "POST", "OPTIONS"],
    allow_headers=["*"],
)

# ------------------------------------------------------------------ CACHED ARTIFACTS
print("Loading model artifacts...")
artifacts = {
    "early": load_artifacts("xgboost", "early", ROOT),
    "full": load_artifacts("xgboost", "full", ROOT)
}
dataset_df = load_data(ROOT / "data" / "data.csv")
base_dropout_rate = float((dataset_df["Target"] == "Dropout").mean())
print("Model artifacts and dataset loaded successfully.")


# ------------------------------------------------------------------ SCHEMAS & VALIDATION
class PredictRequest(BaseModel):
    tag: str = "early"  # "early" or "full"
    values: Dict[str, Any]


class SimulateRequest(BaseModel):
    tag: str = "early"
    baseline_values: Dict[str, Any]
    tutoring_boost: int = 1
    grant_relief: bool = True
    grade_boost: float = 1.0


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


# ------------------------------------------------------------------ ENDPOINTS
@app.get("/api/health")
def health():
    return {"status": "ok", "version": "2.1.0", "models": list(artifacts.keys())}


@app.get("/api/metadata")
def get_metadata():
    specs_early = feature_specs(dataset_df, artifacts["early"].features)
    specs_full = feature_specs(dataset_df, artifacts["full"].features)

    return {
        "features_early": artifacts["early"].features,
        "features_full": artifacts["full"].features,
        "threshold_early": artifacts["early"].threshold,
        "threshold_full": artifacts["full"].threshold,
        "base_dropout_rate": base_dropout_rate,
        "high_tier_cutoff": HIGH_TIER,
        "course_map": COURSE_MAP,
        "specs_early": specs_early,
        "specs_full": specs_full,
        "personas": PERSONAS,
        "cost_benchmarks": COST_BENCHMARKS
    }


@app.get("/api/random_student")
def get_random_student(tag: str = "early"):
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]
    vals, outcome = random_student(dataset_df, art.features)

    clean_vals = {
        k: int(v) if isinstance(v, (np.integer, int)) else float(v) if isinstance(v, (np.floating, float)) else v
        for k, v in vals.items()
    }
    return {"values": clean_vals, "outcome": str(outcome) if outcome is not None else None}


@app.post("/api/predict")
def predict_student(req: PredictRequest):
    target_tag = "early" if req.tag == "early" else "full"
    art = artifacts[target_tag]

    # Strict validation: reject missing or impossible values
    vals = validate_student_input(req.values, art.features)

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

    # Format SHAP contributions for clean Recharts display
    contrib = res["contributions"]
    top_items = []
    for f in contrib.head(8).index:
        v = vals.get(f, 0)
        display_label = friendly_feature_label(f, v)
        impact = float(contrib[f])
        top_items.append({
            "feature": f,
            "display": display_label,
            "impact": round(impact, 4),
            "direction": "Increases Risk" if impact > 0 else "Reduces Risk"
        })

    if len(contrib) > 8:
        rest_val = float(contrib.iloc[8:].sum())
        top_items.append({
            "feature": "other",
            "display": f"{len(contrib) - 8} Other Features Combined",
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


@app.post("/api/simulate")
def simulate_intervention(req: SimulateRequest):
    target_tag = "early" if req.tag == "early" else "full"
    art = artifacts[target_tag]

    # Validate baseline
    baseline_vals = validate_student_input(req.baseline_values, art.features)
    sim_vals = dict(baseline_vals)

    # 1. Academic Tutoring constraint
    base_enrolled = baseline_vals.get("Curricular units 1st sem (enrolled)", 0)
    base_approved = baseline_vals.get("Curricular units 1st sem (approved)", 0)

    if base_enrolled > 0:
        max_possible_boost = max(0, base_enrolled - base_approved)
        applied_boost = min(max(0, req.tutoring_boost), max_possible_boost)
        sim_vals["Curricular units 1st sem (approved)"] = base_approved + applied_boost
        sim_vals["Curricular units 1st sem (evaluations)"] = max(
            sim_vals.get("Curricular units 1st sem (evaluations)", 0),
            sim_vals["Curricular units 1st sem (approved)"]
        )
        if sim_vals["Curricular units 1st sem (approved)"] > 0 and sim_vals.get("Curricular units 1st sem (grade)", 0.0) < 10.0:
            sim_vals["Curricular units 1st sem (grade)"] = 11.5

    # 2. Financial Grant
    if req.grant_relief:
        sim_vals["Tuition fees up to date"] = 1
        sim_vals["Debtor"] = 0

    # 3. Grade boost
    if req.grade_boost > 0:
        applied_grade_boost = min(max(0.0, req.grade_boost), 5.0)
        sim_vals["Curricular units 1st sem (grade)"] = min(
            20.0, sim_vals.get("Curricular units 1st sem (grade)", 0.0) + applied_grade_boost
        )

    # If full mode, also maintain consistency in 2nd sem
    if target_tag == "full" and "Curricular units 2nd sem (enrolled)" in sim_vals:
        enr2 = sim_vals.get("Curricular units 2nd sem (enrolled)", 0)
        app2 = sim_vals.get("Curricular units 2nd sem (approved)", 0)
        if enr2 > 0 and req.tutoring_boost > 0:
            max_boost2 = max(0, enr2 - app2)
            applied2 = min(req.tutoring_boost, max_boost2)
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


@app.post("/api/batch")
async def batch_score(file: UploadFile = File(...), tag: str = "early"):
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]

    contents = await file.read()
    if len(contents) > 10 * 1024 * 1024:  # 10MB limit
        raise HTTPException(status_code=400, detail="File too large. Maximum size is 10MB.")

    try:
        sample = contents[:2048].decode("utf-8", errors="ignore")
        delim = ";" if ";" in sample else ","
        df_upload = pd.read_csv(io.BytesIO(contents), sep=delim)
    except Exception as e:
        raise HTTPException(status_code=400, detail=f"Failed to parse CSV file: {str(e)}")

    if len(df_upload) == 0:
        raise HTTPException(status_code=400, detail="Uploaded CSV file is empty.")

    # Clean whitespace and tabs from headers
    df_upload.columns = df_upload.columns.astype(str).str.strip().str.replace("\t", "")

    # Prevent CSV formula injection in string columns
    for col in df_upload.select_dtypes(include=["object"]).columns:
        df_upload[col] = df_upload[col].astype(str).apply(
            lambda x: f"'{x}" if x.startswith(("=", "+", "-", "@")) else x
        )

    # Validate required columns
    missing = [c for c in art.features if c not in df_upload.columns]
    if missing:
        raise HTTPException(
            status_code=400,
            detail=f"CSV missing {len(missing)} required features for {target_tag} pipeline: {missing[:5]}"
        )

    # Score batch
    results = []
    high_count = 0
    medium_count = 0
    low_count = 0
    flagged_count = 0

    max_rows = min(len(df_upload), 1000)
    for idx in range(max_rows):
        row = df_upload.iloc[idx]
        vals = {f: float(row[f]) if "float" in str(type(row[f])) else int(row[f]) for f in art.features}
        res = score_student(art, vals)
        r = float(res["risk"])
        tr = str(res["tier"])
        is_flagged = r >= art.threshold

        if tr == "High":
            high_count += 1
        elif tr == "Medium":
            medium_count += 1
        else:
            low_count += 1
        if is_flagged:
            flagged_count += 1

        results.append({
            "id": idx + 1,
            "risk": round(r, 4),
            "tier": tr,
            "flagged": is_flagged,
            "course": map_label(COURSE_MAP, vals.get("Course", 0), "Course"),
            "age": int(vals.get("Age at enrollment", 20)),
            "tuition_paid": bool(int(vals.get("Tuition fees up to date", 1)) == 1),
            "approved_sem1": int(vals.get("Curricular units 1st sem (approved)", 0)),
            "enrolled_sem1": int(vals.get("Curricular units 1st sem (enrolled)", 0)),
            "grade_sem1": round(float(vals.get("Curricular units 1st sem (grade)", 0.0)), 1),
            "actual_outcome": str(row["Target"]) if "Target" in df_upload.columns else None
        })

    results.sort(key=lambda x: x["risk"], reverse=True)
    avg_risk = float(np.mean([r["risk"] for r in results]))

    return {
        "total_students": len(results),
        "flagged_count": flagged_count,
        "flagged_rate": round(flagged_count / len(results), 4),
        "high_risk_count": high_count,
        "medium_risk_count": medium_count,
        "low_risk_count": low_count,
        "average_risk": round(avg_risk, 4),
        "students": results
    }


@app.get("/api/governance")
def get_governance():
    res_early = json.load(open(ROOT / "reports" / "test_results_xgboost_early.json"))
    res_full = json.load(open(ROOT / "reports" / "test_results_xgboost_full.json"))

    subgroup_early = pd.read_csv(ROOT / "reports" / "subgroup_test_xgboost_early.csv").to_dict(orient="records")
    subgroup_full = pd.read_csv(ROOT / "reports" / "subgroup_test_xgboost_full.csv").to_dict(orient="records")

    return {
        "early": res_early,
        "full": res_full,
        "subgroups_early": subgroup_early,
        "subgroups_full": subgroup_full,
        "cost_benchmarks": {
            "early": {
                "expected_cost": COST_BENCHMARKS["early"]["cost_at_threshold"],
                "cost_nobody_flagged": COST_BENCHMARKS["cost_nobody_flagged"],
                "cost_reduction_vs_nobody": f"{COST_BENCHMARKS['early']['cost_reduction_vs_nobody']:.1%}",
                "cost_all_flagged": COST_BENCHMARKS["cost_everyone_flagged"],
                "cost_reduction_vs_all": f"{COST_BENCHMARKS['early']['cost_reduction_vs_everyone']:.1%}"
            },
            "full": {
                "expected_cost": COST_BENCHMARKS["full"]["cost_at_threshold"],
                "cost_nobody_flagged": COST_BENCHMARKS["cost_nobody_flagged"],
                "cost_reduction_vs_nobody": f"{COST_BENCHMARKS['full']['cost_reduction_vs_nobody']:.1%}",
                "cost_all_flagged": COST_BENCHMARKS["cost_everyone_flagged"],
                "cost_reduction_vs_all": f"{COST_BENCHMARKS['full']['cost_reduction_vs_everyone']:.1%}"
            }
        }
    }


_overview_cache: Dict[str, Any] = {}


def _build_overview(target_tag: str) -> Dict[str, Any]:
    if target_tag in _overview_cache:
        return _overview_cache[target_tag]

    art = artifacts[target_tag]
    _, X_te, _, y_te = make_split(dataset_df, early=(target_tag == "early"))
    p_raw = art.pipe.predict_proba(X_te)[:, 0]
    risks = apply_calibrator(art.method, art.calibrator, p_raw)

    bins = []
    for b in range(10):
        lo, hi = b * 0.1, (b + 1) * 0.1
        if b == 9:
            mask = (risks >= lo) & (risks <= 1.0)
        else:
            mask = (risks >= lo) & (risks < hi)
        mid = (lo + hi) / 2.0
        zone = "High" if mid >= HIGH_TIER else ("Medium" if mid >= art.threshold else "Low")
        bins.append({
            "bucket": f"{b * 10}-{(b + 1) * 10}%",
            "count": int(mask.sum()),
            "zone": zone
        })

    tiers = [compute_tier(float(r), art.threshold) for r in risks]
    high_count = sum(1 for t_val in tiers if t_val == "High")
    medium_count = sum(1 for t_val in tiers if t_val == "Medium")
    low_count = sum(1 for t_val in tiers if t_val == "Low")

    order = np.argsort(-risks)
    med_indices = [i for i in order if tiers[i] == "Medium"][:2]
    low_indices = [i for i in order if tiers[i] == "Low"][:2]
    selected_indices = list(order[:8]) + med_indices + low_indices

    priority_students = []
    for pos in selected_indices:
        row = X_te.iloc[pos]
        row_idx = int(X_te.index[pos])
        actual = str(dataset_df.loc[row_idx, "Target"])
        vals = {f: int(row[f]) if "int" in str(type(row[f])).lower() else float(row[f]) for f in art.features}
        priority_students.append({
            "id": row_idx + 1,
            "course": map_label(COURSE_MAP, row["Course"], "Course"),
            "age": int(row["Age at enrollment"]),
            "enrolled": int(row["Curricular units 1st sem (enrolled)"]),
            "approved": int(row["Curricular units 1st sem (approved)"]),
            "grade": round(float(row["Curricular units 1st sem (grade)"]), 1),
            "tuition": bool(int(row["Tuition fees up to date"]) == 1),
            "debt": bool(int(row["Debtor"]) == 1),
            "risk": round(float(risks[pos]), 4),
            "tier": tiers[pos],
            "actual_outcome": actual,
            "values": vals
        })

    res_json = json.load(open(ROOT / "reports" / f"test_results_xgboost_{target_tag}.json"))
    payload = {
        "tag": target_tag,
        "n_test": int(len(X_te)),
        "threshold": art.threshold,
        "high_tier_cutoff": HIGH_TIER,
        "roc_auc": round(float(res_json["dropout_roc_auc"]), 3),
        "recall": round(float(res_json["at_chosen_threshold"]["recall"]), 4),
        "precision": round(float(res_json["at_chosen_threshold"]["precision"]), 4),
        "flagged_share": round(float(res_json["at_chosen_threshold"]["flagged_share"]), 4),
        "cost_reduction_nobody": f"{COST_BENCHMARKS[target_tag]['cost_reduction_vs_nobody']:.1%}",
        "cost_reduction_all": f"{COST_BENCHMARKS[target_tag]['cost_reduction_vs_everyone']:.1%}",
        "tier_counts": {
            "High": high_count,
            "Medium": medium_count,
            "Low": low_count
        },
        "risk_distribution": bins,
        "priority_students": priority_students
    }
    _overview_cache[target_tag] = payload
    return payload


@app.get("/api/overview")
def get_overview(tag: str = "early"):
    target_tag = "early" if tag == "early" else "full"
    return _build_overview(target_tag)


@app.get("/api/sample_batch")
def sample_batch(tag: str = "early", n: int = 50):
    """Score n real students from the holdout test split for instant batch demo."""
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]
    _, X_te, _, _ = make_split(dataset_df, early=(target_tag == "early"))
    sample_df = X_te.sample(n=min(n, len(X_te)), random_state=42)

    p_raw = art.pipe.predict_proba(sample_df)[:, 0]
    risks = apply_calibrator(art.method, art.calibrator, p_raw)

    results = []
    high_count = 0
    medium_count = 0
    low_count = 0
    flagged_count = 0

    for i, (row_idx, row) in enumerate(sample_df.iterrows()):
        r = float(risks[i])
        tr = compute_tier(r, art.threshold)
        is_flagged = r >= art.threshold
        if tr == "High":
            high_count += 1
        elif tr == "Medium":
            medium_count += 1
        else:
            low_count += 1
        if is_flagged:
            flagged_count += 1

        results.append({
            "id": int(row_idx) + 1,
            "risk": round(r, 4),
            "tier": tr,
            "flagged": is_flagged,
            "course": map_label(COURSE_MAP, row["Course"], "Course"),
            "age": int(row["Age at enrollment"]),
            "tuition_paid": bool(int(row["Tuition fees up to date"]) == 1),
            "approved_sem1": int(row["Curricular units 1st sem (approved)"]),
            "enrolled_sem1": int(row["Curricular units 1st sem (enrolled)"]),
            "grade_sem1": round(float(row["Curricular units 1st sem (grade)"]), 1),
            "actual_outcome": str(dataset_df.loc[row_idx, "Target"])
        })

    results.sort(key=lambda x: x["risk"], reverse=True)
    avg_risk = float(np.mean([r["risk"] for r in results]))
    return {
        "total_students": len(results),
        "flagged_count": flagged_count,
        "flagged_rate": round(flagged_count / len(results), 4),
        "high_risk_count": high_count,
        "medium_risk_count": medium_count,
        "low_risk_count": low_count,
        "average_risk": round(avg_risk, 4),
        "students": results
    }


if __name__ == "__main__":
    import uvicorn
    host = os.getenv("HOST", "127.0.0.1")
    port = int(os.getenv("PORT", 8000))
    is_dev = os.getenv("ENVIRONMENT", "production").lower() == "development"
    uvicorn.run("backend.main:app", host=host, port=port, reload=is_dev)
