from collections.abc import Generator
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.models.user import User
from app.schemas.customer import CustomerCreate
from app.services.customer_service import CustomerService

CUSTOMERS_URL = f"{settings.API_V1_PREFIX}/customers"


def _customer_payload(**overrides: object) -> dict[str, object]:
    suffix = uuid4().hex[:8]
    payload: dict[str, object] = {
        "external_customer_id": f"CUST-{suffix}",
        "full_name": "Alice Smith",
        "email": f"alice.{suffix}@example.com",
        "is_active": True,
        "gender": "Female",
        "senior_citizen": False,
        "partner": True,
        "dependents": False,
        "tenure_months": 18,
        "phone_service": True,
        "multiple_lines": "Yes",
        "internet_service": "Fiber optic",
        "online_security": "No",
        "online_backup": "Yes",
        "device_protection": "No",
        "tech_support": "No",
        "streaming_tv": "Yes",
        "streaming_movies": "Yes",
        "contract_type": "Month-to-month",
        "paperless_billing": True,
        "payment_method": "Electronic check",
        "monthly_charges": "85.50",
        "total_charges": "1539.00",
    }
    payload.update(overrides)
    return payload


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
    """Provide an isolated PostgreSQL session backed by a rolled-back transaction."""
    connection = engine.connect()
    outer_tx = connection.begin()
    session = SessionLocal(bind=connection, join_transaction_mode="create_savepoint")
    try:
        yield session
    finally:
        session.close()
        if outer_tx.is_active:
            outer_tx.rollback()
        connection.close()


@pytest.fixture
def api_client(db_session: Session) -> Generator[TestClient, None, None]:
    """Provide a TestClient with get_db overridden to the isolated test session."""

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_current_user() -> User:
        return User(
            id=1,
            email="admin@test.local",
            full_name="Test Admin",
            hashed_password="x",
            role="admin",
            is_active=True,
        )

    app.dependency_overrides[get_db] = _override_get_db
    app.dependency_overrides[get_current_user] = _override_current_user
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_current_user, None)


def test_create_and_get_customer(api_client: TestClient) -> None:
    payload = _customer_payload()
    create_res = api_client.post(CUSTOMERS_URL, json=payload)
    assert create_res.status_code == 201

    created = create_res.json()
    assert created["id"] > 0
    assert created["external_customer_id"] == payload["external_customer_id"]
    assert created["email"] == payload["email"]
    assert created["contract_type"] == "Month-to-month"
    assert created["monthly_charges"] == "85.50"
    assert "churn_label" not in created
    assert "churned" not in created

    get_res = api_client.get(f"{CUSTOMERS_URL}/{created['id']}")
    assert get_res.status_code == 200
    assert get_res.json()["id"] == created["id"]


def test_duplicate_external_id_returns_409(api_client: TestClient) -> None:
    ext_id = f"DUP-{uuid4().hex[:6]}"
    first = api_client.post(CUSTOMERS_URL, json=_customer_payload(external_customer_id=ext_id))
    assert first.status_code == 201

    second = api_client.post(
        CUSTOMERS_URL,
        json=_customer_payload(external_customer_id=ext_id, email="unique.second@example.com"),
    )
    assert second.status_code == 409
    assert second.json()["error_code"] == "conflict"


def test_duplicate_email_returns_409(api_client: TestClient) -> None:
    shared_email = f"shared.{uuid4().hex[:6]}@example.com"
    first = api_client.post(CUSTOMERS_URL, json=_customer_payload(email=shared_email))
    assert first.status_code == 201

    second = api_client.post(CUSTOMERS_URL, json=_customer_payload(email=shared_email))
    assert second.status_code == 409
    assert second.json()["error_code"] == "conflict"


def test_list_customers_pagination_and_filters(api_client: TestClient) -> None:
    for idx in range(3):
        res = api_client.post(
            CUSTOMERS_URL,
            json=_customer_payload(
                is_active=(idx != 2),
                contract_type="One year" if idx == 0 else "Two year",
            ),
        )
        assert res.status_code == 201

    page1 = api_client.get(CUSTOMERS_URL, params={"skip": 0, "limit": 2})
    assert page1.status_code == 200
    body1 = page1.json()
    assert body1["total"] == 3
    assert len(body1["items"]) == 2
    assert body1["skip"] == 0
    assert body1["limit"] == 2

    page2 = api_client.get(CUSTOMERS_URL, params={"skip": 2, "limit": 2})
    assert page2.status_code == 200
    assert len(page2.json()["items"]) == 1

    filtered = api_client.get(
        CUSTOMERS_URL,
        params={"is_active": "true", "contract_type": "One year"},
    )
    assert filtered.status_code == 200
    assert filtered.json()["total"] == 1
    assert filtered.json()["items"][0]["contract_type"] == "One year"


def test_update_customer_success_and_conflicts(api_client: TestClient) -> None:
    first = api_client.post(CUSTOMERS_URL, json=_customer_payload()).json()
    second = api_client.post(CUSTOMERS_URL, json=_customer_payload()).json()

    update_res = api_client.put(
        f"{CUSTOMERS_URL}/{first['id']}",
        json={
            "contract_type": "Two year",
            "tenure_months": 24,
            "monthly_charges": "99.95",
            "is_active": False,
        },
    )
    assert update_res.status_code == 200
    updated = update_res.json()
    assert updated["contract_type"] == "Two year"
    assert updated["tenure_months"] == 24
    assert updated["monthly_charges"] == "99.95"
    assert updated["is_active"] is False

    dup_ext_res = api_client.put(
        f"{CUSTOMERS_URL}/{first['id']}",
        json={"external_customer_id": second["external_customer_id"]},
    )
    assert dup_ext_res.status_code == 409

    dup_email_res = api_client.put(
        f"{CUSTOMERS_URL}/{first['id']}",
        json={"email": second["email"]},
    )
    assert dup_email_res.status_code == 409


def test_delete_customer_and_not_found(api_client: TestClient) -> None:
    created = api_client.post(CUSTOMERS_URL, json=_customer_payload()).json()
    customer_id = created["id"]

    delete_res = api_client.delete(f"{CUSTOMERS_URL}/{customer_id}")
    assert delete_res.status_code == 204

    get_res = api_client.get(f"{CUSTOMERS_URL}/{customer_id}")
    assert get_res.status_code == 404
    assert get_res.json()["error_code"] == "not_found"


def test_missing_customer_returns_404(api_client: TestClient) -> None:
    assert api_client.get(f"{CUSTOMERS_URL}/999999").status_code == 404
    assert api_client.put(f"{CUSTOMERS_URL}/999999", json={"tenure_months": 5}).status_code == 404
    assert api_client.delete(f"{CUSTOMERS_URL}/999999").status_code == 404


@pytest.mark.parametrize(
    "bad_payload",
    [
        {"external_customer_id": "   "},
        {"email": "not-an-email"},
        {"gender": "Unknown"},
        {"contract_type": "Weekly"},
        {"tenure_months": -5},
        {"monthly_charges": "-10.00"},
        {"total_charges": "-1.00"},
    ],
)
def test_create_customer_validation_errors(
    api_client: TestClient,
    bad_payload: dict[str, object],
) -> None:
    res = api_client.post(CUSTOMERS_URL, json=_customer_payload(**bad_payload))
    assert res.status_code == 422


def test_pagination_limit_validation(api_client: TestClient) -> None:
    assert api_client.get(CUSTOMERS_URL, params={"limit": 101}).status_code == 422
    assert api_client.get(CUSTOMERS_URL, params={"skip": -1}).status_code == 422


def test_service_rolls_back_on_integrity_error() -> None:
    mock_db = MagicMock(spec=Session)
    mock_db.scalar.return_value = None
    mock_db.commit.side_effect = IntegrityError("stmt", "params", Exception("dup"))

    service = CustomerService(mock_db)
    payload = CustomerCreate(**_customer_payload())

    with pytest.raises(ConflictError):
        service.create_customer(payload)

    mock_db.rollback.assert_called_once()
