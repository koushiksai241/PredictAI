from collections.abc import Generator
from decimal import Decimal
from pathlib import Path
from unittest.mock import patch
from uuid import uuid4

import numpy as np
import pandas as pd
import pytest
from sklearn.pipeline import Pipeline
from sqlalchemy.orm import Session

from app.db.session import SessionLocal, engine
from app.ml.preprocessing import EXCLUDED_NON_FEATURE_COLUMNS, MODEL_FEATURE_COLUMNS
from app.models.customer import Customer, CustomerChurnLabel
from ml_training.src.data_loader import load_training_dataset
from ml_training.src.evaluator import TunedModelCandidate, evaluate_model, select_best_model
from ml_training.src.registry import load_latest_model, save_model_artifact
from ml_training.src.trainer import compute_scale_pos_weight, train_and_evaluate_models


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


def _synthetic_telco_dataset(n_samples: int = 80, seed: int = 42) -> tuple[pd.DataFrame, pd.Series]:
    rng = np.random.default_rng(seed)
    rows: list[dict[str, object]] = []
    targets: list[int] = []

    for i in range(n_samples):
        is_churn = 1 if i % 4 == 0 else 0
        tenure = int(rng.integers(1, 15)) if is_churn else int(rng.integers(20, 72))
        monthly = float(rng.uniform(75.0, 110.0)) if is_churn else float(rng.uniform(20.0, 70.0))
        contract = "Month-to-month" if is_churn else "Two year"

        rows.append(
            {
                "tenure_months": tenure,
                "monthly_charges": round(monthly, 2),
                "total_charges": round(tenure * monthly, 2),
                "senior_citizen": int(i % 5 == 0),
                "partner": int(not is_churn),
                "dependents": int(not is_churn),
                "phone_service": 1,
                "paperless_billing": int(is_churn),
                "gender": "Female" if i % 2 == 0 else "Male",
                "multiple_lines": "Yes" if i % 3 == 0 else "No",
                "internet_service": "Fiber optic" if is_churn else "DSL",
                "online_security": "No" if is_churn else "Yes",
                "online_backup": "No",
                "device_protection": "Yes" if not is_churn else "No",
                "tech_support": "No" if is_churn else "Yes",
                "streaming_tv": "Yes",
                "streaming_movies": "No",
                "contract_type": contract,
                "payment_method": "Electronic check" if is_churn else "Credit card (automatic)",
            }
        )
        targets.append(is_churn)

    return pd.DataFrame(rows), pd.Series(targets, name="churned")


def test_load_training_dataset_from_postgresql_excludes_unlabeled_and_metadata(
    db_session: Session,
) -> None:
    prefix = uuid4().hex[:6]
    for idx in range(6):
        customer = Customer(
            external_customer_id=f"ML-{prefix}-{idx}",
            full_name=f"User {idx}",
            email=f"ml.{prefix}.{idx}@example.com",
            gender="Female" if idx % 2 == 0 else "Male",
            senior_citizen=False,
            partner=True,
            dependents=False,
            tenure_months=10 + idx,
            phone_service=True,
            multiple_lines="No",
            internet_service="DSL",
            online_security="Yes",
            online_backup="No",
            device_protection="Yes",
            tech_support="No",
            streaming_tv="No",
            streaming_movies="No",
            contract_type="One year",
            paperless_billing=True,
            payment_method="Mailed check",
            monthly_charges=Decimal("55.00"),
            total_charges=Decimal("550.00"),
        )
        # Leave last customer unlabeled to verify inner join skips unlabeled rows.
        if idx < 5:
            customer.churn_label = CustomerChurnLabel(churned=(idx % 2 == 0))
        db_session.add(customer)
    db_session.flush()

    X, y = load_training_dataset(db_session, min_rows=5)
    assert len(X) >= 5
    assert list(X.columns) == list(MODEL_FEATURE_COLUMNS)
    for excluded in EXCLUDED_NON_FEATURE_COLUMNS:
        assert excluded not in X.columns
    assert set(y.unique()).issubset({0, 1})


def test_load_training_dataset_raises_on_single_class(db_session: Session) -> None:
    df = pd.DataFrame(
        [
            {
                **{col: 1 for col in ("tenure_months", "monthly_charges", "total_charges", "senior_citizen", "partner", "dependents", "phone_service", "paperless_billing")},
                **{col: "No" for col in ("gender", "multiple_lines", "internet_service", "online_security", "online_backup", "device_protection", "tech_support", "streaming_tv", "streaming_movies", "contract_type", "payment_method")},
                "churned": False,
            }
            for _ in range(5)
        ]
    )
    with patch("ml_training.src.data_loader.load_labeled_customers_dataframe", return_value=df):
        with pytest.raises(ValueError, match="both churn classes"):
            load_training_dataset(db_session, min_rows=5)


def test_compute_scale_pos_weight_uses_training_labels_only() -> None:
    y_train = pd.Series([0, 0, 0, 1])
    assert compute_scale_pos_weight(y_train) == 3.0

    with pytest.raises(ValueError):
        compute_scale_pos_weight(pd.Series([0, 0, 0]))


def test_select_best_model_uses_cv_roc_auc_then_cv_f1_tie_breaker() -> None:
    dummy_pipe = Pipeline(steps=[])
    m1 = TunedModelCandidate(
        model_name="model_a",
        pipeline=dummy_pipe,
        best_params={},
        cv_roc_auc=0.85,
        cv_f1_score=0.70,
    )
    m2 = TunedModelCandidate(
        model_name="model_b",
        pipeline=dummy_pipe,
        best_params={},
        cv_roc_auc=0.85,
        cv_f1_score=0.75,
    )

    winner = select_best_model([m1, m2])
    assert winner.model_name == "model_b"


def test_evaluate_model_called_once_for_cv_selected_winner() -> None:
    X, y = _synthetic_telco_dataset(n_samples=80, seed=42)

    with patch(
        "ml_training.src.trainer.evaluate_model",
        wraps=evaluate_model,
    ) as spy_evaluate:
        result = train_and_evaluate_models(
            X=X,
            y=y,
            test_size=0.2,
            random_state=42,
            cv_folds=3,
            compact=True,
        )

    assert spy_evaluate.call_count == 1
    called_pipeline = spy_evaluate.call_args.args[0]
    assert called_pipeline is result.best_model.pipeline


def test_train_evaluate_and_persist_all_three_models(tmp_path: Path) -> None:
    X, y = _synthetic_telco_dataset(n_samples=80, seed=42)

    result = train_and_evaluate_models(
        X=X,
        y=y,
        test_size=0.2,
        random_state=42,
        cv_folds=3,
        compact=True,
    )

    assert result.train_size == 64
    assert result.test_size == 16
    assert abs(result.train_churn_rate - result.test_churn_rate) < 0.05
    assert result.scale_pos_weight == 3.0

    trained_names = {c.model_name for c in result.candidates}
    assert trained_names == {"logistic_regression", "random_forest", "xgboost"}

    for candidate in result.candidates:
        assert 0.0 <= candidate.cv_roc_auc <= 1.0
        assert 0.0 <= candidate.cv_f1_score <= 1.0

    cm = result.best_model.metrics.confusion_matrix
    assert cm["tn"] + cm["fp"] + cm["fn"] + cm["tp"] == 16

    saved = save_model_artifact(result=result, artifacts_dir=tmp_path, version="v_test_1")
    assert saved.model_path.exists()
    assert saved.metadata_path.exists()
    assert saved.latest_path.exists()

    loaded_pipeline, loaded_meta = load_latest_model(tmp_path)
    assert loaded_meta["version"] == "v_test_1"
    assert loaded_meta["selected_model"] == result.best_model.model_name
    assert loaded_meta["selection_criteria"] == {
        "primary": "cv_roc_auc",
        "tie_breaker": "cv_f1_score",
    }
    assert "roc_auc" in loaded_meta["best_model_metrics"]
    for row in loaded_meta["model_comparison"]:
        assert "cv_roc_auc" in row and "cv_f1_score" in row
        assert "confusion_matrix" not in row

    # Verify raw-feature inference directly on the reloaded pipeline.
    probs = loaded_pipeline.predict_proba(X.iloc[:3])
    assert probs.shape == (3, 2)
    assert np.all((probs >= 0.0) & (probs <= 1.0))
