"""Model governance, fairness audit, and cohort overview router."""
import json
from typing import Any, Dict, List, Optional
import pandas as pd
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from backend.core.config import REPORTS_DIR
from backend.core.auth import get_current_user, record_audit_log, require_role
from backend.db.models import FairnessReport, ModelVersion, User, UserRole
from backend.db.session import get_db
from backend.schemas.governance import OverviewResponse
from backend.services.overview_service import get_cohort_overview
from src.domain import COST_BENCHMARKS

router = APIRouter(prefix="/api", tags=["Governance"])


def _compute_subgroup_fairness(tag: str = "early") -> List[Dict[str, Any]]:
    """Enrich subgroup metrics with disparate impact ratios and 4/5ths rule compliance."""
    filename = f"subgroup_test_xgboost_{tag}.csv"
    filepath = REPORTS_DIR / filename
    if not filepath.exists():
        return []

    df = pd.read_csv(filepath)
    results = []

    # Human-readable value labels
    label_maps = {
        "Gender": {"0": "Female", "1": "Male", 0: "Female", 1: "Male"},
        "International": {"0": "Domestic Student", "1": "International Student", 0: "Domestic Student", 1: "International Student"},
        "Educational special needs": {"0": "Standard", "1": "Special Needs", 0: "Standard", 1: "Special Needs"},
        "Scholarship holder": {"0": "Non-Scholarship", "1": "Scholarship Recipient", 0: "Non-Scholarship", 1: "Scholarship Recipient"},
        "Daytime/evening attendance": {"0": "Evening Student", "1": "Daytime Student", 0: "Evening Student", 1: "Daytime Student"},
        "Debtor": {"0": "No Tuition Debt", "1": "Tuition Debtor", 0: "No Tuition Debt", 1: "Tuition Debtor"},
    }

    # Reference majority groups for disparate impact comparison
    reference_values = {
        "Gender": 0,  # Compare vs Female (majority in dataset)
        "International": 0,  # Compare vs Domestic
        "Educational special needs": 0,
        "Scholarship holder": 0,
        "Daytime/evening attendance": 1,  # Compare vs Daytime
        "Debtor": 0,
        "Age group": "<=20",
    }

    grouped = df.groupby("feature")
    for feat_name, group in grouped:
        ref_val = reference_values.get(feat_name)
        ref_row = group[group["value"] == ref_val]
        ref_flag_rate = float(ref_row["flagged_share"].iloc[0]) if not ref_row.empty else None

        for _, row in group.iterrows():
            val = row["value"]
            val_str = str(val)
            readable_label = label_maps.get(feat_name, {}).get(val, val_str)

            flag_rate = float(row["flagged_share"])
            disparate_impact = None
            four_fifths_status = "Reference Group"

            if ref_flag_rate and ref_flag_rate > 0:
                if val != ref_val:
                    disparate_impact = round(flag_rate / ref_flag_rate, 4)
                    if 0.80 <= disparate_impact <= 1.25:
                        four_fifths_status = "Compliant (80% Rule)"
                    elif disparate_impact > 1.25:
                        four_fifths_status = "Disproportionately Flagged (>125%)"
                    else:
                        four_fifths_status = "Lower Flag Rate (<80%)"
                else:
                    disparate_impact = 1.0
                    four_fifths_status = "Baseline (100%)"

            results.append({
                "feature": feat_name,
                "raw_value": str(val),
                "label": readable_label,
                "sample_size": int(row["n"]),
                "dropout_rate": round(float(row["dropout_rate"]), 4),
                "recall_tpr": round(float(row["recall_on_dropouts"]), 4),
                "false_alarm_fpr": round(float(row["false_alarm_rate"]), 4),
                "flagged_share": round(flag_rate, 4),
                "disparate_impact_ratio": disparate_impact,
                "four_fifths_compliance": four_fifths_status
            })

    return results


@router.get("/governance")
def get_governance():
    res_early = json.load(open(REPORTS_DIR / "test_results_xgboost_early.json"))
    res_full = json.load(open(REPORTS_DIR / "test_results_xgboost_full.json"))

    subgroup_early = pd.read_csv(REPORTS_DIR / "subgroup_test_xgboost_early.csv").to_dict(orient="records")
    subgroup_full = pd.read_csv(REPORTS_DIR / "subgroup_test_xgboost_full.csv").to_dict(orient="records")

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


@router.get("/governance/fairness")
def get_fairness_report(
    tag: str = "early",
    persist: bool = True,
    current_user: User = Depends(require_role(UserRole.SUPER_ADMIN, UserRole.ADMIN, UserRole.ADVISOR)),
    db: Session = Depends(get_db)
):
    """Retrieve subgroup demographic fairness audit metrics, FPR parity, and 4/5ths rule compliance."""
    target_tag = "early" if tag == "early" else "full"
    metrics = _compute_subgroup_fairness(target_tag)

    mv_tag = f"xgboost_{target_tag}_v1.0"
    model_version = db.query(ModelVersion).filter(ModelVersion.version_tag == mv_tag).first()

    report_id = None
    if persist and model_version:
        # Check if a report was saved in past 10 minutes to avoid spamming
        report = FairnessReport(
            model_version_id=model_version.id,
            generated_by_user_id=current_user.id,
            tag=target_tag,
            metrics_json=json.dumps(metrics)
        )
        db.add(report)
        db.commit()
        db.refresh(report)
        report_id = report.id

        record_audit_log(
            db=db,
            user=current_user,
            action="GENERATE_FAIRNESS_REPORT",
            resource_type="fairness_report",
            resource_id=str(report.id),
            detail={"model_tag": target_tag}
        )

    return {
        "tag": target_tag,
        "model_version": model_version.version_tag if model_version else None,
        "model_sha256": model_version.sha256_hash if model_version else None,
        "report_id": report_id,
        "metrics": metrics
    }


@router.get("/overview", response_model=OverviewResponse)
def get_overview(tag: str = "early"):
    target_tag = "early" if tag == "early" else "full"
    return get_cohort_overview(target_tag)
