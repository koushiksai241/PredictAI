from dataclasses import dataclass
from typing import Any

import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import GridSearchCV, StratifiedKFold, train_test_split
from sklearn.pipeline import Pipeline
from xgboost import XGBClassifier

from app.core.logging import get_logger
from app.ml.preprocessing import build_telco_preprocessor
from ml_training.src.evaluator import (
    EvaluatedModel,
    TunedModelCandidate,
    evaluate_model,
    format_comparison_summary,
    select_best_model,
)

logger = get_logger(__name__)


@dataclass
class TrainingRunResult:
    """Complete output of CV-based model selection and single hold-out evaluation."""

    best_model: EvaluatedModel
    candidates: list[TunedModelCandidate]
    comparison: list[dict[str, Any]]
    train_size: int
    test_size: int
    train_churn_rate: float
    test_churn_rate: float
    scale_pos_weight: float
    random_state: int


def compute_scale_pos_weight(y_train: pd.Series) -> float:
    """Compute negative-to-positive class ratio strictly from training labels."""
    positive_count = int((y_train == 1).sum())
    negative_count = int((y_train == 0).sum())
    if positive_count == 0 or negative_count == 0:
        raise ValueError(
            "Both positive and negative classes must be present in y_train."
        )
    return round(negative_count / positive_count, 4)


def build_model_specs(
    random_state: int,
    scale_pos_weight: float,
    compact: bool = False,
) -> dict[str, tuple[Any, dict[str, list[Any]]]]:
    """Return estimator instances and hyperparameter grids for all 3 models."""
    if compact:
        return {
            "logistic_regression": (
                LogisticRegression(max_iter=1000, random_state=random_state),
                {
                    # alpha = 1 / C in scikit-learn >= 1.10 (equivalent to C=[0.1, 1.0])
                    "classifier__alpha": [10.0, 1.0],
                    "classifier__class_weight": [None, "balanced"],
                },
            ),
            "random_forest": (
                RandomForestClassifier(random_state=random_state, n_jobs=1),
                {
                    "classifier__n_estimators": [30],
                    "classifier__max_depth": [5, None],
                    "classifier__class_weight": [None, "balanced"],
                },
            ),
            "xgboost": (
                XGBClassifier(
                    random_state=random_state,
                    eval_metric="logloss",
                    n_jobs=1,
                ),
                {
                    "classifier__n_estimators": [30],
                    "classifier__max_depth": [3],
                    "classifier__learning_rate": [0.1],
                    "classifier__scale_pos_weight": [1.0, scale_pos_weight],
                },
            ),
        }

    return {
        "logistic_regression": (
            LogisticRegression(max_iter=1000, random_state=random_state),
            {
                # alpha = 1 / C in scikit-learn >= 1.10 (equivalent to C=[0.01, 0.1, 1.0, 10.0])
                "classifier__alpha": [100.0, 10.0, 1.0, 0.1],
                "classifier__class_weight": [None, "balanced"],
            },
        ),
        "random_forest": (
            RandomForestClassifier(random_state=random_state, n_jobs=1),
            {
                "classifier__n_estimators": [100, 200],
                "classifier__max_depth": [6, 12, None],
                "classifier__min_samples_split": [2, 5],
                "classifier__class_weight": [None, "balanced"],
            },
        ),
        "xgboost": (
            XGBClassifier(
                random_state=random_state,
                eval_metric="logloss",
                n_jobs=1,
            ),
            {
                "classifier__n_estimators": [100, 200],
                "classifier__max_depth": [3, 5],
                "classifier__learning_rate": [0.05, 0.1],
                "classifier__subsample": [0.8, 1.0],
                "classifier__scale_pos_weight": [1.0, scale_pos_weight],
            },
        ),
    }


def train_and_evaluate_models(
    X: pd.DataFrame,
    y: pd.Series,
    test_size: float = 0.2,
    random_state: int = 42,
    cv_folds: int = 5,
    compact: bool = False,
) -> TrainingRunResult:
    """Tune 3 pipelines with CV, select winner by CV metrics, then evaluate once on test."""
    X_train, X_test, y_train, y_test = train_test_split(
        X,
        y,
        test_size=test_size,
        stratify=y,
        random_state=random_state,
    )

    # Computed strictly from y_train to prevent test-set leakage.
    scale_pos_weight = compute_scale_pos_weight(y_train)
    cv = StratifiedKFold(n_splits=cv_folds, shuffle=True, random_state=random_state)
    model_specs = build_model_specs(
        random_state=random_state,
        scale_pos_weight=scale_pos_weight,
        compact=compact,
    )

    candidates: list[TunedModelCandidate] = []
    for model_name, (estimator, param_grid) in model_specs.items():
        logger.info("Training and tuning '%s' with %d-fold StratifiedKFold", model_name, cv_folds)
        pipeline = Pipeline(
            steps=[
                ("preprocessor", build_telco_preprocessor()),
                ("classifier", estimator),
            ]
        )

        search = GridSearchCV(
            estimator=pipeline,
            param_grid=param_grid,
            scoring={"roc_auc": "roc_auc", "f1": "f1"},
            refit="roc_auc",
            cv=cv,
            n_jobs=1,
            error_score="raise",
        )
        search.fit(X_train, y_train)

        best_idx = search.best_index_
        cv_roc_auc = float(search.cv_results_["mean_test_roc_auc"][best_idx])
        cv_f1_score = float(search.cv_results_["mean_test_f1"][best_idx])

        candidates.append(
            TunedModelCandidate(
                model_name=model_name,
                pipeline=search.best_estimator_,
                best_params=dict(search.best_params_),
                cv_roc_auc=cv_roc_auc,
                cv_f1_score=cv_f1_score,
            )
        )
        logger.info(
            "Model '%s' CV roc_auc=%.4f cv_f1=%.4f",
            model_name,
            cv_roc_auc,
            cv_f1_score,
        )

    # Select winning model strictly from CV metrics before touching X_test/y_test.
    winner = select_best_model(candidates)
    final_metrics = evaluate_model(winner.pipeline, X_test, y_test)
    logger.info(
        "Selected '%s' via CV (roc_auc=%.4f, f1=%.4f); hold-out test roc_auc=%.4f f1=%.4f",
        winner.model_name,
        winner.cv_roc_auc,
        winner.cv_f1_score,
        final_metrics.roc_auc,
        final_metrics.f1_score,
    )

    best_model = EvaluatedModel(
        model_name=winner.model_name,
        pipeline=winner.pipeline,
        best_params=winner.best_params,
        cv_roc_auc=winner.cv_roc_auc,
        cv_f1_score=winner.cv_f1_score,
        metrics=final_metrics,
    )
    comparison = format_comparison_summary(candidates)

    return TrainingRunResult(
        best_model=best_model,
        candidates=candidates,
        comparison=comparison,
        train_size=len(X_train),
        test_size=len(X_test),
        train_churn_rate=round(float(y_train.mean()), 4),
        test_churn_rate=round(float(y_test.mean()), 4),
        scale_pos_weight=scale_pos_weight,
        random_state=random_state,
    )
