"""SQLAlchemy 2.x ORM models for LABLYTICS."""
from datetime import date, datetime, timezone
import uuid

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    Float,
    ForeignKey,
    Index,
    Integer,
    JSON,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base


def _uuid() -> str:
    return str(uuid.uuid4())


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Role(Base):
    __tablename__ = "roles"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    name: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    description: Mapped[str] = mapped_column(String(255), default="", nullable=False)

    users: Mapped[list["User"]] = relationship("User", back_populates="role")


class User(Base):
    __tablename__ = "users"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    # Personal identifier stored encrypted at rest
    full_name_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role_id: Mapped[int] = mapped_column(ForeignKey("roles.id"), nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    email_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    preferred_language: Mapped[str] = mapped_column(String(10), default="en", nullable=False)
    failed_login_attempts: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    locked_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    role: Mapped["Role"] = relationship("Role", back_populates="users")
    uploads: Mapped[list["Upload"]] = relationship(
        "Upload",
        back_populates="user",
        foreign_keys="Upload.user_id",
        cascade="all, delete-orphan",
    )
    refresh_tokens: Mapped[list["RefreshToken"]] = relationship(
        "RefreshToken", back_populates="user", cascade="all, delete-orphan"
    )


class RefreshToken(Base):
    __tablename__ = "refresh_tokens"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    token_hash: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    revoked: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    user: Mapped["User"] = relationship("User", back_populates="refresh_tokens")


class ReportType(Base):
    __tablename__ = "report_types"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    code: Mapped[str] = mapped_column(String(32), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    parser_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    canonical_tests: Mapped[list["CanonicalTest"]] = relationship(
        "CanonicalTest", back_populates="report_type", cascade="all, delete-orphan"
    )


class CanonicalTest(Base):
    __tablename__ = "canonical_tests"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_name: Mapped[str] = mapped_column(String(100), unique=True, nullable=False, index=True)
    display_name: Mapped[str] = mapped_column(String(128), nullable=False)
    report_type_id: Mapped[int] = mapped_column(ForeignKey("report_types.id"), nullable=False, index=True)
    standard_unit: Mapped[str] = mapped_column(String(32), default="", nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    sort_order: Mapped[int] = mapped_column(Integer, default=0, nullable=False)

    report_type: Mapped["ReportType"] = relationship("ReportType", back_populates="canonical_tests")
    synonyms: Mapped[list["TestSynonym"]] = relationship(
        "TestSynonym", back_populates="canonical_test", cascade="all, delete-orphan"
    )


class TestSynonym(Base):
    __tablename__ = "test_synonyms"
    __table_args__ = (
        UniqueConstraint("canonical_test_id", "normalized_synonym", name="uq_test_synonym"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    canonical_test_id: Mapped[int] = mapped_column(
        ForeignKey("canonical_tests.id", ondelete="CASCADE"), nullable=False, index=True
    )
    synonym: Mapped[str] = mapped_column(String(128), nullable=False)
    normalized_synonym: Mapped[str] = mapped_column(String(128), nullable=False, index=True)
    source_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    canonical_test: Mapped["CanonicalTest"] = relationship("CanonicalTest", back_populates="synonyms")


class ParserChangeHistory(Base):
    __tablename__ = "parser_change_history"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    report_type_code: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    parser_version: Mapped[str] = mapped_column(String(32), nullable=False)
    change_summary: Mapped[str] = mapped_column(Text, nullable=False)
    changed_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class Upload(Base):
    __tablename__ = "uploads"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    original_filename_enc: Mapped[str] = mapped_column(Text, nullable=False)
    stored_filename: Mapped[str] = mapped_column(String(128), unique=True, nullable=False)
    encrypted_path: Mapped[str] = mapped_column(String(512), nullable=False)
    mime_type: Mapped[str] = mapped_column(String(100), nullable=False)
    file_extension: Mapped[str] = mapped_column(String(16), nullable=False)
    file_size_bytes: Mapped[int] = mapped_column(Integer, nullable=False)
    sha256_hash: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    page_count: Mapped[int] = mapped_column(Integer, default=1, nullable=False)

    # Status lifecycle:
    # PENDING -> PROCESSING -> NEEDS_VERIFICATION -> VERIFIED
    # Or terminal/paused: PASSWORD_REQUIRED | FAILED
    status: Mapped[str] = mapped_column(String(32), default="PENDING", nullable=False, index=True)
    error_code: Mapped[str | None] = mapped_column(String(64), nullable=True)
    error_message: Mapped[str | None] = mapped_column(Text, nullable=True)
    malware_scan_status: Mapped[str] = mapped_column(String(32), default="CLEAN_NOOP", nullable=False)

    report_type_id: Mapped[int | None] = mapped_column(ForeignKey("report_types.id"), nullable=True)
    report_date: Mapped[date | None] = mapped_column(Date, nullable=True, index=True)
    lab_name_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    # Display-only metadata from the report; NEVER used to compute or override ranges.
    patient_age_display: Mapped[str | None] = mapped_column(String(32), nullable=True)
    patient_sex_display: Mapped[str | None] = mapped_column(String(32), nullable=True)

    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    user: Mapped["User"] = relationship("User", back_populates="uploads", foreign_keys=[user_id])
    report_type: Mapped["ReportType | None"] = relationship("ReportType")
    extraction_runs: Mapped[list["ExtractionRun"]] = relationship(
        "ExtractionRun", back_populates="upload", cascade="all, delete-orphan"
    )
    results: Mapped[list["ReportResult"]] = relationship(
        "ReportResult", back_populates="upload", cascade="all, delete-orphan"
    )


class ExtractionRun(Base):
    __tablename__ = "extraction_runs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    upload_id: Mapped[str] = mapped_column(ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False, index=True)
    parser_name: Mapped[str] = mapped_column(String(64), default="generic", nullable=False)
    parser_version: Mapped[str] = mapped_column(String(32), default="1.0.0", nullable=False)
    extraction_method: Mapped[str] = mapped_column(String(32), default="text_layer", nullable=False)
    # Raw OCR text and parsed rows preserved encrypted so we keep raw + verified versions.
    raw_ocr_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    parsed_rows_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    quality_metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    blur_detected: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    low_res_warning: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    mean_confidence: Mapped[float | None] = mapped_column(Float, nullable=True)
    needs_review_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    status: Mapped[str] = mapped_column(String(32), default="COMPLETED", nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)

    upload: Mapped["Upload"] = relationship("Upload", back_populates="extraction_runs")


class ReportResult(Base):
    __tablename__ = "report_results"
    __table_args__ = (
        Index("ix_report_results_user_canonical", "user_id", "canonical_name"),
    )

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    upload_id: Mapped[str] = mapped_column(ForeignKey("uploads.id", ondelete="CASCADE"), nullable=False, index=True)
    user_id: Mapped[str] = mapped_column(ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    extraction_run_id: Mapped[str | None] = mapped_column(
        ForeignKey("extraction_runs.id", ondelete="SET NULL"), nullable=True
    )
    canonical_test_id: Mapped[int | None] = mapped_column(ForeignKey("canonical_tests.id"), nullable=True)
    canonical_name: Mapped[str] = mapped_column(String(100), nullable=False)
    printed_test_name: Mapped[str] = mapped_column(String(160), nullable=False)

    # Encrypted extracted values at rest (decrypted only for the owning user or audited admin).
    value_numeric_enc: Mapped[str | None] = mapped_column(Text, nullable=True)
    value_text_enc: Mapped[str | None] = mapped_column(Text, nullable=True)

    # Printed unit kept verbatim; normalized_unit set only when explicit conversion exists.
    unit: Mapped[str | None] = mapped_column(String(32), nullable=True)
    normalized_unit: Mapped[str | None] = mapped_column(String(32), nullable=True)

    # Reference range printed on THIS report (never globally defaulted).
    reference_low: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_high: Mapped[float | None] = mapped_column(Float, nullable=True)
    reference_text: Mapped[str | None] = mapped_column(String(160), nullable=True)

    # Neutral comparison status strictly against this report's printed range.
    range_status: Mapped[str] = mapped_column(String(32), default="NO_RANGE_PROVIDED", nullable=False)
    unit_mismatch: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)

    specimen: Mapped[str | None] = mapped_column(String(64), nullable=True)
    method: Mapped[str | None] = mapped_column(String(96), nullable=True)
    source_page: Mapped[int] = mapped_column(Integer, default=1, nullable=False)
    bbox_json: Mapped[list | None] = mapped_column(JSON, nullable=True)
    confidence: Mapped[float] = mapped_column(Float, default=0.0, nullable=False)

    # Field status: OK | NEEDS_REVIEW | MISSING
    field_status: Mapped[str] = mapped_column(String(24), default="NEEDS_REVIEW", nullable=False)

    # Verification audit metadata (required before data is considered final/confirmed).
    is_verified: Mapped[bool] = mapped_column(Boolean, default=False, nullable=False)
    verified_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    verified_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )

    upload: Mapped["Upload"] = relationship("Upload", back_populates="results")


class AuditLog(Base):
    __tablename__ = "audit_logs"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    actor_user_id: Mapped[str | None] = mapped_column(
        ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True
    )
    actor_role: Mapped[str] = mapped_column(String(32), default="SYSTEM", nullable=False)
    action: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_type: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    resource_id: Mapped[str | None] = mapped_column(String(64), nullable=True)
    target_user_id: Mapped[str | None] = mapped_column(String(36), nullable=True, index=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    ip_address: Mapped[str | None] = mapped_column(String(64), nullable=True)
    metadata_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False, index=True)


class MLModel(Base):
    __tablename__ = "ml_models"

    id: Mapped[str] = mapped_column(String(36), primary_key=True, default=_uuid)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    version: Mapped[str] = mapped_column(String(32), nullable=False, index=True)
    model_type: Mapped[str] = mapped_column(String(64), default="IsolationForest", nullable=False)
    scope: Mapped[str] = mapped_column(String(32), default="cohort_synthetic", nullable=False)
    training_data_source: Mapped[str] = mapped_column(String(64), default="synthetic", nullable=False)
    sample_count: Mapped[int] = mapped_column(Integer, default=0, nullable=False)
    artifact_path: Mapped[str | None] = mapped_column(String(512), nullable=True)
    model_card_path: Mapped[str] = mapped_column(String(512), default="ml/model_card.md", nullable=False)
    metrics_json: Mapped[dict | None] = mapped_column(JSON, nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)
    trained_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), default=_utcnow, nullable=False)


class SystemSetting(Base):
    __tablename__ = "system_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    key: Mapped[str] = mapped_column(String(64), unique=True, nullable=False, index=True)
    value_json: Mapped[dict] = mapped_column(JSON, nullable=False)
    description: Mapped[str] = mapped_column(Text, default="", nullable=False)
    updated_by: Mapped[str | None] = mapped_column(ForeignKey("users.id", ondelete="SET NULL"), nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), default=_utcnow, onupdate=_utcnow, nullable=False
    )
