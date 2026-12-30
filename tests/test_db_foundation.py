from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from sqlalchemy.engine import make_url

from app.core.config import Settings, settings
from app.core.exceptions import ConflictError, NotFoundError
from app.db.base import NAMING_CONVENTION, Base
from app.db.session import SessionLocal, check_db_connection, engine, get_db
from app.main import FRONTEND_DIST_DIR


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    if (FRONTEND_DIST_DIR / "index.html").is_file():
        assert "text/html" in response.headers.get("content-type", "")
        assert "PredictAI" in response.text
    else:
        assert response.json() == {"message": "Welcome to PredictAI API"}


def test_unknown_api_route_returns_404_json(client: TestClient) -> None:
    response = client.get(f"{settings.API_V1_PREFIX}/does-not-exist")
    assert response.status_code == 404
    assert response.json() == {"detail": "Not Found"}


def test_health_endpoint(client: TestClient) -> None:
    response = client.get(f"{settings.API_V1_PREFIX}/health")
    assert response.status_code == 200
    assert response.json() == {
        "status": "healthy",
        "application": "PredictAI",
        "version": "1.0.0",
    }


def test_settings_loaded_from_env() -> None:
    assert settings.APP_NAME == "PredictAI"
    assert settings.API_V1_PREFIX == "/api/v1"
    assert settings.DATABASE_URL.startswith("postgresql+psycopg://")


def test_base_metadata_naming_convention() -> None:
    assert Base.metadata.naming_convention == NAMING_CONVENTION
    assert settings.DATABASE_URL is not None
    assert engine.url.database == make_url(settings.DATABASE_URL).database
    assert SessionLocal.kw["bind"] is engine


def test_get_db_closes_and_rolls_back_on_error() -> None:
    mock_session = MagicMock()
    with patch("app.db.session.SessionLocal", return_value=mock_session):
        gen = get_db()
        session = next(gen)
        assert session is mock_session

        with pytest.raises(RuntimeError):
            gen.throw(RuntimeError("boom"))

        mock_session.rollback.assert_called_once()
        mock_session.close.assert_called_once()


def test_domain_exception_handlers() -> None:
    from fastapi import FastAPI
    from app.core.exceptions import register_exception_handlers

    test_app = FastAPI()
    register_exception_handlers(test_app)

    @test_app.get("/__test_not_found")
    def _not_found() -> None:
        raise NotFoundError("Customer not found")

    @test_app.get("/__test_conflict")
    def _conflict() -> None:
        raise ConflictError("Customer already exists")

    with TestClient(test_app) as test_client:
        not_found_res = test_client.get("/__test_not_found")
        assert not_found_res.status_code == 404
        assert not_found_res.json() == {
            "detail": "Customer not found",
            "error_code": "not_found",
        }

        conflict_res = test_client.get("/__test_conflict")
        assert conflict_res.status_code == 409
        assert conflict_res.json() == {
            "detail": "Customer already exists",
            "error_code": "conflict",
        }


def test_postgresql_connection() -> None:
    assert check_db_connection() is True


def test_readiness_endpoint_ready_and_unavailable(client: TestClient) -> None:
    with patch("app.api.v1.endpoints.health.check_db_connection", return_value=True):
        ok_res = client.get(f"{settings.API_V1_PREFIX}/health/ready")
    assert ok_res.status_code == 200
    assert ok_res.json() == {"status": "ready", "database": "connected"}

    with patch("app.api.v1.endpoints.health.check_db_connection", return_value=False):
        fail_res = client.get(f"{settings.API_V1_PREFIX}/health/ready")
    assert fail_res.status_code == 503
    assert fail_res.json() == {"status": "not_ready", "database": "disconnected"}


def test_settings_builds_url_with_special_password_chars() -> None:
    cfg = Settings(
        DATABASE_URL="",
        POSTGRES_USER="postgres",
        POSTGRES_PASSWORD="p@ss:w0rd/with#special?chars",
        POSTGRES_HOST="db",
        POSTGRES_PORT=5432,
        POSTGRES_DB="predictai",
        JWT_SECRET_KEY="a" * 32,
    )
    assert cfg.DATABASE_URL is not None
    assert "@db:5432/predictai" in cfg.DATABASE_URL
    assert "p%40ss%3Aw0rd%2Fwith%23special%3Fchars" in cfg.DATABASE_URL
