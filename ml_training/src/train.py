import argparse

from app.core.config import settings
from app.core.logging import get_logger, setup_logging
from app.db.session import SessionLocal
from ml_training.src.data_loader import load_training_dataset
from ml_training.src.registry import SavedModelArtifact, save_model_artifact
from ml_training.src.trainer import train_and_evaluate_models

logger = get_logger(__name__)


def run_training_pipeline(
    version: str | None = None,
    cv_folds: int = 5,
    compact: bool = False,
) -> SavedModelArtifact:
    """Load labeled data from PostgreSQL, train/tune 3 models, and save winner."""
    setup_logging()
    db = SessionLocal()
    try:
        X, y = load_training_dataset(db)
    finally:
        db.close()

    logger.info(
        "Loaded %d labeled samples (churn rate=%.4f)",
        len(y),
        float(y.mean()),
    )

    result = train_and_evaluate_models(
        X=X,
        y=y,
        test_size=settings.MODEL_TEST_SIZE,
        random_state=settings.MODEL_RANDOM_STATE,
        cv_folds=cv_folds,
        compact=compact,
    )

    saved = save_model_artifact(
        result=result,
        artifacts_dir=settings.MODEL_ARTIFACTS_DIR,
        version=version,
    )

    logger.info(
        "Saved winning model '%s' (version=%s, roc_auc=%.4f, f1=%.4f) to %s",
        result.best_model.model_name,
        saved.version,
        result.best_model.metrics.roc_auc,
        result.best_model.metrics.f1_score,
        saved.model_path,
    )
    return saved


def main() -> None:
    parser = argparse.ArgumentParser(description="Train PredictAI churn models")
    parser.add_argument("--version", type=str, default=None, help="Optional artifact version tag")
    parser.add_argument("--cv-folds", type=int, default=5, help="Stratified CV folds")
    parser.add_argument(
        "--compact",
        action="store_true",
        help="Use compact hyperparameter grids for quick runs",
    )
    args = parser.parse_args()

    saved = run_training_pipeline(
        version=args.version,
        cv_folds=args.cv_folds,
        compact=args.compact,
    )
    print(f"Training complete. Selected model: {saved.metadata['selected_model']}")
    print(f"Version: {saved.version}")
    print(f"Metrics: {saved.metadata['best_model_metrics']}")


if __name__ == "__main__":
    main()
