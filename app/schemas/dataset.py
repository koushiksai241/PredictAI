from pydantic import BaseModel, Field


class ChurnDistribution(BaseModel):
    """Summary of ground-truth churn target distribution in an ingested dataset."""

    churned_count: int = Field(ge=0)
    retained_count: int = Field(ge=0)
    churn_rate: float = Field(ge=0.0, le=1.0)


class RowValidationError(BaseModel):
    """Row-level validation error encountered during CSV ingestion."""

    row_number: int = Field(ge=1, description="1-based CSV file line number")
    column: str | None = None
    message: str


class DatasetIngestionSummary(BaseModel):
    """Summary returned after validating and persisting an uploaded dataset."""

    filename: str
    total_rows: int = Field(ge=0)
    valid_rows: int = Field(ge=0)
    invalid_rows: int = Field(ge=0)
    duplicate_records: int = Field(ge=0)
    missing_values: dict[str, int]
    churn_distribution: ChurnDistribution
    inserted_customers: int = Field(ge=0)
