"""Pydantic schemas for data import batches and validation."""
import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel


class ImportValidationErrorItem(BaseModel):
    row_number: int
    error: str


class ImportValidationResponse(BaseModel):
    filename: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    is_ready_for_import: bool
    errors: List[ImportValidationErrorItem]


class ImportBatchResponse(BaseModel):
    id: int
    batch_ref: str
    filename: str
    uploaded_by_username: str
    total_rows: int
    valid_rows: int
    invalid_rows: int
    status: str
    error_summary: Optional[str] = None
    created_at: datetime.datetime
