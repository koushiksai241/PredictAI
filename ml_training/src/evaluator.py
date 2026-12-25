from dataclasses import asdict, dataclass
from typing import Any

import numpy as np
import pandas as pd
from sklearn.metrics import (
    accuracy_score,
    confusion_matrix,
    f1_score,
    precision_score,
    recall_score,
    roc_auc_score,
)
from sklearn.pipeline import Pipeline


@dataclass(frozen=True)
class EvaluationMetrics:
    """Hold-out test evaluation metrics for a trained classification pipeline."""

    accuracy: float
    precision: float
    recall: float
    f1_score: float
    roc_auc: float
    confusion_matrix: dict[str, int]

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass(frozen=True)
class TunedModelCandidate:
    """Cross-validation tuned candidate model (no hold-out test metrics)."""

    model_name: str
    pipeline: Pipeline
    best_params: dict[str, Any]
    cv_roc_auc: float
    cv_f1_score: float


@dataclass(frozen=True)
class EvaluatedModel:
    """Winning model paired with its CV scores and final hold-out test metrics."""

    model_name: str
    pipeline: Pipeline
    best_params: dict[str, Any]
    cv_roc_auc: float
    cv_f1_score: float
    metrics: EvaluationMetrics


def evaluate_model(
    pipeline: Pipeline,
    X_test: pd.DataFrame,
    y_test: pd.Series,
) -> EvaluationMetrics:
    """Evaluate a fitted pipeline on the untouched hold-out test set."""
    y_pred = pipeline.predict(X_test)
    y_proba = pipeline.predict_proba(X_test)[:, 1]

    tn, fp, fn, tp = confusion_matrix(y_test, y_pred, labels=[0, 1]).ravel()

    return EvaluationMetrics(
        accuracy=round(float(accuracy_score(y_test, y_pred)), 4),
        precision=round(float(precision_score(y_test, y_pred, zero_division=0)), 4),
        recall=round(float(recall_score(y_test, y_pred, zero_division=0)), 4),
        f1_score=round(float(f1_score(y_test, y_pred, zero_division=0)), 4),
        roc_auc=round(float(roc_auc_score(y_test, y_proba)), 4),
        confusion_matrix={
            "tn": int(tn),
            "fp": int(fp),
            "fn": int(fn),
            "tp": int(tp),
        },
    )


def select_best_model(candidates: list[TunedModelCandidate]) -> TunedModelCandidate:
    """Select the winning model using CV ROC-AUC, with CV F1-score as tie-breaker."""
    if not candidates:
        raise ValueError("Cannot select best model from an empty candidate list.")

    return max(
        candidates,
        key=lambda candidate: (
            candidate.cv_roc_auc,
            candidate.cv_f1_score,
        ),
    )


def _normalize_param_value(value: Any) -> Any:
    if isinstance(value, np.floating):
        return float(value)
    if isinstance(value, np.integer):
        return int(value)
    return value


def format_comparison_summary(
    candidates: list[TunedModelCandidate],
) -> list[dict[str, Any]]:
    """Build a serializable CV-only comparison table sorted by CV ROC-AUC then CV F1."""
    ranked = sorted(
        candidates,
        key=lambda c: (c.cv_roc_auc, c.cv_f1_score),
        reverse=True,
    )
    return [
        {
            "model_name": item.model_name,
            "cv_roc_auc": round(float(item.cv_roc_auc), 4),
            "cv_f1_score": round(float(item.cv_f1_score), 4),
            "best_params": {
                k: _normalize_param_value(v) for k, v in item.best_params.items()
            },
        }
        for item in ranked
    ]
