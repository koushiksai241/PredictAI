from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.prediction import PredictionHistory


class PredictionRepository:
    """Data-access layer for PredictionHistory persistence and queries."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, prediction: PredictionHistory) -> PredictionHistory:
        """Persist a single PredictionHistory record (flush-only)."""
        self.db.add(prediction)
        self.db.flush()
        self.db.refresh(prediction)
        return prediction

    def bulk_create(self, predictions: list[PredictionHistory]) -> list[PredictionHistory]:
        """Persist a batch of PredictionHistory records (flush-only)."""
        self.db.add_all(predictions)
        self.db.flush()
        for item in predictions:
            self.db.refresh(item)
        return predictions

    def list_history(
        self,
        skip: int = 0,
        limit: int = 20,
        customer_id: int | None = None,
        risk_level: str | None = None,
        predicted_churn: bool | None = None,
    ) -> tuple[list[PredictionHistory], int]:
        """Return paginated prediction history records and total count."""
        filters = []
        if customer_id is not None:
            filters.append(PredictionHistory.customer_id == customer_id)
        if risk_level is not None:
            filters.append(PredictionHistory.risk_level == risk_level)
        if predicted_churn is not None:
            filters.append(PredictionHistory.predicted_churn == predicted_churn)

        count_stmt = select(func.count(PredictionHistory.id)).where(*filters)
        total = self.db.scalar(count_stmt) or 0

        items_stmt = (
            select(PredictionHistory)
            .where(*filters)
            .order_by(PredictionHistory.created_at.desc(), PredictionHistory.id.desc())
            .offset(skip)
            .limit(limit)
        )
        items = list(self.db.scalars(items_stmt).all())
        return items, total
