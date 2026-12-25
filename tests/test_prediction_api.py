from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sqlalchemy import func, select
from sqlalchemy.orm import Session
from xgboost import XGBClassifier

from app.api.dependencies.auth import get_current_user
from app.api.v1.endpoints.predictions import get_prediction_service
from app.core.config import settings
from app.core.exceptions import ModelUnavailableError
from app.db.session import SessionLocal, engine, get_db
from app.main import app
from app.ml.explainer import explain_prediction, get_global_feature_importance
from app.ml.model_loader import ModelLoader
from app.ml.preprocessing import MODEL_FEATURE_COLUMNS, build_telco_preprocessor
from app.models.customer import Customer
from app.models.prediction import PredictionHistory
from app.models.user import User
from app.services.prediction_service import PredictionService, classify_risk_level
from ml_training.src.registry import save_model_artifact
from ml_training.src.trainer import train_and_evaluate_models

PREDICTIONS_URL = f"{settings.API_V1_PREFIX}/predictions"


def _sample_features(**overrides: object) -> dict[str, object]:
    payload: dict[str, object] = {
        "tenure_months": 2,
        "monthly_charges": "95.50",
        "total_charges": "191.00",
        "senior_citizen": False,
        "partner": False,
        "dependents": False,
        "phone_service": True,
        "paperless_billing": True,
        "gender": "Female",
        "multiple_lines": "Yes",
        "internet_service": "Fiber optic",
        "online_security": "No",
        "online_backup": "No",
        "device_protection": "No",
        "tech_support": "No",
        "streaming_tv": "Yes",
        "streaming_movies": "Yes",
        "contract_type": "Month-to-month",
        "payment_method": "Electronic check",
    }
    payload.update(overrides)
    return payload


def _synthetic_training_data(n_samples: int = 60) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(42)
    rows: list[dict[str, object]] = []
    targets: list[int] = []
    for i in range(n_samples):
        churn = 1 if i % 3 == 0 else 0
        tenure = int(rng.integers(1, 10)) if churn else int(rng.integers(24, 70))
        monthly = float(rng.uniform(80.0, 110.0)) if churn else float(rng.uniform(20.0, 60.0))
        rows.append(
            {
                "tenure_months": tenure,
                "monthly_charges": round(monthly, 2),
                "total_charges": round(tenure * monthly, 2),
                "senior_citizen": int(i % 5 == 0),
                "partner": int(not churn),
                "dependents": int(not churn),
                "phone_service": 1,
                "paperless_billing": int(churn),
                "gender": "Female" if i % 2 == 0 else "Male",
                "multiple_lines": "Yes" if churn else "No",
                "internet_service": "Fiber optic" if churn else "DSL",
                "online_security": "No" if churn else "Yes",
                "online_backup": "No",
                "device_protection": "No" if churn else "Yes",
                "tech_support": "No" if churn else "Yes",
                "streaming_tv": "Yes",
                "streaming_movies": "No",
                "contract_type": "Month-to-month" if churn else "Two year",
                "payment_method": "Electronic check" if churn else "Credit card (automatic)",
            }
        )
        targets.append(churn)
    return pd.DataFrame(rows), pd.Series(targets, name="churned")


@pytest.fixture(scope="module")
def trained_artifacts_dir(tmp_path_factory: pytest.TempPathFactory) -> Path:
    artifacts_dir = tmp_path_factory.mktemp("day5_artifacts")
    X, y = _synthetic_training_data()
    result = train_and_evaluate_models(
        X=X,
        y=y,
        test_size=0.2,
        random_state=42,
        cv_folds=3,
        compact=True,
    )
    save_model_artifact(result=result, artifacts_dir=artifacts_dir, version="v_day5_test")
    return artifacts_dir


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
def api_client(
    db_session: Session,
    trained_artifacts_dir: Path,
) -> Generator[TestClient, None, None]:
    test_loader = ModelLoader(artifacts_dir=trained_artifacts_dir)

    def _override_get_db() -> Generator[Session, None, None]:
        yield db_session

    def _override_prediction_service() -> PredictionService:
        return PredictionService(db=db_session, loader=test_loader)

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
    app.dependency_overrides[get_prediction_service] = _override_prediction_service
    app.dependency_overrides[get_current_user] = _override_current_user
    try:
        with TestClient(app) as test_client:
            yield test_client
    finally:
        app.dependency_overrides.pop(get_db, None)
        app.dependency_overrides.pop(get_prediction_service, None)
        app.dependency_overrides.pop(get_current_user, None)


def test_risk_level_classification_thresholds() -> None:
    assert classify_risk_level(0.0) == "Low"
    assert classify_risk_level(0.3499) == "Low"
    assert classify_risk_level(0.35) == "Medium"
    assert classify_risk_level(0.6999) == "Medium"
    assert classify_risk_level(0.70) == "High"
    assert classify_risk_level(1.0) == "High"


def test_model_loader_caches_and_handles_missing_or_corrupt_artifacts(
    trained_artifacts_dir: Path,
    tmp_path: Path,
) -> None:
    loader = ModelLoader(artifacts_dir=trained_artifacts_dir)
    first = loader.get_model()
    second = loader.get_model()
    assert first is second
    assert first.model_version == "v_day5_test"

    reloaded = loader.reload()
    assert reloaded is not first
    assert reloaded.model_version == "v_day5_test"

    missing_loader = ModelLoader(artifacts_dir=tmp_path / "nonexistent")
    with pytest.raises(ModelUnavailableError) as exc_info:
        missing_loader.get_model()
    assert "nonexistent" not in exc_info.value.message

    corrupt_dir = tmp_path / "corrupt"
    corrupt_dir.mkdir()
    (corrupt_dir / "latest_model.json").write_text("{bad json", encoding="utf-8")
    corrupt_loader = ModelLoader(artifacts_dir=corrupt_dir)
    with pytest.raises(ModelUnavailableError):
        corrupt_loader.get_model()


def test_single_prediction_inline_features_and_shap_persistence(
    api_client: TestClient,
    db_session: Session,
) -> None:
    res = api_client.post(
        f"{PREDICTIONS_URL}/single",
        json={
            "external_customer_id": "ADHOC-001",
            "features": _sample_features(),
        },
    )
    assert res.status_code == 200
    body = res.json()

    assert body["prediction_id"] > 0
    assert body["customer_id"] is None
    assert body["external_customer_id"] == "ADHOC-001"
    assert body["model_version"] == "v_day5_test"
    assert 0.0 <= body["churn_probability"] <= 1.0
    assert body["predicted_churn"] is (body["churn_probability"] >= 0.50)
    assert body["risk_level"] in {"Low", "Medium", "High"}
    assert body["top_explanations"] is not None
    assert 1 <= len(body["top_explanations"]) <= settings.SHAP_TOP_N_FEATURES

    for item in body["top_explanations"]:
        assert item["feature"] in MODEL_FEATURE_COLUMNS
        if item["shap_value"] > 0:
            assert item["impact"] == "increases_churn"
        elif item["shap_value"] < 0:
            assert item["impact"] == "decreases_churn"
        else:
            assert item["impact"] == "neutral"

    persisted = db_session.get(PredictionHistory, body["prediction_id"])
    assert persisted is not None
    assert persisted.model_version == "v_day5_test"
    assert persisted.top_explanations is not None


def test_single_prediction_by_customer_id_and_on_delete_set_null(
    api_client: TestClient,
    db_session: Session,
) -> None:
    ext_id = f"PRED-CUST-{uuid4().hex[:6]}"
    customer = Customer(
        external_customer_id=ext_id,
        gender="Male",
        senior_citizen=False,
        partner=True,
        dependents=True,
        tenure_months=60,
        phone_service=True,
        multiple_lines="No",
        internet_service="DSL",
        online_security="Yes",
        online_backup="Yes",
        device_protection="Yes",
        tech_support="Yes",
        streaming_tv="No",
        streaming_movies="No",
        contract_type="Two year",
        paperless_billing=False,
        payment_method="Bank transfer (automatic)",
        monthly_charges=Decimal("45.00"),
        total_charges=Decimal("2700.00"),
    )
    db_session.add(customer)
    db_session.flush()

    res = api_client.post(
        f"{PREDICTIONS_URL}/single",
        json={"customer_id": customer.id},
    )
    assert res.status_code == 200
    pred_id = res.json()["prediction_id"]
    assert res.json()["customer_id"] == customer.id
    assert res.json()["external_customer_id"] == ext_id

    # Deleting customer should preserve prediction_history with customer_id=NULL.
    db_session.delete(customer)
    db_session.flush()
    db_session.expire_all()

    history_row = db_session.get(PredictionHistory, pred_id)
    assert history_row is not None
    assert history_row.customer_id is None


def test_single_prediction_validation_and_missing_customer(api_client: TestClient) -> None:
    assert api_client.post(f"{PREDICTIONS_URL}/single", json={}).status_code == 422
    assert (
        api_client.post(
            f"{PREDICTIONS_URL}/single",
            json={"customer_id": 1, "features": _sample_features()},
        ).status_code
        == 422
    )
    assert (
        api_client.post(
            f"{PREDICTIONS_URL}/single",
            json={"features": _sample_features(monthly_charges="-5.00")},
        ).status_code
        == 422
    )
    assert (
        api_client.post(
            f"{PREDICTIONS_URL}/single",
            json={"customer_id": 999999},
        ).status_code
        == 404
    )


def test_batch_prediction_atomic_persistence_and_invalid_rejection(
    api_client: TestClient,
    db_session: Session,
) -> None:
    res = api_client.post(
        f"{PREDICTIONS_URL}/batch",
        json={
            "items": [
                {"external_customer_id": "B-1", "features": _sample_features()},
                {
                    "external_customer_id": "B-2",
                    "features": _sample_features(
                        tenure_months=65,
                        contract_type="Two year",
                        internet_service="DSL",
                        monthly_charges="40.00",
                        total_charges="2600.00",
                    ),
                },
            ]
        },
    )
    assert res.status_code == 200
    body = res.json()
    assert body["total_processed"] == 2
    assert body["high_risk_count"] + body["medium_risk_count"] + body["low_risk_count"] == 2
    assert all(item["top_explanations"] is None for item in body["predictions"])

    before_count = db_session.scalar(select(func.count(PredictionHistory.id))) or 0
    bad_res = api_client.post(
        f"{PREDICTIONS_URL}/batch",
        json={
            "items": [
                {"external_customer_id": "B-VALID", "features": _sample_features()},
                {"external_customer_id": "B-MISSING", "customer_id": 999999},
            ]
        },
    )
    after_count = db_session.scalar(select(func.count(PredictionHistory.id))) or 0
    assert bad_res.status_code == 404
    assert after_count == before_count


def test_prediction_history_pagination_and_global_importance(
    api_client: TestClient,
) -> None:
    for idx in range(3):
        r = api_client.post(
            f"{PREDICTIONS_URL}/single",
            json={"external_customer_id": f"HIST-{idx}", "features": _sample_features()},
        )
        assert r.status_code == 200

    history_res = api_client.get(f"{PREDICTIONS_URL}/history", params={"skip": 0, "limit": 2})
    assert history_res.status_code == 200
    hist_body = history_res.json()
    assert hist_body["total"] >= 3
    assert len(hist_body["items"]) == 2

    global_res = api_client.get(f"{PREDICTIONS_URL}/explain/global")
    assert global_res.status_code == 200
    global_body = global_res.json()
    assert global_body["model_version"] == "v_day5_test"
    importances = global_body["feature_importances"]
    assert len(importances) == len(MODEL_FEATURE_COLUMNS)
    assert abs(sum(item["importance"] for item in importances) - 1.0) < 1e-4


def test_missing_model_artifact_returns_503_without_leaking_paths(
    db_session: Session,
    tmp_path: Path,
) -> None:
    missing_loader = ModelLoader(artifacts_dir=tmp_path / "missing_secret_dir")
    app.dependency_overrides[get_prediction_service] = lambda: PredictionService(
        db=db_session,
        loader=missing_loader,
    )
    app.dependency_overrides[get_current_user] = lambda: User(
        id=1,
        email="analyst@test.local",
        full_name="Test Analyst",
        hashed_password="x",
        role="analyst",
        is_active=True,
    )
    try:
        with TestClient(app) as client:
            res = client.post(
                f"{PREDICTIONS_URL}/single",
                json={"features": _sample_features()},
            )
        assert res.status_code == 503
        assert res.json()["error_code"] == "model_unavailable"
        assert "missing_secret_dir" not in res.json()["detail"]
    finally:
        app.dependency_overrides.pop(get_prediction_service, None)
        app.dependency_overrides.pop(get_current_user, None)


@pytest.mark.parametrize(
    "classifier",
    [
        LogisticRegression(max_iter=1000, random_state=42),
        RandomForestClassifier(n_estimators=20, random_state=42),
        XGBClassifier(n_estimators=20, max_depth=3, eval_metric="logloss", random_state=42),
    ],
)
def test_shap_explainer_supports_all_three_model_families(classifier: object) -> None:
    X, y = _synthetic_training_data(n_samples=36)
    pipeline = Pipeline(
        steps=[
            ("preprocessor", build_telco_preprocessor()),
            ("classifier", classifier),
        ]
    )
    pipeline.fit(X, y)

    explanations = explain_prediction(pipeline=pipeline, raw_row_df=X.iloc[[0]], top_n=5)
    assert len(explanations) == 5
    assert all(item["feature"] in MODEL_FEATURE_COLUMNS for item in explanations)

    global_imp = get_global_feature_importance(pipeline)
    assert len(global_imp) == len(MODEL_FEATURE_COLUMNS)
    assert abs(sum(item["importance"] for item in global_imp) - 1.0) < 1e-4
