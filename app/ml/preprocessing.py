import pandas as pd
from sklearn.compose import ColumnTransformer
from sklearn.impute import SimpleImputer
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import OneHotEncoder, StandardScaler

TELCO_REQUIRED_COLUMNS: tuple[str, ...] = (
    "customerID",
    "gender",
    "SeniorCitizen",
    "Partner",
    "Dependents",
    "tenure",
    "PhoneService",
    "MultipleLines",
    "InternetService",
    "OnlineSecurity",
    "OnlineBackup",
    "DeviceProtection",
    "TechSupport",
    "StreamingTV",
    "StreamingMovies",
    "Contract",
    "PaperlessBilling",
    "PaymentMethod",
    "MonthlyCharges",
    "TotalCharges",
    "Churn",
)

TELCO_TO_CUSTOMER_COLUMN_MAP: dict[str, str] = {
    "customerID": "external_customer_id",
    "gender": "gender",
    "SeniorCitizen": "senior_citizen",
    "Partner": "partner",
    "Dependents": "dependents",
    "tenure": "tenure_months",
    "PhoneService": "phone_service",
    "MultipleLines": "multiple_lines",
    "InternetService": "internet_service",
    "OnlineSecurity": "online_security",
    "OnlineBackup": "online_backup",
    "DeviceProtection": "device_protection",
    "TechSupport": "tech_support",
    "StreamingTV": "streaming_tv",
    "StreamingMovies": "streaming_movies",
    "Contract": "contract_type",
    "PaperlessBilling": "paperless_billing",
    "PaymentMethod": "payment_method",
    "MonthlyCharges": "monthly_charges",
    "TotalCharges": "total_charges",
}

TARGET_COLUMN = "churned"

NUMERIC_FEATURES: tuple[str, ...] = (
    "tenure_months",
    "monthly_charges",
    "total_charges",
)

BOOLEAN_FEATURES: tuple[str, ...] = (
    "senior_citizen",
    "partner",
    "dependents",
    "phone_service",
    "paperless_billing",
)

CATEGORICAL_FEATURES: tuple[str, ...] = (
    "gender",
    "multiple_lines",
    "internet_service",
    "online_security",
    "online_backup",
    "device_protection",
    "tech_support",
    "streaming_tv",
    "streaming_movies",
    "contract_type",
    "payment_method",
)

# Excludes identifiers, customer metadata, account lifecycle flags, timestamps, and target label.
MODEL_FEATURE_COLUMNS: tuple[str, ...] = (
    *NUMERIC_FEATURES,
    *BOOLEAN_FEATURES,
    *CATEGORICAL_FEATURES,
)

EXCLUDED_NON_FEATURE_COLUMNS: frozenset[str] = frozenset(
    {
        "id",
        "external_customer_id",
        "full_name",
        "email",
        "is_active",
        "created_at",
        "updated_at",
        TARGET_COLUMN,
        "Churn",
        "customerID",
    }
)


def clean_telco_dataframe(df: pd.DataFrame) -> pd.DataFrame:
    """Trim whitespace in string columns and normalize blank strings to NA."""
    cleaned = df.copy()
    cleaned.columns = [str(col).strip() for col in cleaned.columns]

    for col in cleaned.columns:
        if pd.api.types.is_string_dtype(cleaned[col]) or cleaned[col].dtype == object:
            series = cleaned[col].astype("string").str.strip()
            cleaned[col] = series.replace("", pd.NA)

    return cleaned


def map_telco_columns_to_customer(df: pd.DataFrame) -> pd.DataFrame:
    """Rename IBM Telco columns to internal Customer schema column names."""
    rename_map = {
        src: dst for src, dst in TELCO_TO_CUSTOMER_COLUMN_MAP.items() if src in df.columns
    }
    return df.rename(columns=rename_map)


def split_features_and_target(
    df: pd.DataFrame,
    target_column: str = TARGET_COLUMN,
) -> tuple[pd.DataFrame, pd.Series]:
    """Separate validated model input features from the churn target column."""
    missing = [col for col in MODEL_FEATURE_COLUMNS if col not in df.columns]
    if missing:
        raise ValueError(f"Missing required model feature columns: {missing}")
    if target_column not in df.columns:
        raise ValueError(f"Missing target column '{target_column}'")

    features = df.loc[:, list(MODEL_FEATURE_COLUMNS)].copy()
    for col in NUMERIC_FEATURES:
        features[col] = pd.to_numeric(features[col], errors="raise")
    for col in BOOLEAN_FEATURES:
        features[col] = features[col].astype(int)

    target = df[target_column].astype(int).copy()
    return features, target


def build_telco_preprocessor() -> ColumnTransformer:
    """Build an unfitted Scikit-learn ColumnTransformer for Telco churn features.

    Callers must fit this transformer only on training splits (never on the full dataset).
    """
    numeric_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="median")),
            ("scaler", StandardScaler()),
        ]
    )

    boolean_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
        ]
    )

    categorical_pipeline = Pipeline(
        steps=[
            ("imputer", SimpleImputer(strategy="most_frequent")),
            (
                "encoder",
                OneHotEncoder(handle_unknown="ignore", sparse_output=False),
            ),
        ]
    )

    return ColumnTransformer(
        transformers=[
            ("num", numeric_pipeline, list(NUMERIC_FEATURES)),
            ("bool", boolean_pipeline, list(BOOLEAN_FEATURES)),
            ("cat", categorical_pipeline, list(CATEGORICAL_FEATURES)),
        ],
        remainder="drop",
        verbose_feature_names_out=False,
    )
