"""Model governance and cohort overview router."""
import json
import pandas as pd
from fastapi import APIRouter

from backend.core.config import REPORTS_DIR
from backend.schemas.governance import OverviewResponse
from backend.services.overview_service import get_cohort_overview
from src.domain import COST_BENCHMARKS

router = APIRouter(prefix="/api", tags=["Governance"])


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


@router.get("/overview", response_model=OverviewResponse)
def get_overview(tag: str = "early"):
    target_tag = "early" if tag == "early" else "full"
    return get_cohort_overview(target_tag)
