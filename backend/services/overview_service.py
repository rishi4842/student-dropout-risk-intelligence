"""Cohort overview and holdout performance service."""
import json
from typing import Any, Dict

import numpy as np

from backend.core.artifacts import artifacts, dataset_df
from backend.core.config import REPORTS_DIR
from src.domain import COST_BENCHMARKS, COURSE_MAP, map_label
from src.evaluate import apply_calibrator
from src.explain import HIGH_TIER, tier as compute_tier
from src.pipeline import make_split

_overview_cache: Dict[str, Any] = {}


def get_cohort_overview(target_tag: str) -> Dict[str, Any]:
    """Build or retrieve cached holdout cohort triage distribution and priority queue."""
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

    res_json = json.load(open(REPORTS_DIR / f"test_results_xgboost_{target_tag}.json"))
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
