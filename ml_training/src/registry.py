import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import joblib
from sklearn.pipeline import Pipeline

from app.ml.preprocessing import MODEL_FEATURE_COLUMNS, TARGET_COLUMN
from ml_training.src.trainer import TrainingRunResult


@dataclass(frozen=True)
class SavedModelArtifact:
    """Paths and metadata produced when saving a trained model pipeline."""

    version: str
    model_path: Path
    metadata_path: Path
    latest_path: Path
    metadata: dict[str, Any]


def save_model_artifact(
    result: TrainingRunResult,
    artifacts_dir: Path,
    version: str | None = None,
) -> SavedModelArtifact:
    """Save the winning fitted Pipeline and full evaluation metadata."""
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    timestamp = datetime.now(timezone.utc)
    resolved_version = version or timestamp.strftime("v%Y%m%d_%H%M%S_%f")

    model_filename = f"churn_model_{resolved_version}.joblib"
    metadata_filename = f"model_metadata_{resolved_version}.json"

    model_path = artifacts_dir / model_filename
    metadata_path = artifacts_dir / metadata_filename
    latest_path = artifacts_dir / "latest_model.json"

    joblib.dump(result.best_model.pipeline, model_path)

    metadata: dict[str, Any] = {
        "version": resolved_version,
        "trained_at_utc": timestamp.isoformat(),
        "selected_model": result.best_model.model_name,
        "selection_criteria": {
            "primary": "cv_roc_auc",
            "tie_breaker": "cv_f1_score",
        },
        "artifact_path": str(model_path),
        "model_filename": model_filename,
        "feature_columns": list(MODEL_FEATURE_COLUMNS),
        "target_column": TARGET_COLUMN,
        "split": {
            "train_size": result.train_size,
            "test_size": result.test_size,
            "train_churn_rate": result.train_churn_rate,
            "test_churn_rate": result.test_churn_rate,
            "random_state": result.random_state,
            "scale_pos_weight": result.scale_pos_weight,
        },
        "best_model_metrics": result.best_model.metrics.to_dict(),
        "best_model_cv_roc_auc": round(float(result.best_model.cv_roc_auc), 4),
        "best_model_cv_f1_score": round(float(result.best_model.cv_f1_score), 4),
        "best_model_params": result.best_model.best_params,
        "model_comparison": result.comparison,
    }

    metadata_json = json.dumps(metadata, indent=2, default=str)
    metadata_path.write_text(metadata_json, encoding="utf-8")
    latest_path.write_text(metadata_json, encoding="utf-8")

    return SavedModelArtifact(
        version=resolved_version,
        model_path=model_path,
        metadata_path=metadata_path,
        latest_path=latest_path,
        metadata=metadata,
    )


def load_model_artifact(model_path: Path) -> Pipeline:
    """Load a persisted Scikit-learn Pipeline for raw-feature inference."""
    if not model_path.exists():
        raise FileNotFoundError(f"Model artifact not found at '{model_path}'")
    return joblib.load(model_path)


def load_latest_model(artifacts_dir: Path) -> tuple[Pipeline, dict[str, Any]]:
    """Load the latest registered model pipeline and its metadata."""
    latest_path = artifacts_dir / "latest_model.json"
    if not latest_path.exists():
        raise FileNotFoundError(f"No latest_model.json found in '{artifacts_dir}'")

    metadata = json.loads(latest_path.read_text(encoding="utf-8"))
    model_path = artifacts_dir / metadata["model_filename"]
    pipeline = load_model_artifact(model_path)
    return pipeline, metadata
