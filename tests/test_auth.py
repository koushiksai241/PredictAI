from collections.abc import Generator
from datetime import timedelta
from uuid import uuid4

import pytest
from fastapi.testclient import TestClient
from pydantic import ValidationError as PydanticValidationError
from sqlalchemy.orm import Session

from app.core.config import Settings, settings
from app.core.security import create_access_token, hash_password
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.models.user import User

AUTH_URL = f"{settings.API_V1_PREFIX}/auth"
ANALYTICS_URL = f"{settings.API_V1_PREFIX}/analytics"
PREDICTIONS_URL = f"{settings.API_V1_PREFIX}/predictions"
CUSTOMERS_URL = f"{settings.API_V1_PREFIX}/customers"
DATASETS_URL = f"{settings.API_V1_PREFIX}/datasets"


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

    app.dependency_overrides[get_db] = _override_get_db
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)


def test_register_assigns_analyst_role_and_prevents_escalation(
    api_client: TestClient,
) -> None:
    email = f"analyst.{uuid4().hex[:6]}@predictai.com"
    res = api_client.post(
        f"{AUTH_URL}/register",
        json={
            "email": email,
            "full_name": "Test Analyst",
            "password": "StrongPassword123!",
            # Attempted privilege escalation must be ignored; role is always 'analyst'
            "role": "admin",
        },
    )
    assert res.status_code == 201
    body = res.json()
    assert body["email"] == email
    assert body["role"] == "analyst"
    assert body["is_active"] is True
    assert "hashed_password" not in body
    assert "password" not in body


def test_register_duplicate_email_returns_409_and_short_password_returns_422(
    api_client: TestClient,
) -> None:
    email = f"dup.{uuid4().hex[:6]}@predictai.com"
    payload = {
        "email": email,
        "full_name": "First User",
        "password": "StrongPassword123!",
    }
    assert api_client.post(f"{AUTH_URL}/register", json=payload).status_code == 201

    dup_res = api_client.post(f"{AUTH_URL}/register", json=payload)
    assert dup_res.status_code == 409
    assert dup_res.json()["error_code"] == "conflict"

    short_pw = api_client.post(
        f"{AUTH_URL}/register",
        json={"email": "short@predictai.com", "full_name": "Short", "password": "123"},
    )
    assert short_pw.status_code == 422


def test_login_success_and_generic_failure(api_client: TestClient) -> None:
    email = f"login.{uuid4().hex[:6]}@predictai.com"
    password = "StrongPassword123!"
    api_client.post(
        f"{AUTH_URL}/register",
        json={"email": email, "full_name": "Login User", "password": password},
    )

    ok_res = api_client.post(
        f"{AUTH_URL}/login",
        json={"email": email, "password": password},
    )
    assert ok_res.status_code == 200
    body = ok_res.json()
    assert body["token_type"] == "bearer"
    assert body["expires_in"] > 0
    assert body["user"]["email"] == email
    assert "hashed_password" not in body["user"]

    bad_pw = api_client.post(
        f"{AUTH_URL}/login",
        json={"email": email, "password": "WrongPassword!"},
    )
    bad_email = api_client.post(
        f"{AUTH_URL}/login",
        json={"email": "nobody@predictai.com", "password": password},
    )
    assert bad_pw.status_code == 401
    assert bad_email.status_code == 401
    assert bad_pw.headers.get("www-authenticate") == "Bearer"
    assert bad_pw.json()["detail"] == bad_email.json()["detail"] == "Invalid email or password."


def test_jwt_validation_expiration_tampering_and_inactive_user(
    api_client: TestClient,
    db_session: Session,
) -> None:
    user = User(
        email=f"jwt.{uuid4().hex[:6]}@predictai.com",
        full_name="JWT User",
        hashed_password=hash_password("StrongPassword123!"),
        role="analyst",
        is_active=True,
    )
    db_session.add(user)
    db_session.flush()

    valid_token, _ = create_access_token(subject=user.id, role=user.role)
    me_res = api_client.get(
        f"{AUTH_URL}/me",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert me_res.status_code == 200
    assert me_res.json()["id"] == user.id

    expired_token, _ = create_access_token(
        subject=user.id,
        role=user.role,
        expires_delta=timedelta(seconds=-10),
    )
    exp_res = api_client.get(
        f"{AUTH_URL}/me",
        headers={"Authorization": f"Bearer {expired_token}"},
    )
    assert exp_res.status_code == 401
    assert exp_res.headers.get("www-authenticate") == "Bearer"

    tampered_res = api_client.get(
        f"{AUTH_URL}/me",
        headers={"Authorization": f"Bearer {valid_token}tampered"},
    )
    assert tampered_res.status_code == 401

    # Deactivate user in DB; existing token must be rejected immediately.
    user.is_active = False
    db_session.flush()
    inactive_res = api_client.get(
        f"{AUTH_URL}/me",
        headers={"Authorization": f"Bearer {valid_token}"},
    )
    assert inactive_res.status_code == 401


def test_unauthenticated_access_to_protected_endpoints_returns_401(
    api_client: TestClient,
) -> None:
    for method, url in (
        ("get", f"{AUTH_URL}/me"),
        ("get", f"{ANALYTICS_URL}/overview"),
        ("get", f"{ANALYTICS_URL}/churn-by-contract"),
        ("get", f"{ANALYTICS_URL}/churn-by-tenure"),
        ("get", f"{PREDICTIONS_URL}/history"),
        ("get", f"{PREDICTIONS_URL}/explain/global"),
        ("post", f"{PREDICTIONS_URL}/single"),
        ("post", f"{PREDICTIONS_URL}/batch"),
        ("get", CUSTOMERS_URL),
        ("post", CUSTOMERS_URL),
        ("get", f"{CUSTOMERS_URL}/1"),
        ("put", f"{CUSTOMERS_URL}/1"),
        ("delete", f"{CUSTOMERS_URL}/1"),
        ("post", f"{DATASETS_URL}/upload"),
    ):
        res = getattr(api_client, method)(url)
        assert res.status_code == 401
        assert res.headers.get("www-authenticate") == "Bearer"


def test_rbac_admin_and_analyst_permissions_and_db_role_check(
    api_client: TestClient,
    db_session: Session,
) -> None:
    admin = User(
        email=f"admin.{uuid4().hex[:6]}@predictai.com",
        full_name="Admin User",
        hashed_password=hash_password("StrongAdmin123!"),
        role="admin",
        is_active=True,
    )
    analyst = User(
        email=f"analyst.{uuid4().hex[:6]}@predictai.com",
        full_name="Analyst User",
        hashed_password=hash_password("StrongAnalyst123!"),
        role="analyst",
        is_active=True,
    )
    db_session.add_all([admin, analyst])
    db_session.flush()

    admin_token, _ = create_access_token(subject=admin.id, role=admin.role)
    analyst_token, _ = create_access_token(subject=analyst.id, role=analyst.role)

    # Both admin and analyst can access analytics and customer read endpoints.
    for token in (admin_token, analyst_token):
        assert (
            api_client.get(
                f"{ANALYTICS_URL}/overview",
                headers={"Authorization": f"Bearer {token}"},
            ).status_code
            == 200
        )
        assert (
            api_client.get(
                CUSTOMERS_URL,
                headers={"Authorization": f"Bearer {token}"},
            ).status_code
            == 200
        )

    # Analyst is forbidden (403) on admin-only DELETE customer and dataset upload.
    del_forbidden = api_client.delete(
        f"{CUSTOMERS_URL}/999999",
        headers={"Authorization": f"Bearer {analyst_token}"},
    )
    assert del_forbidden.status_code == 403
    assert del_forbidden.json()["error_code"] == "forbidden"

    upload_forbidden = api_client.post(
        f"{DATASETS_URL}/upload",
        headers={"Authorization": f"Bearer {analyst_token}"},
        files={"file": ("test.csv", b"a,b\n1,2", "text/csv")},
    )
    assert upload_forbidden.status_code == 403
    assert upload_forbidden.json()["error_code"] == "forbidden"

    # Admin passes RBAC on both restricted endpoints (404 on missing ID, 422 on invalid CSV).
    admin_del = api_client.delete(
        f"{CUSTOMERS_URL}/999999",
        headers={"Authorization": f"Bearer {admin_token}"},
    )
    assert admin_del.status_code == 404

    admin_upload = api_client.post(
        f"{DATASETS_URL}/upload",
        headers={"Authorization": f"Bearer {admin_token}"},
        files={"file": ("test.csv", b"a,b\n1,2", "text/csv")},
    )
    assert admin_upload.status_code == 422


def test_jwt_config_validation() -> None:
    db_url = "postgresql+psycopg://postgres:secret@localhost:5432/predictai"

    for bad_secret in ("", "   ", "too-short-secret"):
        with pytest.raises(PydanticValidationError):
            Settings(
                DATABASE_URL=db_url,
                JWT_SECRET_KEY=bad_secret,
            )

    with pytest.raises(PydanticValidationError):
        Settings(
            DATABASE_URL=db_url,
            JWT_SECRET_KEY="a" * 32,
            ACCESS_TOKEN_EXPIRE_MINUTES=0,
        )

    valid = Settings(
        DATABASE_URL=db_url,
        JWT_SECRET_KEY="a" * 32,
        ACCESS_TOKEN_EXPIRE_MINUTES=15,
    )
    assert len(valid.JWT_SECRET_KEY) == 32
    assert valid.ACCESS_TOKEN_EXPIRE_MINUTES == 15
