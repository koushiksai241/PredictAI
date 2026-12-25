from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base


class PredictionHistory(Base):
    """Persisted churn prediction audit log and SHAP feature attributions."""

    __tablename__ = "prediction_history"
    __table_args__ = (
        CheckConstraint(
            "churn_probability >= 0.0 AND churn_probability <= 1.0",
            name="churn_probability_range",
        ),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int | None] = mapped_column(
        Integer,
        ForeignKey("customers.id", ondelete="SET NULL"),
        nullable=True,
        index=True,
    )
    external_customer_id: Mapped[str | None] = mapped_column(
        String(64),
        nullable=True,
        index=True,
    )
    model_name: Mapped[str] = mapped_column(String(64), nullable=False)
    model_version: Mapped[str] = mapped_column(String(64), nullable=False, index=True)
    churn_probability: Mapped[float] = mapped_column(Float, nullable=False)
    predicted_churn: Mapped[bool] = mapped_column(Boolean, nullable=False)
    risk_level: Mapped[str] = mapped_column(String(16), nullable=False, index=True)
    input_features: Mapped[dict[str, Any]] = mapped_column(JSONB, nullable=False)
    top_explanations: Mapped[list[dict[str, Any]] | None] = mapped_column(
        JSONB,
        nullable=True,
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )
