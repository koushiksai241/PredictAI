import io
from dataclasses import dataclass
from decimal import Decimal, InvalidOperation, ROUND_HALF_UP
from typing import Any

import pandas as pd
from pandas.errors import EmptyDataError, ParserError

from app.core.exceptions import ValidationError
from app.ml.preprocessing import TELCO_REQUIRED_COLUMNS, clean_telco_dataframe
from app.schemas.dataset import RowValidationError

MAX_REPORTED_ROW_ERRORS = 50
TWO_PLACES = Decimal("0.01")

VALID_GENDERS = frozenset({"Male", "Female", "Other"})
VALID_MULTIPLE_LINES = frozenset({"Yes", "No", "No phone service"})
VALID_INTERNET_SERVICES = frozenset({"DSL", "Fiber optic", "No"})
VALID_INTERNET_ADDONS = frozenset({"Yes", "No", "No internet service"})
VALID_CONTRACTS = frozenset({"Month-to-month", "One year", "Two year"})

TRUTHY_VALUES = frozenset({"yes", "true", "1"})
FALSY_VALUES = frozenset({"no", "false", "0"})


@dataclass(frozen=True)
class ValidatedCustomerRecord:
    """Validated customer feature payload paired with separated churn label."""

    customer_data: dict[str, Any]
    churned: bool


@dataclass(frozen=True)
class ValidatedDatasetResult:
    """Result of validating an entire Telco CSV dataset."""

    records: list[ValidatedCustomerRecord]
    total_rows: int
    missing_values: dict[str, int]
    churned_count: int
    retained_count: int
    churn_rate: float


def _parse_bool(value: Any, column: str) -> bool:
    if pd.isna(value):
        raise ValueError(f"Missing required value for '{column}'")
    normalized = str(value).strip().lower()
    if normalized in TRUTHY_VALUES:
        return True
    if normalized in FALSY_VALUES:
        return False
    raise ValueError(f"Invalid boolean value '{value}' for '{column}'")


def _parse_enum(value: Any, column: str, allowed: frozenset[str]) -> str:
    if pd.isna(value):
        raise ValueError(f"Missing required value for '{column}'")
    text_val = str(value).strip()
    if text_val not in allowed:
        raise ValueError(
            f"Invalid value '{text_val}' for '{column}'. Allowed: {sorted(allowed)}"
        )
    return text_val


def _parse_non_negative_int(value: Any, column: str) -> int:
    if pd.isna(value):
        raise ValueError(f"Missing required value for '{column}'")
    text_val = str(value).strip()
    try:
        parsed = int(text_val)
    except ValueError as exc:
        raise ValueError(f"Invalid integer '{text_val}' for '{column}'") from exc
    if parsed < 0:
        raise ValueError(f"'{column}' must be >= 0, got {parsed}")
    return parsed


def _parse_non_negative_decimal(value: Any, column: str) -> Decimal:
    if pd.isna(value):
        raise ValueError(f"Missing required value for '{column}'")
    text_val = str(value).strip()
    try:
        parsed = Decimal(text_val)
    except InvalidOperation as exc:
        raise ValueError(f"Invalid numeric value '{text_val}' for '{column}'") from exc
    if not parsed.is_finite() or parsed < 0:
        raise ValueError(f"'{column}' must be a non-negative number, got '{text_val}'")
    return parsed.quantize(TWO_PLACES, rounding=ROUND_HALF_UP)


class DatasetValidator:
    """Validates uploaded IBM Telco CSV datasets before database persistence."""

    def validate_and_prepare(self, raw_bytes: bytes) -> ValidatedDatasetResult:
        """Parse, clean, and strictly validate all rows of an uploaded CSV."""
        if not raw_bytes or not raw_bytes.strip():
            raise ValidationError("Uploaded CSV file is empty.")

        try:
            decoded = raw_bytes.decode("utf-8-sig")
        except UnicodeDecodeError as exc:
            raise ValidationError(
                "File encoding must be UTF-8 (with or without BOM)."
            ) from exc

        try:
            raw_df = pd.read_csv(
                io.StringIO(decoded),
                dtype=str,
                keep_default_na=False,
            )
        except (EmptyDataError, ParserError, ValueError) as exc:
            raise ValidationError(f"Malformed CSV file: {exc}") from exc

        cleaned_df = clean_telco_dataframe(raw_df)

        missing_columns = [
            col for col in TELCO_REQUIRED_COLUMNS if col not in cleaned_df.columns
        ]
        if missing_columns:
            raise ValidationError(
                "CSV is missing required columns.",
                details={"missing_columns": missing_columns},
            )

        total_rows = len(cleaned_df)
        if total_rows == 0:
            raise ValidationError("CSV file contains headers but no data rows.")

        missing_values = {
            col: int(cleaned_df[col].isna().sum()) for col in TELCO_REQUIRED_COLUMNS
        }

        row_errors: list[RowValidationError] = []
        seen_ids: set[str] = set()
        duplicate_records = 0
        invalid_row_numbers: set[int] = set()
        records: list[ValidatedCustomerRecord] = []
        churned_count = 0

        for idx, row in enumerate(cleaned_df.to_dict(orient="records"), start=2):
            row_has_error = False

            def record_error(column: str, message: str) -> None:
                nonlocal row_has_error
                row_has_error = True
                invalid_row_numbers.add(idx)
                if len(row_errors) < MAX_REPORTED_ROW_ERRORS:
                    row_errors.append(
                        RowValidationError(
                            row_number=idx,
                            column=column,
                            message=message,
                        )
                    )

            raw_id = row.get("customerID")
            external_id = ""
            if pd.isna(raw_id) or not str(raw_id).strip():
                record_error("customerID", "Missing required value for 'customerID'")
            else:
                external_id = str(raw_id).strip()
                if len(external_id) > 64:
                    record_error("customerID", "'customerID' exceeds maximum length of 64")
                elif external_id in seen_ids:
                    duplicate_records += 1
                    record_error("customerID", f"Duplicate customerID '{external_id}' in CSV")
                else:
                    seen_ids.add(external_id)

            tenure_months: int | None = None
            try:
                tenure_months = _parse_non_negative_int(row.get("tenure"), "tenure")
            except ValueError as exc:
                record_error("tenure", str(exc))

            monthly_charges: Decimal | None = None
            try:
                monthly_charges = _parse_non_negative_decimal(
                    row.get("MonthlyCharges"), "MonthlyCharges"
                )
            except ValueError as exc:
                record_error("MonthlyCharges", str(exc))

            total_charges: Decimal | None = None
            raw_total = row.get("TotalCharges")
            if pd.isna(raw_total):
                if tenure_months == 0:
                    total_charges = Decimal("0.00")
                elif tenure_months is not None and tenure_months > 0:
                    record_error(
                        "TotalCharges",
                        "Blank 'TotalCharges' is only allowed when tenure is 0",
                    )
                else:
                    record_error("TotalCharges", "Missing required value for 'TotalCharges'")
            else:
                try:
                    total_charges = _parse_non_negative_decimal(raw_total, "TotalCharges")
                except ValueError as exc:
                    record_error("TotalCharges", str(exc))

            churned: bool | None = None
            try:
                churned = _parse_bool(row.get("Churn"), "Churn")
            except ValueError as exc:
                record_error("Churn", str(exc))

            parsed_fields: dict[str, Any] = {}
            enum_specs = (
                ("gender", "gender", VALID_GENDERS),
                ("MultipleLines", "multiple_lines", VALID_MULTIPLE_LINES),
                ("InternetService", "internet_service", VALID_INTERNET_SERVICES),
                ("OnlineSecurity", "online_security", VALID_INTERNET_ADDONS),
                ("OnlineBackup", "online_backup", VALID_INTERNET_ADDONS),
                ("DeviceProtection", "device_protection", VALID_INTERNET_ADDONS),
                ("TechSupport", "tech_support", VALID_INTERNET_ADDONS),
                ("StreamingTV", "streaming_tv", VALID_INTERNET_ADDONS),
                ("StreamingMovies", "streaming_movies", VALID_INTERNET_ADDONS),
                ("Contract", "contract_type", VALID_CONTRACTS),
            )
            for csv_col, model_col, allowed in enum_specs:
                try:
                    parsed_fields[model_col] = _parse_enum(row.get(csv_col), csv_col, allowed)
                except ValueError as exc:
                    record_error(csv_col, str(exc))

            bool_specs = (
                ("SeniorCitizen", "senior_citizen"),
                ("Partner", "partner"),
                ("Dependents", "dependents"),
                ("PhoneService", "phone_service"),
                ("PaperlessBilling", "paperless_billing"),
            )
            for csv_col, model_col in bool_specs:
                try:
                    parsed_fields[model_col] = _parse_bool(row.get(csv_col), csv_col)
                except ValueError as exc:
                    record_error(csv_col, str(exc))

            raw_payment = row.get("PaymentMethod")
            if pd.isna(raw_payment) or not str(raw_payment).strip():
                record_error("PaymentMethod", "Missing required value for 'PaymentMethod'")
            else:
                payment_method = str(raw_payment).strip()
                if len(payment_method) > 64:
                    record_error(
                        "PaymentMethod", "'PaymentMethod' exceeds maximum length of 64"
                    )
                else:
                    parsed_fields["payment_method"] = payment_method

            if not row_has_error:
                assert tenure_months is not None
                assert monthly_charges is not None
                assert total_charges is not None
                assert churned is not None

                customer_data = {
                    "external_customer_id": external_id,
                    "tenure_months": tenure_months,
                    "monthly_charges": monthly_charges,
                    "total_charges": total_charges,
                    **parsed_fields,
                }
                records.append(
                    ValidatedCustomerRecord(
                        customer_data=customer_data,
                        churned=churned,
                    )
                )
                if churned:
                    churned_count += 1

        invalid_rows = len(invalid_row_numbers)
        valid_rows = total_rows - invalid_rows

        if row_errors:
            raise ValidationError(
                f"Dataset validation failed for {invalid_rows} of {total_rows} rows. "
                "No records were inserted.",
                details={
                    "total_rows": total_rows,
                    "valid_rows": valid_rows,
                    "invalid_rows": invalid_rows,
                    "duplicate_records": duplicate_records,
                    "missing_values": missing_values,
                    "errors": [err.model_dump() for err in row_errors],
                },
            )

        retained_count = total_rows - churned_count
        churn_rate = round(churned_count / total_rows, 4)

        return ValidatedDatasetResult(
            records=records,
            total_rows=total_rows,
            missing_values=missing_values,
            churned_count=churned_count,
            retained_count=retained_count,
            churn_rate=churn_rate,
        )
