"""Pydantic schemas for authentication and user management."""
import datetime
from typing import Any, Dict, List, Optional
from pydantic import BaseModel, ConfigDict, Field


class LoginRequest(BaseModel):
    username: str = Field(..., min_length=2)
    password: str = Field(..., min_length=4)


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    username: str
    email: str
    role: str
    is_active: bool
    created_at: datetime.datetime


class CreateUserRequest(BaseModel):
    username: str = Field(..., min_length=3, max_length=32)
    email: str = Field(..., min_length=5)
    password: str = Field(..., min_length=6)
    role: str = Field(..., description="super_admin, admin, advisor, counselor")


class AssignStudentRequest(BaseModel):
    student_id: int
    advisor_user_id: int


class ReferStudentRequest(BaseModel):
    student_id: int
    counselor_user_id: int
    reason: str


class AuditLogItem(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    user_id: Optional[int] = None
    username: Optional[str] = None
    action: str
    resource_type: str
    resource_id: Optional[str] = None
    detail_json: Optional[str] = None
    ip_address: Optional[str] = None
    timestamp: datetime.datetime
