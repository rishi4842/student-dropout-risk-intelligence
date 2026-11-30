"""Prediction and random student sampling router."""
import numpy as np
from fastapi import APIRouter

from backend.core.artifacts import artifacts, dataset_df
from backend.schemas.predict import PredictRequest, PredictResponse
from backend.services.scoring_service import score_student_profile
from src.predict import random_student

router = APIRouter(prefix="/api", tags=["Scoring"])


@router.get("/random_student")
def get_random_student(tag: str = "early"):
    target_tag = "early" if tag == "early" else "full"
    art = artifacts[target_tag]
    vals, outcome = random_student(dataset_df, art.features)

    clean_vals = {
        k: int(v) if isinstance(v, (np.integer, int)) else float(v) if isinstance(v, (np.floating, float)) else v
        for k, v in vals.items()
    }
    return {"values": clean_vals, "outcome": str(outcome) if outcome is not None else None}


@router.post("/predict", response_model=PredictResponse)
def predict_student(req: PredictRequest):
    return score_student_profile(req.tag, req.values)
