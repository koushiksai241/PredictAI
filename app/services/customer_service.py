from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.exceptions import ConflictError, NotFoundError
from app.core.logging import get_logger
from app.models.customer import Customer
from app.repositories.customer_repository import CustomerRepository
from app.schemas.customer import CustomerCreate, CustomerUpdate

logger = get_logger(__name__)


class CustomerService:
    """Business logic and transaction orchestration for Customer management."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = CustomerRepository(db)

    def create_customer(self, payload: CustomerCreate) -> Customer:
        """Validate uniqueness, create customer, and commit transaction."""
        self._ensure_unique_external_id(payload.external_customer_id)
        if payload.email is not None:
            self._ensure_unique_email(payload.email)

        customer = Customer(**payload.model_dump())
        try:
            created = self.repository.create(customer)
            self.db.commit()
            self.db.refresh(created)
        except IntegrityError as exc:
            self.db.rollback()
            logger.warning("Customer creation integrity conflict: %s", type(exc).__name__)
            raise ConflictError("Customer with the same unique identifier already exists") from exc
        except Exception:
            self.db.rollback()
            raise

        logger.info(
            "Created customer id=%s external_customer_id=%s",
            created.id,
            created.external_customer_id,
        )
        return created

    def get_customer(self, customer_id: int) -> Customer:
        """Retrieve a customer by ID or raise NotFoundError."""
        customer = self.repository.get_by_id(customer_id)
        if customer is None:
            raise NotFoundError(f"Customer with id {customer_id} not found")
        return customer

    def list_customers(
        self,
        skip: int = 0,
        limit: int = 20,
        is_active: bool | None = None,
        contract_type: str | None = None,
    ) -> tuple[list[Customer], int]:
        """List customers with pagination and optional filters."""
        return self.repository.list_customers(
            skip=skip,
            limit=limit,
            is_active=is_active,
            contract_type=contract_type,
        )

    def update_customer(self, customer_id: int, payload: CustomerUpdate) -> Customer:
        """Validate changes, update customer, and commit transaction."""
        customer = self.get_customer(customer_id)
        update_data = payload.model_dump(exclude_unset=True)

        if (
            "external_customer_id" in update_data
            and update_data["external_customer_id"] != customer.external_customer_id
        ):
            self._ensure_unique_external_id(update_data["external_customer_id"])

        if (
            "email" in update_data
            and update_data["email"] is not None
            and update_data["email"] != customer.email
        ):
            self._ensure_unique_email(update_data["email"])

        try:
            updated = self.repository.update(customer, update_data)
            self.db.commit()
            self.db.refresh(updated)
        except IntegrityError as exc:
            self.db.rollback()
            logger.warning("Customer update integrity conflict: %s", type(exc).__name__)
            raise ConflictError("Customer update conflicts with an existing unique identifier") from exc
        except Exception:
            self.db.rollback()
            raise

        logger.info("Updated customer id=%s", updated.id)
        return updated

    def delete_customer(self, customer_id: int) -> None:
        """Delete an existing customer and commit transaction."""
        customer = self.get_customer(customer_id)
        try:
            self.repository.delete(customer)
            self.db.commit()
        except Exception:
            self.db.rollback()
            raise

        logger.info("Deleted customer id=%s", customer_id)

    def _ensure_unique_external_id(self, external_customer_id: str) -> None:
        if self.repository.get_by_external_id(external_customer_id) is not None:
            raise ConflictError(
                f"Customer with external_customer_id '{external_customer_id}' already exists"
            )

    def _ensure_unique_email(self, email: str) -> None:
        if self.repository.get_by_email(email) is not None:
            raise ConflictError(f"Customer with email '{email}' already exists")
