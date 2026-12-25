from collections import defaultdict
from typing import Any

import numpy as np
import pandas as pd
import shap
from sklearn.pipeline import Pipeline

from app.ml.preprocessing import MODEL_FEATURE_COLUMNS

_SORTED_FEATURE_PREFIXES = sorted(MODEL_FEATURE_COLUMNS, key=len, reverse=True)


def _map_transformed_to_original_feature(transformed_name: str) -> str:
    """Map a ColumnTransformer output name back to its original Telco feature name."""
    if transformed_name in MODEL_FEATURE_COLUMNS:
        return transformed_name
    for prefix in _SORTED_FEATURE_PREFIXES:
        if transformed_name.startswith(f"{prefix}_"):
            return prefix
    return transformed_name


def _extract_positive_class_shap_vector(shap_values: Any) -> np.ndarray:
    """Normalize SHAP output shapes across Linear/Tree explainers to a 1D vector."""
    if isinstance(shap_values, list):
        arr = np.asarray(shap_values[1] if len(shap_values) > 1 else shap_values[0])
        return arr[0] if arr.ndim > 1 else arr

    arr = np.asarray(shap_values)
    if arr.ndim == 3:
        # (n_samples, n_features, n_classes) -> positive class 1 for first sample
        return arr[0, :, 1]
    if arr.ndim == 2:
        return arr[0]
    return arr


def explain_prediction(
    pipeline: Pipeline,
    raw_row_df: pd.DataFrame,
    top_n: int = 5,
) -> list[dict[str, Any]]:
    """Compute top SHAP feature contributions aggregated to original Telco features.

    SHAP values represent statistical associations with the model output, not causal effects.
    """
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]

    X_transformed = np.asarray(preprocessor.transform(raw_row_df), dtype=float)
    transformed_names = [str(name) for name in preprocessor.get_feature_names_out()]

    if hasattr(classifier, "coef_"):
        background = np.zeros((1, X_transformed.shape[1]), dtype=float)
        explainer = shap.LinearExplainer(classifier, background)
        raw_shap = explainer.shap_values(X_transformed)
    else:
        explainer = shap.TreeExplainer(classifier)
        raw_shap = explainer.shap_values(X_transformed)

    shap_vector = _extract_positive_class_shap_vector(raw_shap)

    aggregated: dict[str, float] = defaultdict(float)
    for feat_name, val in zip(transformed_names, shap_vector, strict=True):
        original = _map_transformed_to_original_feature(feat_name)
        aggregated[original] += float(val)

    raw_values = raw_row_df.iloc[0].to_dict()
    contributions: list[dict[str, Any]] = []
    for feature, shap_val in aggregated.items():
        rounded = round(float(shap_val), 6)
        if rounded > 0:
            impact = "increases_churn"
        elif rounded < 0:
            impact = "decreases_churn"
        else:
            impact = "neutral"

        raw_val = raw_values.get(feature)
        if isinstance(raw_val, np.generic):
            raw_val = raw_val.item()

        contributions.append(
            {
                "feature": feature,
                "value": raw_val,
                "shap_value": rounded,
                "impact": impact,
            }
        )

    contributions.sort(key=lambda item: abs(item["shap_value"]), reverse=True)
    return contributions[:top_n]


def get_global_feature_importance(pipeline: Pipeline) -> list[dict[str, Any]]:
    """Compute normalized global feature importance aggregated to original Telco features."""
    preprocessor = pipeline.named_steps["preprocessor"]
    classifier = pipeline.named_steps["classifier"]
    transformed_names = [str(name) for name in preprocessor.get_feature_names_out()]

    if hasattr(classifier, "feature_importances_"):
        raw_importances = np.asarray(classifier.feature_importances_, dtype=float)
    elif hasattr(classifier, "coef_"):
        raw_importances = np.abs(np.asarray(classifier.coef_, dtype=float)).ravel()
    else:
        raise ValueError("Classifier does not expose feature_importances_ or coef_.")

    aggregated: dict[str, float] = defaultdict(float)
    for feat_name, score in zip(transformed_names, raw_importances, strict=True):
        original = _map_transformed_to_original_feature(feat_name)
        aggregated[original] += float(score)

    total = sum(aggregated.values())
    items = [
        {
            "feature": feature,
            "importance": round(score / total, 6) if total > 0 else 0.0,
        }
        for feature, score in aggregated.items()
    ]
    items.sort(key=lambda item: item["importance"], reverse=True)
    return items
