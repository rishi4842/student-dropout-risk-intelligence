"""Batch scoring and cohort sampling router."""
from fastapi import APIRouter, File, UploadFile

from backend.schemas.batch import BatchScoreResponse
from backend.services.batch_service import get_sample_batch, process_batch_csv

router = APIRouter(prefix="/api", tags=["Batch"])


@router.post("/batch", response_model=BatchScoreResponse)
async def batch_score(file: UploadFile = File(...), tag: str = "early"):
    contents = await file.read()
    return process_batch_csv(contents, tag=tag)


@router.get("/sample_batch", response_model=BatchScoreResponse)
def sample_batch(tag: str = "early", n: int = 50):
    return get_sample_batch(tag=tag, n=n)
