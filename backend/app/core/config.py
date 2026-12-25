"""Application settings loaded from environment variables."""
from functools import lru_cache
from pathlib import Path
from typing import List

from cryptography.fernet import Fernet
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=(".env", "../.env"),
        env_file_encoding="utf-8",
        extra="ignore",
    )

    APP_ENV: str = "development"
    APP_NAME: str = "LABLYTICS"
    DEBUG: bool = False
    API_V1_PREFIX: str = "/api/v1"
    ALLOWED_ORIGINS: str = "http://localhost:5173,http://127.0.0.1:5173,http://localhost:3000"

    # Database: PostgreSQL in production/docker; SQLite fallback allowed for local dev/tests
    DATABASE_URL: str = "sqlite:///./lablytics_dev.db"

    # Celery / Redis
    REDIS_URL: str = "redis://localhost:6379/0"
    USE_CELERY: bool = False

    # Auth / JWT
    JWT_SECRET_KEY: str = "dev-only-insecure-secret-change-in-production-min-32-chars"
    JWT_ALGORITHM: str = "HS256"
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Encryption at rest (Fernet URL-safe base64 32-byte key)
    ENCRYPTION_KEY: str = ""

    # Upload storage (outside web root)
    UPLOAD_STORAGE_DIR: str = "./storage/encrypted_uploads"
    MAX_UPLOAD_SIZE_MB: int = 10
    MAX_PDF_PAGES: int = 10
    ALLOWED_EXTENSIONS: str = "pdf,png,jpg,jpeg"

    # OCR / Extraction
    OCR_CONFIDENCE_THRESHOLD: float = 0.75
    BLUR_VARIANCE_THRESHOLD: float = 80.0
    MIN_IMAGE_WIDTH: int = 600
    MIN_IMAGE_HEIGHT: int = 600
    TESSERACT_CMD: str = ""

    # Trends & ML
    TREND_STABILITY_THRESHOLD_PCT: float = 5.0
    ML_MIN_SAMPLES: int = 5
    ML_MODEL_DIR: str = "../ml/artifacts"

    # Malware scanner plugin: "noop" or "clamav"
    MALWARE_SCANNER_BACKEND: str = "noop"
    CLAMAV_HOST: str = "localhost"
    CLAMAV_PORT: int = 3310

    # Rate limit & lockout
    LOGIN_RATE_LIMIT: str = "10/minute"
    MAX_FAILED_LOGIN_ATTEMPTS: int = 5
    ACCOUNT_LOCKOUT_MINUTES: int = 15

    # Seed defaults (overridden by env)
    SEED_ADMIN_EMAIL: str = ""
    SEED_ADMIN_PASSWORD: str = ""
    SEED_USER_EMAIL: str = ""
    SEED_USER_PASSWORD: str = ""
    SEED_USER2_EMAIL: str = ""
    SEED_USER2_PASSWORD: str = ""

    @property
    def allowed_origins_list(self) -> List[str]:
        return [o.strip() for o in self.ALLOWED_ORIGINS.split(",") if o.strip()]

    @property
    def allowed_extensions_list(self) -> List[str]:
        return [e.strip().lower().lstrip(".") for e in self.ALLOWED_EXTENSIONS.split(",") if e.strip()]

    @property
    def storage_path(self) -> Path:
        p = Path(self.UPLOAD_STORAGE_DIR).resolve()
        p.mkdir(parents=True, exist_ok=True)
        return p

    @property
    def max_upload_size_bytes(self) -> int:
        return self.MAX_UPLOAD_SIZE_MB * 1024 * 1024

    def resolve_fernet_key(self) -> bytes:
        if self.ENCRYPTION_KEY and not self.ENCRYPTION_KEY.startswith("CHANGE_ME"):
            return self.ENCRYPTION_KEY.encode("utf-8")
        if self.APP_ENV == "production":
            raise RuntimeError("ENCRYPTION_KEY must be set in production.")
        # Deterministic dev key derived from JWT_SECRET_KEY so restarts can decrypt local dev uploads.
        import base64
        import hashlib

        digest = hashlib.sha256(self.JWT_SECRET_KEY.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(digest)


@lru_cache
def get_settings() -> Settings:
    return Settings()


def generate_new_fernet_key() -> str:
    return Fernet.generate_key().decode("utf-8")
