from collections.abc import Generator
from decimal import Decimal
from unittest.mock import MagicMock
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.api.dependencies.auth import get_current_user
from app.core.config import settings
from app.core.exceptions import ConflictError
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.models.customer import Customer, CustomerChurnLabel
from app.models.user import User
from app.services.dataset_ingestion_service import DatasetIngestionService

UPLOAD_URL = f"{settings.API_V1_PREFIX}/datasets/upload"

CSV_HEADERS = (
    "customerID,gender,SeniorCitizen,Partner,Dependents,tenure,PhoneService,"
    "MultipleLines,InternetService,OnlineSecurity,OnlineBackup,DeviceProtection,"
    "TechSupport,StreamingTV,StreamingMovies,Contract,PaperlessBilling,"
    "PaymentMethod,MonthlyCharges,TotalCharges,Churn"
)


def _telco_row(
    customer_id: str | None = None,
    tenure: str = "12",
    monthly_charges: str = "79.85",
    total_charges: str = "958.20",
    churn: str = "No",
) -> str:
    cid = customer_id or f"TELCO-{uuid4().hex[:8]}"
    return (
        f"{cid},Female,0,Yes,No,{tenure},Yes,No,Fiber optic,No,Yes,No,No,Yes,Yes,"
        f"Month-to-month,Yes,Electronic check,{monthly_charges},{total_charges},{churn}"
    )


def _build_csv(rows: list[str], headers: str = CSV_HEADERS) -> bytes:
    return ("\n".join([headers, *rows])).encode("utf-8")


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


def test_upload_valid_csv_with_bom_and_tenure_zero_blank_total_charges(
    api_client: TestClient,
    db_session: Session,
) -> None:
    id1 = f"VALID-{uuid4().hex[:6]}"
    id2 = f"VALID-{uuid4().hex[:6]}"
    csv_bytes = b"\xef\xbb\xbf" + _build_csv(
        [
            _telco_row(customer_id=f" {id1} ", tenure="0", total_charges="   ", churn="No"),
            _telco_row(customer_id=id2, tenure="24", total_charges="1916.40", churn="Yes"),
        ]
    )

    response = api_client.post(
        UPLOAD_URL,
        files={"file": ("telco_sample.csv", csv_bytes, "text/csv")},
    )
    assert response.status_code == 201
    body = response.json()
    assert body["filename"] == "telco_sample.csv"
    assert body["total_rows"] == 2
    assert body["valid_rows"] == 2
    assert body["invalid_rows"] == 0
    assert body["duplicate_records"] == 0
    assert body["missing_values"]["TotalCharges"] == 1
    assert body["churn_distribution"] == {
        "churned_count": 1,
        "retained_count": 1,
        "churn_rate": 0.5,
    }
    assert body["inserted_customers"] == 2

    c1 = db_session.scalar(select(Customer).where(Customer.external_customer_id == id1))
    c2 = db_session.scalar(select(Customer).where(Customer.external_customer_id == id2))
    assert c1 is not None and c1.total_charges == Decimal("0.00")
    assert c1.churn_label is not None and c1.churn_label.churned is False
    assert c2 is not None and c2.total_charges == Decimal("1916.40")
    assert c2.churn_label is not None and c2.churn_label.churned is True


def test_upload_rejects_non_csv_extension(api_client: TestClient) -> None:
    res = api_client.post(
        UPLOAD_URL,
        files={"file": ("customers.txt", b"a,b\n1,2", "text/plain")},
    )
    assert res.status_code == 422
    assert res.json()["error_code"] == "validation_error"


def test_upload_rejects_oversized_file(
    api_client: TestClient,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(settings, "MAX_UPLOAD_FILE_SIZE_MB", 1)
    oversized = b"x" * (1024 * 1024 + 10)
    res = api_client.post(
        UPLOAD_URL,
        files={"file": ("big.csv", oversized, "text/csv")},
    )
    assert res.status_code == 422
    assert "maximum allowed size" in res.json()["detail"].lower()


def test_upload_rejects_empty_and_malformed_csv(api_client: TestClient) -> None:
    empty_res = api_client.post(
        UPLOAD_URL,
        files={"file": ("empty.csv", b"   ", "text/csv")},
    )
    assert empty_res.status_code == 422

    header_only = api_client.post(
        UPLOAD_URL,
        files={"file": ("headers.csv", CSV_HEADERS.encode("utf-8"), "text/csv")},
    )
    assert header_only.status_code == 422

    malformed = api_client.post(
        UPLOAD_URL,
        files={"file": ("bad.csv", b'col1,col2\n"unclosed,quote', "text/csv")},
    )
    assert malformed.status_code == 422


def test_upload_rejects_missing_required_columns(api_client: TestClient) -> None:
    partial_headers = "customerID,gender,tenure,Churn"
    csv_bytes = _build_csv(["C-1,Female,5,No"], headers=partial_headers)
    res = api_client.post(
        UPLOAD_URL,
        files={"file": ("missing_cols.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 422
    assert "missing_columns" in res.json()["details"]


@pytest.mark.parametrize(
    ("bad_row", "expected_col"),
    [
        (_telco_row(tenure="5", total_charges="   "), "TotalCharges"),
        (_telco_row(tenure="5", total_charges="not_a_number"), "TotalCharges"),
        (_telco_row(churn="Maybe"), "Churn"),
        (_telco_row(monthly_charges="-12.00"), "MonthlyCharges"),
    ],
)
def test_upload_rejects_invalid_values_with_zero_partial_inserts(
    api_client: TestClient,
    db_session: Session,
    bad_row: str,
    expected_col: str,
) -> None:
    valid_id = f"SHOULD-ROLLBACK-{uuid4().hex[:6]}"
    csv_bytes = _build_csv(
        [
            _telco_row(customer_id=valid_id),
            bad_row,
        ]
    )

    before_count = db_session.scalar(select(func.count(Customer.id))) or 0
    res = api_client.post(
        UPLOAD_URL,
        files={"file": ("invalid_rows.csv", csv_bytes, "text/csv")},
    )
    after_count = db_session.scalar(select(func.count(Customer.id))) or 0

    assert res.status_code == 422
    assert after_count == before_count
    assert db_session.scalar(
        select(Customer).where(Customer.external_customer_id == valid_id)
    ) is None
    errors = res.json()["details"]["errors"]
    assert any(err["column"] == expected_col for err in errors)


def test_upload_rejects_duplicate_ids_within_csv_and_inserts_nothing(
    api_client: TestClient,
    db_session: Session,
) -> None:
    dup_id = f"CSV-DUP-{uuid4().hex[:6]}"
    unique_id = f"CSV-UNIQ-{uuid4().hex[:6]}"
    csv_bytes = _build_csv(
        [
            _telco_row(customer_id=unique_id),
            _telco_row(customer_id=dup_id),
            _telco_row(customer_id=dup_id),
        ]
    )

    res = api_client.post(
        UPLOAD_URL,
        files={"file": ("dup_in_csv.csv", csv_bytes, "text/csv")},
    )
    assert res.status_code == 422
    assert res.json()["details"]["duplicate_records"] == 1
    assert db_session.scalar(
        select(Customer).where(Customer.external_customer_id == unique_id)
    ) is None


def test_upload_rejects_existing_db_customer_ids_with_409_and_zero_partial_inserts(
    api_client: TestClient,
    db_session: Session,
) -> None:
    existing_id = f"DB-EXIST-{uuid4().hex[:6]}"
    new_id = f"DB-NEW-{uuid4().hex[:6]}"

    first_csv = _build_csv([_telco_row(customer_id=existing_id)])
    first_res = api_client.post(
        UPLOAD_URL,
        files={"file": ("first.csv", first_csv, "text/csv")},
    )
    assert first_res.status_code == 201

    second_csv = _build_csv(
        [
            _telco_row(customer_id=new_id),
            _telco_row(customer_id=existing_id),
        ]
    )
    second_res = api_client.post(
        UPLOAD_URL,
        files={"file": ("second.csv", second_csv, "text/csv")},
    )
    assert second_res.status_code == 409
    assert second_res.json()["error_code"] == "conflict"
    assert db_session.scalar(
        select(Customer).where(Customer.external_customer_id == new_id)
    ) is None
    assert db_session.scalar(select(func.count(CustomerChurnLabel.id))) >= 1


def test_ingestion_service_rolls_back_on_integrity_error() -> None:
    mock_db = MagicMock(spec=Session)
    mock_db.scalars.return_value.all.return_value = []
    mock_db.commit.side_effect = IntegrityError("stmt", "params", Exception("dup"))

    service = DatasetIngestionService(mock_db)
    csv_bytes = _build_csv([_telco_row()])

    with pytest.raises(ConflictError):
        service.ingest_csv("rollback.csv", csv_bytes)

    mock_db.rollback.assert_called_once()
