from collections.abc import Generator
from decimal import Decimal
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.core.config import settings
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.models.customer import Customer, CustomerChurnLabel
from app.models.prediction import PredictionHistory
from app.models.user import User

ANALYTICS_URL = f"{settings.API_V1_PREFIX}/analytics"


@pytest.fixture
def db_session() -> Generator[Session, None, None]:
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
    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_current_user() -> User:
        return User(
            id=1,
            email="analyst@test.local",
            full_name="Test Analyst",
            hashed_password="x",
            role="analyst",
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


def _make_customer(
    tenure_months: int,
    contract_type: str,
    is_active: bool = True,
) -> Customer:
    return Customer(
        external_customer_id=f"AN-{uuid4().hex[:8]}",
        is_active=is_active,
        gender="Female",
        senior_citizen=False,
        partner=True,
        dependents=False,
        tenure_months=tenure_months,
        phone_service=True,
        multiple_lines="No",
        internet_service="Fiber optic",
        online_security="No",
        online_backup="No",
        device_protection="No",
        tech_support="No",
        streaming_tv="Yes",
        streaming_movies="No",
        contract_type=contract_type,
        paperless_billing=True,
        payment_method="Electronic check",
        monthly_charges=Decimal("70.00"),
        total_charges=Decimal("700.00"),
    )


def test_analytics_empty_database_handles_zero_safely(api_client: TestClient) -> None:
    overview = api_client.get(f"{ANALYTICS_URL}/overview")
    assert overview.status_code == 200
    body = overview.json()
    assert body["total_customers"] == 0
    assert body["overall_churn_rate"] == 0.0
    assert body["prediction_stats"]["total_predictions"] == 0
    assert body["risk_distribution"] == {"low": 0, "medium": 0, "high": 0}

    assert api_client.get(f"{ANALYTICS_URL}/churn-by-contract").json() == {"items": []}
    assert api_client.get(f"{ANALYTICS_URL}/churn-by-tenure").json() == {"items": []}


def test_analytics_excludes_unlabeled_customers_from_churn_rate_and_computes_breakdowns(
    api_client: TestClient,
    db_session: Session,
) -> None:
    # 2 labeled customers (1 churned, 1 retained) + 1 unlabeled customer.
    c1 = _make_customer(tenure_months=6, contract_type="Month-to-month", is_active=True)
    c1.churn_label = CustomerChurnLabel(churned=True)

    c2 = _make_customer(tenure_months=36, contract_type="Two year", is_active=False)
    c2.churn_label = CustomerChurnLabel(churned=False)

    c3_unlabeled = _make_customer(tenure_months=18, contract_type="One year", is_active=True)

    db_session.add_all([c1, c2, c3_unlabeled])
    db_session.flush()

    db_session.add_all(
        [
            PredictionHistory(
                customer_id=c1.id,
                external_customer_id=c1.external_customer_id,
                model_name="xgboost",
                model_version="v1",
                churn_probability=0.80,
                predicted_churn=True,
                risk_level="High",
                input_features={"tenure_months": 6},
            ),
            PredictionHistory(
                customer_id=c2.id,
                external_customer_id=c2.external_customer_id,
                model_name="xgboost",
                model_version="v1",
                churn_probability=0.20,
                predicted_churn=False,
                risk_level="Low",
                input_features={"tenure_months": 36},
            ),
        ]
    )
    db_session.flush()

    overview = api_client.get(f"{ANALYTICS_URL}/overview").json()
    assert overview["total_customers"] == 3
    assert overview["active_customers"] == 2
    assert overview["labeled_customers"] == 2
    assert overview["churned_customers"] == 1
    assert overview["non_churned_customers"] == 1
    # Must be 1/2 = 0.5, NOT 1/3 (unlabeled customer is not counted as retained).
    assert overview["overall_churn_rate"] == 0.5
    assert overview["prediction_stats"] == {
        "total_predictions": 2,
        "predicted_churn_count": 1,
        "predicted_non_churn_count": 1,
        "average_churn_probability": 0.5,
    }
    assert overview["risk_distribution"] == {"low": 1, "medium": 0, "high": 1}

    by_contract = api_client.get(f"{ANALYTICS_URL}/churn-by-contract").json()["items"]
    assert by_contract == [
        {
            "contract_type": "Month-to-month",
            "total_labeled": 1,
            "churned": 1,
            "non_churned": 0,
            "churn_rate": 1.0,
        },
        {
            "contract_type": "Two year",
            "total_labeled": 1,
            "churned": 0,
            "non_churned": 1,
            "churn_rate": 0.0,
        },
    ]

    by_tenure = api_client.get(f"{ANALYTICS_URL}/churn-by-tenure").json()["items"]
    assert by_tenure == [
        {
            "tenure_band": "0-12 months",
            "total_labeled": 1,
            "churned": 1,
            "non_churned": 0,
            "churn_rate": 1.0,
        },
        {
            "tenure_band": "25-48 months",
            "total_labeled": 1,
            "churned": 0,
            "non_churned": 1,
            "churn_rate": 0.0,
        },
    ]
