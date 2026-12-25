import pandas as pd
import pytest
from sklearn.utils.validation import check_is_fitted

from app.ml.preprocessing import (
    EXCLUDED_NON_FEATURE_COLUMNS,
    MODEL_FEATURE_COLUMNS,
    TARGET_COLUMN,
    build_telco_preprocessor,
    clean_telco_dataframe,
    map_telco_columns_to_customer,
    split_features_and_target,
)


def test_clean_and_map_telco_dataframe() -> None:
    raw = pd.DataFrame(
        {
            " customerID ": [" 7590-VHVEG ", "5575-GNVDE"],
            "gender": ["Female ", " Male"],
            "TotalCharges": ["   ", "1889.50 "],
        }
    )

    cleaned = clean_telco_dataframe(raw)
    assert list(cleaned.columns) == ["customerID", "gender", "TotalCharges"]
    assert cleaned.loc[0, "customerID"] == "7590-VHVEG"
    assert pd.isna(cleaned.loc[0, "TotalCharges"])
    assert cleaned.loc[1, "TotalCharges"] == "1889.50"

    mapped = map_telco_columns_to_customer(cleaned)
    assert "external_customer_id" in mapped.columns
    assert "total_charges" in mapped.columns


def test_split_features_and_target_excludes_metadata_and_target() -> None:
    df = pd.DataFrame(
        [
            {
                "id": 1,
                "external_customer_id": "CUST-1",
                "full_name": "Alice",
                "email": "alice@example.com",
                "is_active": True,
                "gender": "Female",
                "senior_citizen": False,
                "partner": True,
                "dependents": False,
                "tenure_months": 12,
                "phone_service": True,
                "multiple_lines": "No",
                "internet_service": "DSL",
                "online_security": "Yes",
                "online_backup": "No",
                "device_protection": "Yes",
                "tech_support": "No",
                "streaming_tv": "No",
                "streaming_movies": "No",
                "contract_type": "One year",
                "paperless_billing": True,
                "payment_method": "Mailed check",
                "monthly_charges": 53.85,
                "total_charges": 646.20,
                "churned": True,
            }
        ]
    )

    features, target = split_features_and_target(df)

    assert list(features.columns) == list(MODEL_FEATURE_COLUMNS)
    assert TARGET_COLUMN not in features.columns
    for excluded in EXCLUDED_NON_FEATURE_COLUMNS:
        assert excluded not in features.columns
    assert target.tolist() == [1]


def test_build_telco_preprocessor_is_unfitted_and_handles_unknowns() -> None:
    preprocessor = build_telco_preprocessor()
    with pytest.raises(Exception):
        check_is_fitted(preprocessor)

    train_df = pd.DataFrame(
        [
            {
                "tenure_months": 1,
                "monthly_charges": 29.85,
                "total_charges": 29.85,
                "senior_citizen": 0,
                "partner": 1,
                "dependents": 0,
                "phone_service": 0,
                "paperless_billing": 1,
                "gender": "Female",
                "multiple_lines": "No phone service",
                "internet_service": "DSL",
                "online_security": "No",
                "online_backup": "Yes",
                "device_protection": "No",
                "tech_support": "No",
                "streaming_tv": "No",
                "streaming_movies": "No",
                "contract_type": "Month-to-month",
                "payment_method": "Electronic check",
            },
            {
                "tenure_months": 34,
                "monthly_charges": 56.95,
                "total_charges": 1889.50,
                "senior_citizen": 0,
                "partner": 0,
                "dependents": 0,
                "phone_service": 1,
                "paperless_billing": 0,
                "gender": "Male",
                "multiple_lines": "No",
                "internet_service": "DSL",
                "online_security": "Yes",
                "online_backup": "No",
                "device_protection": "Yes",
                "tech_support": "No",
                "streaming_tv": "No",
                "streaming_movies": "No",
                "contract_type": "One year",
                "payment_method": "Mailed check",
            },
        ]
    )

    test_df = train_df.iloc[[0]].copy()
    test_df.loc[0, "payment_method"] = "Crypto wallet"

    X_train = preprocessor.fit_transform(train_df)
    X_test = preprocessor.transform(test_df)

    assert X_train.shape[0] == 2
    assert X_test.shape == (1, X_train.shape[1])
