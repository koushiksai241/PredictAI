import pandas as pd
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.ml.preprocessing import (
    MODEL_FEATURE_COLUMNS,
    TARGET_COLUMN,
    split_features_and_target,
)
from app.models.customer import Customer, CustomerChurnLabel

MIN_TRAINING_ROWS = 20


def load_labeled_customers_dataframe(db: Session) -> pd.DataFrame:
    """Load labeled customers from PostgreSQL via inner join with CustomerChurnLabel."""
    feature_columns = [getattr(Customer, col) for col in MODEL_FEATURE_COLUMNS]
    stmt = select(
        *feature_columns,
        CustomerChurnLabel.churned.label(TARGET_COLUMN),
    ).join(CustomerChurnLabel, Customer.id == CustomerChurnLabel.customer_id)

    rows = db.execute(stmt).mappings().all()
    if not rows:
        raise ValueError(
            "No labeled customer records found in PostgreSQL. "
            "Ingest a labeled dataset before training."
        )

    df = pd.DataFrame([dict(row) for row in rows])
    return df


def load_training_dataset(
    db: Session,
    min_rows: int = MIN_TRAINING_ROWS,
) -> tuple[pd.DataFrame, pd.Series]:
    """Load and validate (X, y) from PostgreSQL, excluding IDs and metadata."""
    df = load_labeled_customers_dataframe(db)
    if len(df) < min_rows:
        raise ValueError(
            f"Insufficient labeled records for training: found {len(df)}, "
            f"require at least {min_rows}."
        )

    features, target = split_features_and_target(df, target_column=TARGET_COLUMN)
    unique_classes = set(target.unique().tolist())
    if unique_classes != {0, 1}:
        raise ValueError(
            f"Training requires both churn classes (0 and 1); found {sorted(unique_classes)}."
        )

    return features, target
