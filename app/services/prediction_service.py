from typing import Any

import pandas as pd
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import NotFoundError
from app.core.logging import get_logger
from app.ml.explainer import explain_prediction, get_global_feature_importance
from app.ml.model_loader import ModelLoader, model_loader as default_model_loader
from app.ml.preprocessing import BOOLEAN_FEATURES, MODEL_FEATURE_COLUMNS, NUMERIC_FEATURES
from app.models.customer import Customer
from app.models.prediction import PredictionHistory
from app.repositories.customer_repository import CustomerRepository
from app.repositories.prediction_repository import PredictionRepository
from app.schemas.prediction import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    FeatureContribution,
    GlobalFeatureImportanceItem,
    GlobalFeatureImportanceResponse,
    PredictionResponse,
    RiskLevelType,
    SinglePredictionRequest,
)

logger = get_logger(__name__)


def classify_risk_level(probability: float) -> RiskLevelType:
    """Classify churn probability into Low, Medium, or High risk bands."""
    if probability < settings.RISK_LOW_MAX_THRESHOLD:
        return "Low"
    if probability < settings.RISK_HIGH_MIN_THRESHOLD:
        return "Medium"
    return "High"


def _customer_to_feature_dict(customer: Customer) -> dict[str, Any]:
    """Extract only MODEL_FEATURE_COLUMNS from a Customer ORM entity."""
    raw: dict[str, Any] = {}
    for col in MODEL_FEATURE_COLUMNS:
        val = getattr(customer, col)
        if col in NUMERIC_FEATURES:
            raw[col] = float(val)
        elif col in BOOLEAN_FEATURES:
            raw[col] = bool(val)
        else:
            raw[col] = val
    return raw


def _features_to_dataframe(feature_dicts: list[dict[str, Any]]) -> pd.DataFrame:
    """Build a model-ready DataFrame matching MODEL_FEATURE_COLUMNS."""
    df = pd.DataFrame(feature_dicts, columns=list(MODEL_FEATURE_COLUMNS))
    for col in NUMERIC_FEATURES:
        df[col] = pd.to_numeric(df[col], errors="raise")
    for col in BOOLEAN_FEATURES:
        df[col] = df[col].astype(int)
    return df


class PredictionService:
    """Business logic for churn inference, SHAP explainability, and history persistence."""

    def __init__(
        self,
        db: Session,
        loader: ModelLoader | None = None,
    ) -> None:
        self.db = db
        self.customer_repository = CustomerRepository(db)
        self.prediction_repository = PredictionRepository(db)
        self.loader = loader or default_model_loader

    def _resolve_request_item(
        self,
        item: SinglePredictionRequest,
    ) -> tuple[int | None, str | None, dict[str, Any]]:
        if item.customer_id is not None:
            customer = self.customer_repository.get_by_id(item.customer_id)
            if customer is None:
                raise NotFoundError(f"Customer with id {item.customer_id} not found")
            return (
                customer.id,
                customer.external_customer_id,
                _customer_to_feature_dict(customer),
            )

        assert item.features is not None
        dumped = item.features.model_dump()
        for col in NUMERIC_FEATURES:
            dumped[col] = float(dumped[col])
        return None, item.external_customer_id, dumped

    def predict_single(
        self,
        request: SinglePredictionRequest,
        include_explanations: bool = True,
    ) -> PredictionResponse:
        """Run single-customer churn prediction, SHAP explanation, and DB persistence."""
        bundle = self.loader.get_model()
        customer_id, external_id, feature_dict = self._resolve_request_item(request)

        X_df = _features_to_dataframe([feature_dict])
        probability = round(float(bundle.pipeline.predict_proba(X_df)[0, 1]), 6)
        predicted_churn = probability >= settings.CHURN_PREDICTION_THRESHOLD
        risk_level = classify_risk_level(probability)

        explanations: list[dict[str, Any]] | None = None
        if include_explanations:
            explanations = explain_prediction(
                pipeline=bundle.pipeline,
                raw_row_df=X_df,
                top_n=settings.SHAP_TOP_N_FEATURES,
            )

        record = PredictionHistory(
            customer_id=customer_id,
            external_customer_id=external_id,
            model_name=bundle.model_name,
            model_version=bundle.model_version,
            churn_probability=probability,
            predicted_churn=predicted_churn,
            risk_level=risk_level,
            input_features=feature_dict,
            top_explanations=explanations,
        )

        try:
            saved = self.prediction_repository.create(record)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        return self._to_response(saved)

    def predict_batch(self, request: BatchPredictionRequest) -> BatchPredictionResponse:
        """Validate all items, run vectorized inference, and persist batch atomically."""
        bundle = self.loader.get_model()
        resolved = [self._resolve_request_item(item) for item in request.items]

        feature_dicts = [entry[2] for entry in resolved]
        X_df = _features_to_dataframe(feature_dicts)
        probabilities = bundle.pipeline.predict_proba(X_df)[:, 1]

        records: list[PredictionHistory] = []
        high_count = 0
        medium_count = 0
        low_count = 0

        for idx, ((customer_id, external_id, feature_dict), raw_prob) in enumerate(
            zip(resolved, probabilities, strict=True)
        ):
            prob = round(float(raw_prob), 6)
            predicted_churn = prob >= settings.CHURN_PREDICTION_THRESHOLD
            risk_level = classify_risk_level(prob)

            if risk_level == "High":
                high_count += 1
            elif risk_level == "Medium":
                medium_count += 1
            else:
                low_count += 1

            explanations: list[dict[str, Any]] | None = None
            if request.include_explanations:
                explanations = explain_prediction(
                    pipeline=bundle.pipeline,
                    raw_row_df=X_df.iloc[[idx]],
                    top_n=settings.SHAP_TOP_N_FEATURES,
                )

            records.append(
                PredictionHistory(
                    customer_id=customer_id,
                    external_customer_id=external_id,
                    model_name=bundle.model_name,
                    model_version=bundle.model_version,
                    churn_probability=prob,
                    predicted_churn=predicted_churn,
                    risk_level=risk_level,
                    input_features=feature_dict,
                    top_explanations=explanations,
                )
            )

        try:
            saved_records = self.prediction_repository.bulk_create(records)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        logger.info(
            "Processed batch prediction: count=%d high=%d medium=%d low=%d",
            len(saved_records),
            high_count,
            medium_count,
            low_count,
        )

        return BatchPredictionResponse(
            total_processed=len(saved_records),
            high_risk_count=high_count,
            medium_risk_count=medium_count,
            low_risk_count=low_count,
            predictions=[self._to_response(item) for item in saved_records],
        )

    def list_history(
        self,
        skip: int = 0,
        limit: int = 20,
        customer_id: int | None = None,
        risk_level: str | None = None,
        predicted_churn: bool | None = None,
    ) -> tuple[list[PredictionHistory], int]:
        """List persisted prediction history records."""
        return self.prediction_repository.list_history(
            skip=skip,
            limit=limit,
            customer_id=customer_id,
            risk_level=risk_level,
            predicted_churn=predicted_churn,
        )

    def get_global_importance(self) -> GlobalFeatureImportanceResponse:
        """Return global feature importance for the active trained model."""
        bundle = self.loader.get_model()
        items = get_global_feature_importance(bundle.pipeline)
        return GlobalFeatureImportanceResponse(
            model_name=bundle.model_name,
            model_version=bundle.model_version,
            feature_importances=[
                GlobalFeatureImportanceItem(**item) for item in items
            ],
        )

    @staticmethod
    def _to_response(record: PredictionHistory) -> PredictionResponse:
        explanations = (
            [FeatureContribution(**item) for item in record.top_explanations]
            if record.top_explanations is not None
            else None
        )
        return PredictionResponse(
            prediction_id=record.id,
            customer_id=record.customer_id,
            external_customer_id=record.external_customer_id,
            model_name=record.model_name,
            model_version=record.model_version,
            churn_probability=record.churn_probability,
            predicted_churn=record.predicted_churn,
            risk_level=record.risk_level,  # type: ignore[arg-type]
            top_explanations=explanations,
            created_at=record.created_at,
        )
