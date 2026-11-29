"""Health check and metadata router."""
from fastapi import APIRouter

from backend.core.artifacts import (artifacts, base_dropout_rate, dataset_df,
                                    verify_model_checksums)
from src.domain import COST_BENCHMARKS, COURSE_MAP, PERSONAS
from src.explain import HIGH_TIER
from src.predict import feature_specs

router = APIRouter(prefix="/api", tags=["System"])


@router.get("/health")
def health():
    return {
        "status": "ok",
        "version": "2.1.0",
        "models": list(artifacts.keys()),
        "integrity_verified": verify_model_checksums()
    }


@router.get("/metadata")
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
