"""Batch upload parsing and scoring service."""
import io
from typing import Any, Dict

import numpy as np
import pandas as pd
from fastapi import HTTPException

from backend.core.artifacts import artifacts, dataset_df
from src.domain import COURSE_MAP, map_label
from src.evaluate import apply_calibrator
from src.explain import tier as compute_tier
from src.pipeline import make_split
from src.predict import score_student


def process_batch_csv(contents: bytes, tag: str = "early") -> Dict[str, Any]:
    """Parse CSV, sanitize formula injection, validate columns, and score cohort."""
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]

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


def get_sample_batch(tag: str = "early", n: int = 50) -> Dict[str, Any]:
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
