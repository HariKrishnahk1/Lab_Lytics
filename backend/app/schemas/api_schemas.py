"""Pydantic v2 schemas for authentication, reports, extraction, trends, and admin APIs."""
from datetime import date, datetime
from typing import Any

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.core.safety import MEDICAL_DISCLAIMER


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=8, max_length=128)
    full_name: str = Field(min_length=1, max_length=120)
    preferred_language: str = Field(default="en", max_length=10)


class LoginRequest(BaseModel):
    email: EmailStr
    password: str = Field(min_length=1, max_length=128)


class RefreshRequest(BaseModel):
    refresh_token: str


class LogoutRequest(BaseModel):
    refresh_token: str | None = None


class UserSummary(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: str
    email: str
    full_name: str
    role: str
    is_active: bool
    email_verified: bool
    preferred_language: str
    created_at: datetime


class AuthResponse(BaseModel):
    access_token: str
    refresh_token: str
    token_type: str = "bearer"
    user: UserSummary
    disclaimer: str = MEDICAL_DISCLAIMER


class ChangePasswordRequest(BaseModel):
    current_password: str
    new_password: str = Field(min_length=8, max_length=128)


class UpdateProfileRequest(BaseModel):
    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    preferred_language: str | None = Field(default=None, max_length=10)


class ResultItemSchema(BaseModel):
    id: str | None = None
    canonical_name: str = Field(min_length=1, max_length=100)
    printed_test_name: str = Field(min_length=1, max_length=160)
    value_numeric: float | None = None
    value_text: str | None = None
    unit: str | None = None
    reference_low: float | None = None
    reference_high: float | None = None
    reference_text: str | None = None
    range_status: str = "NO_RANGE_PROVIDED"
    range_status_label: str = ""
    specimen: str | None = None
    method: str | None = None
    source_page: int = 1
    bbox: list[float] | None = None
    confidence: float = 0.0
    field_status: str = "NEEDS_REVIEW"
    is_verified: bool = False
    verified_by: str | None = None
    verified_at: datetime | None = None


class VerifyExtractionRequest(BaseModel):
    report_type_code: str | None = None
    report_date: date | None = None
    lab_name: str | None = None
    patient_age_display: str | None = None
    patient_sex_display: str | None = None
    rows: list[ResultItemSchema]


class AdminUpdateUserRequest(BaseModel):
    is_active: bool | None = None
    role: str | None = None
    new_password: str | None = Field(default=None, min_length=8, max_length=128)


class AdminBreakGlassRequest(BaseModel):
    reason: str = Field(min_length=10, max_length=500)


class AddSynonymRequest(BaseModel):
    canonical_test_id: int
    synonym: str = Field(min_length=1, max_length=128)
    parser_version: str = Field(default="1.1.0", max_length=32)
    change_summary: str = Field(default="Added test synonym via Admin Portal", max_length=300)


class UpdateSettingsRequest(BaseModel):
    max_upload_size_mb: int | None = Field(default=None, ge=1, le=50)
    max_pdf_pages: int | None = Field(default=None, ge=1, le=50)
    allowed_formats: list[str] | None = None
    ocr_confidence_threshold: float | None = Field(default=None, ge=0.1, le=1.0)
    trend_stability_threshold_pct: float | None = Field(default=None, ge=0.1, le=50.0)
    ml_min_samples: int | None = Field(default=None, ge=3, le=50)


class RetrainModelRequest(BaseModel):
    confirm: bool
    n_samples: int = Field(default=400, ge=100, le=5000)
    training_data_source: str = Field(default="synthetic", pattern="^(synthetic|consented)$")
