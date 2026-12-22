from datetime import datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Integer,
    Numeric,
    String,
    func,
    text,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.db.base import Base, TimestampMixin


class Customer(Base, TimestampMixin):
    """Telco-style customer profile and ML input features."""

    __tablename__ = "customers"
    __table_args__ = (
        CheckConstraint("tenure_months >= 0", name="tenure_months_non_negative"),
        CheckConstraint("monthly_charges >= 0", name="monthly_charges_non_negative"),
        CheckConstraint("total_charges >= 0", name="total_charges_non_negative"),
    )

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    external_customer_id: Mapped[str] = mapped_column(
        String(64),
        nullable=False,
        unique=True,
    )
    full_name: Mapped[str | None] = mapped_column(String(150), nullable=True)
    email: Mapped[str | None] = mapped_column(
        String(255),
        nullable=True,
        unique=True,
    )
    # Account lifecycle flag (not an ML input feature)
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )

    # Demographics
    gender: Mapped[str] = mapped_column(String(20), nullable=False)
    senior_citizen: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )
    partner: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )
    dependents: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("false"),
    )

    # Account & Services
    tenure_months: Mapped[int] = mapped_column(Integer, nullable=False)
    phone_service: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )
    multiple_lines: Mapped[str] = mapped_column(String(32), nullable=False)
    internet_service: Mapped[str] = mapped_column(String(32), nullable=False)
    online_security: Mapped[str] = mapped_column(String(32), nullable=False)
    online_backup: Mapped[str] = mapped_column(String(32), nullable=False)
    device_protection: Mapped[str] = mapped_column(String(32), nullable=False)
    tech_support: Mapped[str] = mapped_column(String(32), nullable=False)
    streaming_tv: Mapped[str] = mapped_column(String(32), nullable=False)
    streaming_movies: Mapped[str] = mapped_column(String(32), nullable=False)

    # Contract & Billing
    contract_type: Mapped[str] = mapped_column(
        String(32),
        nullable=False,
        index=True,
    )
    paperless_billing: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default=text("true"),
    )
    payment_method: Mapped[str] = mapped_column(String(64), nullable=False)
    monthly_charges: Mapped[Decimal] = mapped_column(Numeric(10, 2), nullable=False)
    total_charges: Mapped[Decimal] = mapped_column(
        Numeric(12, 2),
        nullable=False,
        server_default=text("0.00"),
    )

    # One-to-one separation of ground-truth churn target label
    churn_label: Mapped["CustomerChurnLabel | None"] = relationship(
        "CustomerChurnLabel",
        back_populates="customer",
        uselist=False,
        cascade="all, delete-orphan",
        passive_deletes=True,
    )


class CustomerChurnLabel(Base, TimestampMixin):
    """Ground-truth churn outcome stored separately from customer input features."""

    __tablename__ = "customer_churn_labels"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    customer_id: Mapped[int] = mapped_column(
        Integer,
        ForeignKey("customers.id", ondelete="CASCADE"),
        nullable=False,
        unique=True,
    )
    churned: Mapped[bool] = mapped_column(Boolean, nullable=False)
    churn_reason: Mapped[str | None] = mapped_column(String(255), nullable=True)
    recorded_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
    )

    customer: Mapped["Customer"] = relationship(
        "Customer",
        back_populates="churn_label",
    )
