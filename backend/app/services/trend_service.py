"""Trend calculation service strictly enforcing confirmed data, per-report ranges,
explicit unit compatibility, and non-interpolated missing-data gaps.
"""
from datetime import date
from typing import Any

from sqlalchemy.orm import Session

from app.core.encryption import decrypt_text
from app.core.safety import (
    MEDICAL_DISCLAIMER,
    NON_DIAGNOSTIC_ML_NOTE,
    TREND_CHANGE_LABELS,
)
from app.db.models import CanonicalTest, ReportResult, Upload
from app.services.ml_service import detect_personal_outliers
from app.services.range_service import describe_range_status, evaluate_range_status
from app.services.unit_service import convert_value, normalize_unit_string


def _compute_change_indicator(
    previous: float | None,
    current: float | None,
    stability_threshold_pct: float,
) -> tuple[str, float | None, str]:
    if previous is None or current is None:
        return "insufficient_data", None, TREND_CHANGE_LABELS["insufficient_data"]
    if previous == 0:
        if current == 0:
            return "stable", 0.0, TREND_CHANGE_LABELS["stable"]
        direction = "increased" if current > 0 else "decreased"
        return direction, None, TREND_CHANGE_LABELS[direction]
    pct_change = ((current - previous) / abs(previous)) * 100.0
    if abs(pct_change) <= stability_threshold_pct:
        return "stable", round(pct_change, 2), TREND_CHANGE_LABELS["stable"]
    direction = "increased" if pct_change > 0 else "decreased"
    return direction, round(pct_change, 2), TREND_CHANGE_LABELS[direction]


def build_trend_response(
    db: Session,
    *,
    user_id: str,
    canonical_name: str,
    stability_threshold_pct: float = 5.0,
    min_ml_samples: int = 5,
) -> dict[str, Any]:
    canonical_meta = (
        db.query(CanonicalTest).filter(CanonicalTest.canonical_name == canonical_name).first()
    )
    target_unit = canonical_meta.standard_unit if canonical_meta else None
    display_name = canonical_meta.display_name if canonical_meta else canonical_name.replace("_", " ").title()

    # Fetch ALL confirmed uploads for this user so missing tests show explicit null gaps
    # (never interpolate or forward-fill!).
    confirmed_uploads = (
        db.query(Upload)
        .filter(Upload.user_id == user_id, Upload.is_verified.is_(True))
        .order_by(Upload.report_date.asc().nulls_last(), Upload.created_at.asc())
        .all()
    )

    confirmed_results = (
        db.query(ReportResult)
        .join(Upload, ReportResult.upload_id == Upload.id)
        .filter(
            ReportResult.user_id == user_id,
            ReportResult.canonical_name == canonical_name,
            ReportResult.is_verified.is_(True),
            Upload.is_verified.is_(True),
        )
        .all()
    )
    result_by_upload: dict[str, ReportResult] = {r.upload_id: r for r in confirmed_results}

    # If canonical test has no standard unit, anchor to first non-null printed unit.
    if not target_unit:
        for r in confirmed_results:
            if r.unit:
                target_unit = normalize_unit_string(r.unit)
                break

    points: list[dict[str, Any]] = []
    compatible_values: list[float] = []
    compatible_point_indices: list[int] = []
    unit_mismatch_found = False

    for upload in confirmed_uploads:
        res = result_by_upload.get(upload.id)
        report_dt: date | None = upload.report_date or upload.created_at.date()
        date_str = report_dt.isoformat() if report_dt else upload.created_at.date().isoformat()

        if res is None:
            # Missing test in this report -> explicit gap (null value, NEVER interpolated).
            points.append(
                {
                    "upload_id": upload.id,
                    "date": date_str,
                    "value": None,
                    "raw_value": None,
                    "unit": None,
                    "printed_unit": None,
                    "unit_mismatch": False,
                    "converted": False,
                    "reference_low": None,
                    "reference_high": None,
                    "reference_text": None,
                    "range_status": "MISSING_IN_REPORT",
                    "range_status_label": "Test not present in this report",
                    "is_missing": True,
                    "is_outlier": False,
                    "outlier_rank": None,
                    "outlier_score": None,
                    "outlier_label": None,
                }
            )
            continue

        raw_val_str = decrypt_text(res.value_numeric_enc)
        raw_val = float(raw_val_str) if raw_val_str is not None else None

        conv = convert_value(canonical_name, raw_val, res.unit, target_unit)
        ref_low_conv = convert_value(canonical_name, res.reference_low, res.unit, target_unit)
        ref_high_conv = convert_value(canonical_name, res.reference_high, res.unit, target_unit)

        if conv.unit_mismatch:
            unit_mismatch_found = True

        # Keep chart value as None if unit mismatch blocks apples-to-apples plotting.
        plot_value = None if conv.unit_mismatch else conv.value
        plot_low = None if ref_low_conv.unit_mismatch else ref_low_conv.value
        plot_high = None if ref_high_conv.unit_mismatch else ref_high_conv.value

        r_status = evaluate_range_status(raw_val, res.reference_low, res.reference_high)

        idx = len(points)
        points.append(
            {
                "upload_id": upload.id,
                "date": date_str,
                "value": plot_value,
                "raw_value": raw_val,
                "unit": conv.unit,
                "printed_unit": res.unit,
                "unit_mismatch": conv.unit_mismatch,
                "converted": conv.converted,
                "reference_low": plot_low,
                "reference_high": plot_high,
                "reference_text": res.reference_text,
                "range_status": r_status,
                "range_status_label": describe_range_status(r_status),
                "is_missing": raw_val is None,
                "is_outlier": False,
                "outlier_rank": None,
                "outlier_score": None,
                "outlier_label": None,
            }
        )
        if plot_value is not None:
            compatible_values.append(plot_value)
            compatible_point_indices.append(idx)

    # Filter trailing/leading reports that never had this test ONLY if user has none,
    # otherwise keep reports between first and last occurrence so gaps remain visible!
    if compatible_point_indices:
        first_idx = min(compatible_point_indices)
        last_idx = max(compatible_point_indices)
        trimmed_points = points[first_idx : last_idx + 1]
        offset = first_idx
    else:
        trimmed_points = [p for p in points if not p["is_missing"] or p["unit_mismatch"]]
        offset = 0

    compatible_count = len(compatible_values)
    has_trend = compatible_count >= 2

    # Change indicator between last two compatible confirmed points.
    if compatible_count >= 2:
        change_dir, pct_change, change_label = _compute_change_indicator(
            compatible_values[-2], compatible_values[-1], stability_threshold_pct
        )
    else:
        change_dir, pct_change, change_label = (
            "insufficient_data",
            None,
            TREND_CHANGE_LABELS["insufficient_data"],
        )

    # Statistical IsolationForest outlier analysis over user's own history.
    ml_summary = detect_personal_outliers(compatible_values, min_samples=min_ml_samples)
    if ml_summary.eligible:
        for orig_idx, p_res in zip(compatible_point_indices, ml_summary.point_results):
            adj_idx = orig_idx - offset
            if 0 <= adj_idx < len(trimmed_points):
                trimmed_points[adj_idx]["is_outlier"] = p_res.is_outlier
                trimmed_points[adj_idx]["outlier_rank"] = p_res.relative_rank
                trimmed_points[adj_idx]["outlier_score"] = p_res.anomaly_score
                trimmed_points[adj_idx]["outlier_label"] = p_res.label

    return {
        "disclaimer": MEDICAL_DISCLAIMER,
        "canonical_name": canonical_name,
        "display_name": display_name,
        "unit": target_unit,
        "compatible_report_count": compatible_count,
        "has_trend": has_trend,
        "trend_message": (
            None if has_trend else "Upload another report to see trends."
        ),
        "unit_mismatch_detected": unit_mismatch_found,
        "change_indicator": change_dir,
        "change_percent": pct_change,
        "change_label": change_label,
        "stability_threshold_pct": stability_threshold_pct,
        "ml_analysis": {
            "eligible": ml_summary.eligible,
            "sample_count": ml_summary.sample_count,
            "min_samples_required": ml_summary.min_samples_required,
            "message": ml_summary.message,
            "note": NON_DIAGNOSTIC_ML_NOTE,
        },
        "points": trimmed_points,
    }
