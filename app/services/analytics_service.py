from sqlalchemy.orm import Session

from app.repositories.analytics_repository import AnalyticsRepository
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    ContractChurnItem,
    ContractChurnResponse,
    PredictionStats,
    RiskDistribution,
    TenureBandChurnItem,
    TenureChurnResponse,
)


def _compute_rate(numerator: int, denominator: int) -> float:
    return round(numerator / denominator, 4) if denominator > 0 else 0.0


class AnalyticsService:
    """Business logic for churn and prediction analytics."""

    def __init__(self, db: Session) -> None:
        self.repository = AnalyticsRepository(db)

    def get_overview(self) -> AnalyticsOverviewResponse:
        """Compute customer counts, labeled-only churn rate, and prediction stats."""
        total_customers, active_customers = self.repository.get_customer_counts()
        labeled, churned, non_churned = self.repository.get_labeled_churn_counts()
        pred_agg = self.repository.get_prediction_aggregates()

        return AnalyticsOverviewResponse(
            total_customers=total_customers,
            active_customers=active_customers,
            labeled_customers=labeled,
            churned_customers=churned,
            non_churned_customers=non_churned,
            overall_churn_rate=_compute_rate(churned, labeled),
            prediction_stats=PredictionStats(
                total_predictions=pred_agg["total_predictions"],
                predicted_churn_count=pred_agg["predicted_churn_count"],
                predicted_non_churn_count=pred_agg["predicted_non_churn_count"],
                average_churn_probability=pred_agg["average_churn_probability"],
            ),
            risk_distribution=RiskDistribution(
                low=pred_agg["low"],
                medium=pred_agg["medium"],
                high=pred_agg["high"],
            ),
        )

    def get_churn_by_contract(self) -> ContractChurnResponse:
        """Return actual churn distribution by contract type (labeled customers only)."""
        rows = self.repository.get_churn_by_contract()
        items = [
            ContractChurnItem(
                contract_type=contract,
                total_labeled=total,
                churned=churned,
                non_churned=non_churned,
                churn_rate=_compute_rate(churned, total),
            )
            for contract, total, churned, non_churned in rows
        ]
        return ContractChurnResponse(items=items)

    def get_churn_by_tenure(self) -> TenureChurnResponse:
        """Return actual churn distribution by tenure band (labeled customers only)."""
        rows = self.repository.get_churn_by_tenure_band()
        items = [
            TenureBandChurnItem(
                tenure_band=band,
                total_labeled=total,
                churned=churned,
                non_churned=non_churned,
                churn_rate=_compute_rate(churned, total),
            )
            for band, total, churned, non_churned in rows
        ]
        return TenureChurnResponse(items=items)
