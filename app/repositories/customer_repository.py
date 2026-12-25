from typing import Any

from sqlalchemy import func, select
from sqlalchemy.orm import Session

from app.models.customer import Customer, CustomerChurnLabel


class CustomerRepository:
    """Data-access layer for Customer persistence operations."""

    def __init__(self, db: Session) -> None:
        self.db = db

    def create(self, customer: Customer) -> Customer:
        """Persist a new Customer instance and flush to obtain generated fields."""
        self.db.add(customer)
        self.db.flush()
        self.db.refresh(customer)
        return customer

    def get_by_id(self, customer_id: int) -> Customer | None:
        """Fetch a customer by primary key ID."""
        stmt = select(Customer).where(Customer.id == customer_id)
        return self.db.scalar(stmt)

    def get_by_external_id(self, external_customer_id: str) -> Customer | None:
        """Fetch a customer by unique external_customer_id."""
        stmt = select(Customer).where(
            Customer.external_customer_id == external_customer_id
        )
        return self.db.scalar(stmt)

    def get_by_email(self, email: str) -> Customer | None:
        """Fetch a customer by unique email address."""
        stmt = select(Customer).where(Customer.email == email)
        return self.db.scalar(stmt)

    def list_customers(
        self,
        skip: int = 0,
        limit: int = 20,
        is_active: bool | None = None,
        contract_type: str | None = None,
    ) -> tuple[list[Customer], int]:
        """Return paginated customers and total matching count."""
        filters = []
        if is_active is not None:
            filters.append(Customer.is_active == is_active)
        if contract_type is not None:
            filters.append(Customer.contract_type == contract_type)

        count_stmt = select(func.count(Customer.id)).where(*filters)
        total = self.db.scalar(count_stmt) or 0

        items_stmt = (
            select(Customer)
            .where(*filters)
            .order_by(Customer.id.asc())
            .offset(skip)
            .limit(limit)
        )
        items = list(self.db.scalars(items_stmt).all())
        return items, total

    def update(self, customer: Customer, update_data: dict[str, Any]) -> Customer:
        """Apply field updates to an existing Customer and flush changes."""
        for field, value in update_data.items():
            setattr(customer, field, value)
        self.db.flush()
        self.db.refresh(customer)
        return customer

    def delete(self, customer: Customer) -> None:
        """Delete a Customer record and flush the change."""
        self.db.delete(customer)
        self.db.flush()

    def get_existing_external_ids(self, external_ids: list[str]) -> set[str]:
        """Return the subset of external_customer_ids that already exist in DB."""
        if not external_ids:
            return set()
        stmt = select(Customer.external_customer_id).where(
            Customer.external_customer_id.in_(external_ids)
        )
        return set(self.db.scalars(stmt).all())

    def bulk_create_with_labels(
        self,
        records: list[tuple[Customer, CustomerChurnLabel]],
    ) -> int:
        """Persist Customer and CustomerChurnLabel pairs in one flush (no commit)."""
        for customer, churn_label in records:
            customer.churn_label = churn_label
            self.db.add(customer)
        self.db.flush()
        return len(records)
