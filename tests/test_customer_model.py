from collections.abc import Generator
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import inspect, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, engine
from app.models import Customer, CustomerChurnLabel


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide a transactional session that rolls back after each test."""
    connection = engine.connect()
    transaction = connection.begin()
    session = SessionLocal(bind=connection)
    try:
        yield session
    finally:
        session.close()
        if transaction.is_active:
            transaction.rollback()
        connection.close()


def _make_customer(**overrides: object) -> Customer:
    suffix = uuid4().hex[:8]
    defaults: dict[str, object] = {
        "external_customer_id": f"CUST-{suffix}",
        "full_name": "Jane Doe",
        "email": f"jane.{suffix}@example.com",
        "gender": "Female",
        "senior_citizen": False,
        "partner": True,
        "dependents": False,
        "tenure_months": 12,
        "phone_service": True,
        "multiple_lines": "No",
        "internet_service": "Fiber optic",
        "online_security": "Yes",
        "online_backup": "No",
        "device_protection": "Yes",
        "tech_support": "No",
        "streaming_tv": "Yes",
        "streaming_movies": "Yes",
        "contract_type": "Month-to-month",
        "paperless_billing": True,
        "payment_method": "Electronic check",
        "monthly_charges": Decimal("79.85"),
        "total_charges": Decimal("958.20"),
    }
    defaults.update(overrides)
    return Customer(**defaults)


def test_migrated_tables_and_constraints_exist() -> None:
    insp = inspect(engine)
    tables = set(insp.get_table_names())
    assert {"customers", "customer_churn_labels", "alembic_version"}.issubset(tables)

    customer_uniques = {u["name"] for u in insp.get_unique_constraints("customers")}
    assert "uq_customers_external_customer_id" in customer_uniques
    assert "uq_customers_email" in customer_uniques

    customer_checks = {c["name"] for c in insp.get_check_constraints("customers")}
    assert {
        "ck_customers_tenure_months_non_negative",
        "ck_customers_monthly_charges_non_negative",
        "ck_customers_total_charges_non_negative",
    }.issubset(customer_checks)

    customer_indexes = {i["name"] for i in insp.get_indexes("customers")}
    assert "ix_customers_contract_type" in customer_indexes
    assert "ix_customers_is_active" not in customer_indexes

    label_fks = insp.get_foreign_keys("customer_churn_labels")
    assert len(label_fks) == 1
    assert label_fks[0]["referred_table"] == "customers"
    assert label_fks[0]["options"].get("ondelete") == "CASCADE"

    label_uniques = {u["name"] for u in insp.get_unique_constraints("customer_churn_labels")}
    assert "uq_customer_churn_labels_customer_id" in label_uniques


def test_customer_defaults_and_timestamps(db_session: Session) -> None:
    customer = _make_customer()
    db_session.add(customer)
    db_session.flush()
    db_session.refresh(customer)

    assert customer.id is not None
    assert customer.is_active is True
    assert customer.churn_label is None
    assert customer.created_at is not None
    assert customer.updated_at is not None


def test_customer_and_churn_label_one_to_one_and_cascade(db_session: Session) -> None:
    customer = _make_customer()
    label = CustomerChurnLabel(churned=True, churn_reason="Competitor offer")
    customer.churn_label = label

    db_session.add(customer)
    db_session.flush()

    assert label.id is not None
    assert label.customer_id == customer.id
    assert label.customer is customer
    assert label.recorded_at is not None

    customer_id = customer.id
    db_session.delete(customer)
    db_session.flush()

    remaining = db_session.scalar(
        select(CustomerChurnLabel).where(CustomerChurnLabel.customer_id == customer_id)
    )
    assert remaining is None


def test_unique_external_id_and_nullable_unique_email(db_session: Session) -> None:
    first = _make_customer(external_customer_id="DUP-001", email=None)
    second = _make_customer(external_customer_id="DUP-002", email=None)
    db_session.add_all([first, second])
    db_session.flush()

    duplicate_ext = _make_customer(external_customer_id="DUP-001", email="other@example.com")
    db_session.add(duplicate_ext)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


def test_unique_email_constraint(db_session: Session) -> None:
    first = _make_customer(email="shared@example.com")
    db_session.add(first)
    db_session.flush()

    duplicate_email = _make_customer(email="shared@example.com")
    db_session.add(duplicate_email)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()


@pytest.mark.parametrize(
    "bad_field",
    [
        {"tenure_months": -1},
        {"monthly_charges": Decimal("-0.01")},
        {"total_charges": Decimal("-1.00")},
    ],
)
def test_non_negative_check_constraints(
    db_session: Session,
    bad_field: dict[str, object],
) -> None:
    customer = _make_customer(**bad_field)
    db_session.add(customer)
    with pytest.raises(IntegrityError):
        db_session.flush()
    db_session.rollback()
