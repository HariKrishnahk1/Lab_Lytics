#!/usr/bin/env python3
"""Standalone script to train the demonstration IsolationForest cohort model
using SYNTHETIC data only.
"""
from pathlib import Path
import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "backend"))

from app.services.ml_service import train_synthetic_cohort_model  # noqa: E402


def main() -> None:
    result = train_synthetic_cohort_model(
        output_dir=ROOT / "ml" / "artifacts",
        n_samples=500,
        seed=42,
    )
    print("Trained synthetic demonstration model:")
    print(f"  Version:      {result['version']}")
    print(f"  Artifact:     {result['artifact_path']}")
    print(f"  Sample count: {result['sample_count']}")
    print(f"  Source:       {result['training_data_source']}")
    print(f"  Metrics:      {result['metrics']}")


if __name__ == "__main__":
    main()
