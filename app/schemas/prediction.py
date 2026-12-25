from datetime import datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.schemas.customer import (
    ContractType,
    GenderType,
    InternetAddonType,
    InternetServiceType,
    MultipleLinesType,
)

RiskLevelType = Literal["Low", "Medium", "High"]
ImpactDirectionType = Literal["increases_churn", "decreases_churn", "neutral"]


class PredictionCustomerFeatures(BaseModel):
    """Raw customer features matching MODEL_FEATURE_COLUMNS (no target or metadata)."""

    # Numeric
    tenure_months: Annotated[int, Field(ge=0)]
    monthly_charges: Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
    total_charges: Annotated[Decimal, Field(ge=0, max_digits=12, decimal_places=2)]

    # Boolean
    senior_citizen: bool
    partner: bool
    dependents: bool
    phone_service: bool
    paperless_billing: bool

    # Categorical
    gender: GenderType
    multiple_lines: MultipleLinesType
    internet_service: InternetServiceType
    online_security: InternetAddonType
    online_backup: InternetAddonType
    device_protection: InternetAddonType
    tech_support: InternetAddonType
    streaming_tv: InternetAddonType
    streaming_movies: InternetAddonType
    contract_type: ContractType
    payment_method: Annotated[str, Field(min_length=1, max_length=64)]

    @field_validator("payment_method")
    @classmethod
    def strip_payment_method(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("payment_method cannot be blank")
        return cleaned


class SinglePredictionRequest(BaseModel):
    """Request payload for a single churn prediction (by customer_id or inline features)."""

    customer_id: int | None = Field(default=None, ge=1)
    external_customer_id: Annotated[str | None, Field(default=None, max_length=64)]
    features: PredictionCustomerFeatures | None = None

    @model_validator(mode="after")
    def validate_source(self) -> "SinglePredictionRequest":
        if self.customer_id is None and self.features is None:
            raise ValueError("Provide either 'customer_id' or 'features'.")
        if self.customer_id is not None and self.features is not None:
            raise ValueError("Provide either 'customer_id' or 'features', not both.")
        return self


class BatchPredictionRequest(BaseModel):
    """Request payload for vectorized batch churn predictions."""

    items: Annotated[list[SinglePredictionRequest], Field(min_length=1, max_length=500)]
    include_explanations: bool = False


class FeatureContribution(BaseModel):
    """Statistical SHAP contribution of an input feature to the predicted churn score."""

    feature: str
    value: Any
    shap_value: float
    impact: ImpactDirectionType


class PredictionResponse(BaseModel):
    """Response returned for a single churn prediction."""

    prediction_id: int
    customer_id: int | None
    external_customer_id: str | None
    model_name: str
    model_version: str
    churn_probability: float = Field(ge=0.0, le=1.0)
    predicted_churn: bool
    risk_level: RiskLevelType
    top_explanations: list[FeatureContribution] | None = None
    created_at: datetime


class BatchPredictionResponse(BaseModel):
    """Response returned after atomic batch prediction and persistence."""

    total_processed: int = Field(ge=1)
    high_risk_count: int = Field(ge=0)
    medium_risk_count: int = Field(ge=0)
    low_risk_count: int = Field(ge=0)
    predictions: list[PredictionResponse]


class PredictionHistoryItem(BaseModel):
    """Persisted prediction history record."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    customer_id: int | None
    external_customer_id: str | None
    model_name: str
    model_version: str
    churn_probability: float
    predicted_churn: bool
    risk_level: RiskLevelType
    input_features: dict[str, Any]
    top_explanations: list[FeatureContribution] | None = None
    created_at: datetime


class PredictionHistoryListResponse(BaseModel):
    """Paginated response wrapper for prediction history."""

    items: list[PredictionHistoryItem]
    total: int
    skip: int
    limit: int


class GlobalFeatureImportanceItem(BaseModel):
    """Normalized global feature importance entry."""

    feature: str
    importance: float = Field(ge=0.0)


class GlobalFeatureImportanceResponse(BaseModel):
    """Global feature importance summary for the active churn model."""

    model_name: str
    model_version: str
    feature_importances: list[GlobalFeatureImportanceItem]
