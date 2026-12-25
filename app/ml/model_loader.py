import json
import threading
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import joblib
from sklearn.pipeline import Pipeline

from app.core.config import settings
from app.core.exceptions import ModelUnavailableError
from app.core.logging import get_logger
from app.ml.preprocessing import MODEL_FEATURE_COLUMNS

logger = get_logger(__name__)


@dataclass(frozen=True)
class LoadedModelBundle:
    """In-memory cached model pipeline and validated metadata."""

    pipeline: Pipeline
    model_name: str
    model_version: str
    feature_columns: tuple[str, ...]
    metadata: dict[str, Any]


class ModelLoader:
    """Thread-safe loader and cache for the latest trained churn Pipeline."""

    def __init__(self, artifacts_dir: Path | None = None) -> None:
        self._artifacts_dir = artifacts_dir
        self._lock = threading.Lock()
        self._cached: LoadedModelBundle | None = None

    @property
    def artifacts_dir(self) -> Path:
        return self._artifacts_dir or settings.MODEL_ARTIFACTS_DIR

    def clear_cache(self) -> None:
        """Clear the cached model bundle."""
        with self._lock:
            self._cached = None

    def get_model(self) -> LoadedModelBundle:
        """Return cached model bundle, loading from disk only if not yet cached."""
        if self._cached is not None:
            return self._cached
        return self.reload()

    def reload(self) -> LoadedModelBundle:
        """Load and validate the latest model artifact into memory."""
        with self._lock:
            latest_path = self.artifacts_dir / "latest_model.json"
            if not latest_path.exists():
                logger.error("Model metadata manifest missing.")
                raise ModelUnavailableError("No trained churn prediction model is available.")

            try:
                metadata = json.loads(latest_path.read_text(encoding="utf-8"))
                model_name = str(metadata["selected_model"])
                model_version = str(metadata["version"])
                model_filename = Path(str(metadata["model_filename"])).name
                feature_columns = tuple(metadata["feature_columns"])
            except (OSError, json.JSONDecodeError, KeyError, TypeError) as exc:
                logger.error("Invalid model metadata manifest: %s", type(exc).__name__)
                raise ModelUnavailableError("Prediction model metadata is invalid.") from exc

            if feature_columns != MODEL_FEATURE_COLUMNS:
                logger.error("Model feature columns do not match expected schema.")
                raise ModelUnavailableError("Prediction model feature schema mismatch.")

            artifact_path = self.artifacts_dir / model_filename
            if not artifact_path.exists():
                logger.error("Registered model artifact file is missing.")
                raise ModelUnavailableError("Prediction model artifact is unavailable.")

            try:
                pipeline = joblib.load(artifact_path)
            except Exception as exc:
                logger.error("Failed to deserialize model artifact: %s", type(exc).__name__)
                raise ModelUnavailableError("Prediction model artifact could not be loaded.") from exc

            if (
                not isinstance(pipeline, Pipeline)
                or "preprocessor" not in pipeline.named_steps
                or "classifier" not in pipeline.named_steps
                or not hasattr(pipeline, "predict_proba")
            ):
                logger.error("Loaded model artifact is not a valid PredictAI Pipeline.")
                raise ModelUnavailableError("Prediction model artifact structure is invalid.")

            bundle = LoadedModelBundle(
                pipeline=pipeline,
                model_name=model_name,
                model_version=model_version,
                feature_columns=feature_columns,
                metadata=metadata,
            )
            self._cached = bundle
            logger.info(
                "Loaded churn model '%s' version=%s",
                bundle.model_name,
                bundle.model_version,
            )
            return bundle


model_loader = ModelLoader()
