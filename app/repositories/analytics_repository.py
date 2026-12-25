from typing import Any

from sqlalchemy import case, func, select
from sqlalchemy.orm import Session

from app.models.customer import Customer, CustomerChurnLabel
from app.models.prediction import PredictionHistory


class AnalyticsRepository:
    """Read-only SQLAlchemy 2.0 aggregate queries for churn and prediction analytics."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def get_customer_counts(self) -> tuple[int, int]:
        """Return (total_customers, active_customers)."""
        stmt = select(
            func.count(Customer.id),
            func.coalesce(
                func.sum(case((Customer.is_active.is_(True), 1), else_=0)),
                0,
            ),
        )
        total, active = self.db.execute(stmt).one()
        return int(total or 0), int(active or 0)

    def get_labeled_churn_counts(self) -> tuple[int, int, int]:
        """Return (labeled_customers, churned_customers, non_churned_customers)."""
        stmt = (
            select(
                func.count(CustomerChurnLabel.id),
                func.coalesce(
                    func.sum(case((CustomerChurnLabel.churned.is_(True), 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((CustomerChurnLabel.churned.is_(False), 1), else_=0)),
                    0,
                ),
            )
            .select_from(Customer)
            .join(CustomerChurnLabel, Customer.id == CustomerChurnLabel.customer_id)
        )
        labeled, churned, non_churned = self.db.execute(stmt).one()
        return int(labeled or 0), int(churned or 0), int(non_churned or 0)

    def get_prediction_aggregates(self) -> dict[str, Any]:
        """Return aggregate prediction counts, average probability, and risk distribution."""
        stmt = select(
            func.count(PredictionHistory.id),
            func.coalesce(
                func.sum(case((PredictionHistory.predicted_churn.is_(True), 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((PredictionHistory.predicted_churn.is_(False), 1), else_=0)),
                0,
            ),
            func.avg(PredictionHistory.churn_probability),
            func.coalesce(
                func.sum(case((PredictionHistory.risk_level == "Low", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((PredictionHistory.risk_level == "Medium", 1), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((PredictionHistory.risk_level == "High", 1), else_=0)),
                0,
            ),
        )
        (
            total_preds,
            pred_churn,
            pred_non_churn,
            avg_prob,
            low_count,
            medium_count,
            high_count,
        ) = self.db.execute(stmt).one()

        return {
            "total_predictions": int(total_preds or 0),
            "predicted_churn_count": int(pred_churn or 0),
            "predicted_non_churn_count": int(pred_non_churn or 0),
            "average_churn_probability": round(float(avg_prob), 4) if avg_prob is not None else 0.0,
            "low": int(low_count or 0),
            "medium": int(medium_count or 0),
            "high": int(high_count or 0),
        }

    def get_churn_by_contract(self) -> list[tuple[str, int, int, int]]:
        """Return per-contract (contract_type, total_labeled, churned, non_churned)."""
        stmt = (
            select(
                Customer.contract_type,
                func.count(CustomerChurnLabel.id),
                func.coalesce(
                    func.sum(case((CustomerChurnLabel.churned.is_(True), 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((CustomerChurnLabel.churned.is_(False), 1), else_=0)),
                    0,
                ),
            )
            .join(CustomerChurnLabel, Customer.id == CustomerChurnLabel.customer_id)
            .group_by(Customer.contract_type)
            .order_by(Customer.contract_type.asc())
        )
        rows = self.db.execute(stmt).all()
        return [
            (str(contract), int(total), int(churned), int(non_churned))
            for contract, total, churned, non_churned in rows
        ]

    def get_churn_by_tenure_band(self) -> list[tuple[str, int, int, int]]:
        """Return per-tenure-band (band_label, total_labeled, churned, non_churned)."""
        tenure_band_expr = case(
            (Customer.tenure_months <= 12, "0-12 months"),
            (Customer.tenure_months <= 24, "13-24 months"),
            (Customer.tenure_months <= 48, "25-48 months"),
            else_="49+ months",
        )
        band_order_expr = case(
            (Customer.tenure_months <= 12, 1),
            (Customer.tenure_months <= 24, 2),
            (Customer.tenure_months <= 48, 3),
            else_=4,
        )
        stmt = (
            select(
                tenure_band_expr.label("tenure_band"),
                band_order_expr.label("band_order"),
                func.count(CustomerChurnLabel.id),
                func.coalesce(
                    func.sum(case((CustomerChurnLabel.churned.is_(True), 1), else_=0)),
                    0,
                ),
                func.coalesce(
                    func.sum(case((CustomerChurnLabel.churned.is_(False), 1), else_=0)),
                    0,
                ),
            )
            .join(CustomerChurnLabel, Customer.id == CustomerChurnLabel.customer_id)
            .group_by(tenure_band_expr, band_order_expr)
            .order_by(band_order_expr.asc())
        )
        rows = self.db.execute(stmt).all()
        return [
            (str(band), int(total), int(churned), int(non_churned))
            for band, _order, total, churned, non_churned in rows
        ]
