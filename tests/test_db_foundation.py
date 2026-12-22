from unittest.mock import MagicMock, patch

import pytest
from fastapi.testclient import TestClient

from app.core.config import settings
from app.core.exceptions import ConflictError, NotFoundError
from app.db.base import NAMING_CONVENTION, Base
from app.db.session import SessionLocal, check_db_connection, engine, get_db


def test_root_endpoint(client: TestClient) -> None:
    response = client.get("/")
    assert response.status_code == 200
    assert response.json() == {"message": "Welcome to PredictAI API"}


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
    assert engine.url.database == "predictai"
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


def test_domain_exception_handlers(client: TestClient) -> None:
    @client.app.get("/__test_not_found")
    def _not_found() -> None:
        raise NotFoundError("Customer not found")

    @client.app.get("/__test_conflict")
    def _conflict() -> None:
        raise ConflictError("Customer already exists")

    not_found_res = client.get("/__test_not_found")
    assert not_found_res.status_code == 404
    assert not_found_res.json() == {
        "detail": "Customer not found",
        "error_code": "not_found",
    }

    conflict_res = client.get("/__test_conflict")
    assert conflict_res.status_code == 409
    assert conflict_res.json() == {
        "detail": "Customer already exists",
        "error_code": "conflict",
    }


def test_postgresql_connection() -> None:
    assert check_db_connection() is True
