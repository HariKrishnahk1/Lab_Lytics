"""Statistical-only anomaly detection using scikit-learn IsolationForest.

IMPORTANT DISCLAIMER:
This module is a DEMONSTRATION statistical tool and requires clinical validation
before any real-world use. It MUST NEVER diagnose disease, estimate illness risk,
or recommend treatment. Output labels are strictly statistical comparisons
against the user's own confirmed historical values.
"""
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
import numpy as np
from sklearn.ensemble import IsolationForest

from app.core.config import get_settings
from app.core.safety import (
    NON_DIAGNOSTIC_ML_NOTE,
    NOT_ENOUGH_ML_DATA_LABEL,
    OUTLIER_LABEL,
)


@dataclass
class OutlierPointResult:
    is_outlier: bool
    relative_rank: int | None
    anomaly_score: float | None
    label: str


@dataclass
class SeriesOutlierSummary:
    eligible: bool
    sample_count: int
    min_samples_required: int
    message: str
    note: str
    point_results: list[OutlierPointResult]


def detect_personal_outliers(
    values: list[float],
    *,
    min_samples: int | None = None,
    contamination: float = 0.15,
    random_state: int = 42,
) -> SeriesOutlierSummary:
    """Run IsolationForest over a single user's confirmed values for ONE test.

    If len(values) < min_samples (default 5), returns eligible=False with
    "Not enough data for statistical comparison."
    """
    settings = get_settings()
    req_n = min_samples if min_samples is not None else settings.ML_MIN_SAMPLES
    n = len(values)

    if n < req_n:
        return SeriesOutlierSummary(
            eligible=False,
            sample_count=n,
            min_samples_required=req_n,
            message=NOT_ENOUGH_ML_DATA_LABEL,
            note=NON_DIAGNOSTIC_ML_NOTE,
            point_results=[
                OutlierPointResult(is_outlier=False, relative_rank=None, anomaly_score=None, label=NOT_ENOUGH_ML_DATA_LABEL)
                for _ in range(n)
            ],
        )

    arr = np.array(values, dtype=float).reshape(-1, 1)
    # Guard against perfectly constant series where every value is identical
    if float(np.std(arr)) == 0.0:
        return SeriesOutlierSummary(
            eligible=True,
            sample_count=n,
            min_samples_required=req_n,
            message="All recorded values are identical; no statistical outliers found.",
            note=NON_DIAGNOSTIC_ML_NOTE,
            point_results=[
                OutlierPointResult(
                    is_outlier=False,
                    relative_rank=i + 1,
                    anomaly_score=0.0,
                    label="Within your usual statistical pattern.",
                )
                for i in range(n)
            ],
        )

    effective_contamination = min(0.25, max(0.05, contamination))
    model = IsolationForest(
        n_estimators=100,
        contamination=effective_contamination,
        random_state=random_state,
    )
    preds = model.fit_predict(arr)  # -1 = outlier, 1 = inlier
    # decision_function: lower/negative scores are MORE anomalous.
    raw_scores = model.decision_function(arr)
    # Convert to relative ranking (1 = most unusual compared to user's own history)
    order = np.argsort(raw_scores)
    ranks = np.empty(n, dtype=int)
    ranks[order] = np.arange(1, n + 1)

    point_results: list[OutlierPointResult] = []
    outlier_count = 0
    for idx in range(n):
        is_out = bool(preds[idx] == -1)
        if is_out:
            outlier_count += 1
        point_results.append(
            OutlierPointResult(
                is_outlier=is_out,
                relative_rank=int(ranks[idx]),
                anomaly_score=round(float(-raw_scores[idx]), 4),
                label=OUTLIER_LABEL if is_out else "Consistent with your previous values.",
            )
        )

    return SeriesOutlierSummary(
        eligible=True,
        sample_count=n,
        min_samples_required=req_n,
        message=(
            f"{outlier_count} point(s) flagged as a statistical outlier compared with your previous values."
            if outlier_count
            else "No statistical outliers detected compared with your previous values."
        ),
        note=NON_DIAGNOSTIC_ML_NOTE,
        point_results=point_results,
    )


def train_synthetic_cohort_model(
    *,
    output_dir: Path | None = None,
    version: str | None = None,
    n_samples: int = 400,
    seed: int = 42,
) -> dict[str, Any]:
    """Train a demonstration IsolationForest cohort model on SYNTHETIC data only."""
    rng = np.random.default_rng(seed)
    # Synthetic multi-feature distribution (unitless z-score deviations from mock baseline)
    # Deliberately generated from synthetic normal + injected statistical extreme shifts.
    normal_count = int(n_samples * 0.92)
    outlier_count = n_samples - normal_count
    normal_pts = rng.normal(loc=0.0, scale=1.0, size=(normal_count, 3))
    shifted_pts = rng.uniform(low=-4.5, high=4.5, size=(outlier_count, 3))
    X = np.vstack([normal_pts, shifted_pts])

    model = IsolationForest(
        n_estimators=150,
        contamination=0.08,
        random_state=seed,
    )
    model.fit(X)
    preds = model.predict(X)
    flagged = int(np.sum(preds == -1))

    target_dir = output_dir or (Path(__file__).resolve().parents[3] / "ml" / "artifacts")
    target_dir.mkdir(parents=True, exist_ok=True)
    ver = version or datetime.now(timezone.utc).strftime("syn-%Y%m%d%H%M%S")
    artifact_path = target_dir / f"isolation_forest_{ver}.joblib"
    joblib.dump({"model": model, "version": ver, "training_data_source": "synthetic"}, artifact_path)

    return {
        "version": ver,
        "artifact_path": str(artifact_path),
        "sample_count": int(n_samples),
        "training_data_source": "synthetic",
        "metrics": {
            "flagged_outliers_in_synthetic_set": flagged,
            "flagged_rate": round(flagged / n_samples, 4),
            "contamination": 0.08,
            "n_estimators": 150,
            "note": NON_DIAGNOSTIC_ML_NOTE,
        },
    }
