"""Database-backed dynamic system settings with safe defaults."""
from typing import Any

from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.db.models import SystemSetting

DEFAULT_SETTINGS_DEFS: dict[str, tuple[Any, str]] = {
    "max_upload_size_mb": (10, "Maximum upload file size in megabytes."),
    "max_pdf_pages": (10, "Maximum number of pages allowed per PDF report."),
    "allowed_formats": (["pdf", "png", "jpg", "jpeg"], "Allowed lab report file extensions."),
    "ocr_confidence_threshold": (0.75, "Confidence score below which extracted fields require review."),
    "trend_stability_threshold_pct": (5.0, "Percent change threshold within which a trend is labeled stable."),
    "ml_min_samples": (5, "Minimum confirmed data points required for personal Isolation Forest analysis."),
}


def ensure_default_settings(db: Session) -> None:
    env_cfg = get_settings()
    overrides = {
        "max_upload_size_mb": env_cfg.MAX_UPLOAD_SIZE_MB,
        "max_pdf_pages": env_cfg.MAX_PDF_PAGES,
        "allowed_formats": env_cfg.allowed_extensions_list,
        "ocr_confidence_threshold": env_cfg.OCR_CONFIDENCE_THRESHOLD,
        "trend_stability_threshold_pct": env_cfg.TREND_STABILITY_THRESHOLD_PCT,
        "ml_min_samples": env_cfg.ML_MIN_SAMPLES,
    }
    changed = False
    for key, (default_val, desc) in DEFAULT_SETTINGS_DEFS.items():
        existing = db.query(SystemSetting).filter(SystemSetting.key == key).first()
        if existing is None:
            db.add(
                SystemSetting(
                    key=key,
                    value_json={"value": overrides.get(key, default_val)},
                    description=desc,
                )
            )
            changed = True
    if changed:
        db.commit()


def get_setting_value(db: Session, key: str) -> Any:
    row = db.query(SystemSetting).filter(SystemSetting.key == key).first()
    if row and isinstance(row.value_json, dict) and "value" in row.value_json:
        return row.value_json["value"]
    return DEFAULT_SETTINGS_DEFS[key][0]


def get_all_settings_map(db: Session) -> dict[str, Any]:
    ensure_default_settings(db)
    rows = db.query(SystemSetting).all()
    return {
        row.key: (row.value_json.get("value") if isinstance(row.value_json, dict) else row.value_json)
        for row in rows
    }
