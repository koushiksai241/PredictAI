from pathlib import Path

from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session

from app.core.config import settings
from app.core.exceptions import ConflictError, ValidationError
from app.core.logging import get_logger
from app.models.customer import Customer, CustomerChurnLabel
from app.repositories.customer_repository import CustomerRepository
from app.schemas.dataset import ChurnDistribution, DatasetIngestionSummary
from app.services.dataset_validator import DatasetValidator

logger = get_logger(__name__)

ALLOWED_EXTENSIONS = frozenset({".csv"})


class DatasetIngestionService:
    """Orchestrates CSV dataset validation, duplicate checks, and atomic persistence."""

    def __init__(self, db: Session) -> None:
        self.db = db
        self.repository = CustomerRepository(db)
        self.validator = DatasetValidator()

    def validate_upload_metadata(self, filename: str | None) -> str:
        """Validate uploaded filename and extension."""
        if not filename or not filename.strip():
            raise ValidationError("Uploaded file must have a valid filename.")

        safe_name = Path(filename.strip()).name
        suffix = Path(safe_name).suffix.lower()
        if suffix not in ALLOWED_EXTENSIONS:
            raise ValidationError(
                f"Unsupported file type '{suffix or 'none'}'. Only .csv files are supported."
            )
        return safe_name

    def ingest_csv(self, filename: str | None, raw_bytes: bytes) -> DatasetIngestionSummary:
        """Validate an entire CSV dataset and atomically persist customers + churn labels."""
        safe_name = self.validate_upload_metadata(filename)

        if len(raw_bytes) > settings.max_upload_size_bytes:
            raise ValidationError(
                f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_FILE_SIZE_MB} MB."
            )

        validated = self.validator.validate_and_prepare(raw_bytes)

        external_ids = [
            item.customer_data["external_customer_id"] for item in validated.records
        ]
        existing_ids = self.repository.get_existing_external_ids(external_ids)
        if existing_ids:
            sample_conflicts = sorted(existing_ids)[:20]
            raise ConflictError(
                f"Dataset contains {len(existing_ids)} customer ID(s) that already exist in the database.",
                details={
                    "conflicting_count": len(existing_ids),
                    "conflicting_customer_ids": sample_conflicts,
                },
            )

        pairs = [
            (
                Customer(**item.customer_data),
                CustomerChurnLabel(churned=item.churned),
            )
            for item in validated.records
        ]

        try:
            inserted_count = self.repository.bulk_create_with_labels(pairs)
            self.db.commit()
        except IntegrityError as exc:
            self.db.rollback()
            logger.warning("Dataset ingestion integrity conflict: %s", type(exc).__name__)
            raise ConflictError(
                "Dataset ingestion failed due to a duplicate customer conflict. No records were inserted."
            ) from exc
        except Exception:
            self.db.rollback()
            raise

        logger.info(
            "Ingested dataset '%s': total=%s inserted=%s churned=%s",
            safe_name,
            validated.total_rows,
            inserted_count,
            validated.churned_count,
        )

        return DatasetIngestionSummary(
            filename=safe_name,
            total_rows=validated.total_rows,
            valid_rows=validated.total_rows,
            invalid_rows=0,
            duplicate_records=0,
            missing_values=validated.missing_values,
            churn_distribution=ChurnDistribution(
                churned_count=validated.churned_count,
                retained_count=validated.retained_count,
                churn_rate=validated.churn_rate,
            ),
            inserted_customers=inserted_count,
        )
