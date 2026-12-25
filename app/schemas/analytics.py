from pydantic import BaseModel, Field


class RiskDistribution(BaseModel):
    """Prediction risk band counts from prediction_history."""

    low: int = Field(ge=0)
    medium: int = Field(ge=0)
    high: int = Field(ge=0)


class PredictionStats(BaseModel):
    """Aggregate statistics for model predictions in prediction_history."""

    total_predictions: int = Field(ge=0)
    predicted_churn_count: int = Field(ge=0)
    predicted_non_churn_count: int = Field(ge=0)
    average_churn_probability: float = Field(ge=0.0, le=1.0)


class AnalyticsOverviewResponse(BaseModel):
    """Platform-wide customer, actual churn, and prediction analytics overview."""

    total_customers: int = Field(ge=0)
    active_customers: int = Field(ge=0)
    labeled_customers: int = Field(ge=0)
    churned_customers: int = Field(ge=0)
    non_churned_customers: int = Field(ge=0)
    overall_churn_rate: float = Field(ge=0.0, le=1.0)
    prediction_stats: PredictionStats
    risk_distribution: RiskDistribution


class ContractChurnItem(BaseModel):
    """Actual churn breakdown by contract type (labeled customers only)."""

    contract_type: str
    total_labeled: int = Field(ge=0)
    churned: int = Field(ge=0)
    non_churned: int = Field(ge=0)
    churn_rate: float = Field(ge=0.0, le=1.0)


class ContractChurnResponse(BaseModel):
    """Response wrapper for contract-wise churn analytics."""

    items: list[ContractChurnItem]


class TenureBandChurnItem(BaseModel):
    """Actual churn breakdown by tenure band (labeled customers only)."""

    tenure_band: str
    total_labeled: int = Field(ge=0)
    churned: int = Field(ge=0)
    non_churned: int = Field(ge=0)
    churn_rate: float = Field(ge=0.0, le=1.0)


class TenureChurnResponse(BaseModel):
    """Response wrapper for tenure-based churn analytics."""

    items: list[TenureBandChurnItem]
