from fastapi import APIRouter, Depends, File, UploadFile, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.core.config import settings
from app.core.exceptions import ValidationError
from app.db.session import get_db
from app.models.user import User
from app.schemas.dataset import DatasetIngestionSummary
from app.services.dataset_ingestion_service import DatasetIngestionService

router = APIRouter()

READ_CHUNK_SIZE = 1024 * 1024  # 1 MB


def get_dataset_ingestion_service(
    db: Session = Depends(get_db),
) -> DatasetIngestionService:
    """Dependency provider for DatasetIngestionService."""
    return DatasetIngestionService(db)


async def _read_upload_with_limit(upload: UploadFile, max_bytes: int) -> bytes:
    """Read UploadFile in chunks, aborting immediately if size exceeds max_bytes."""
    chunks: list[bytes] = []
    total_read = 0

    while True:
        chunk = await upload.read(READ_CHUNK_SIZE)
        if not chunk:
            break
        total_read += len(chunk)
        if total_read > max_bytes:
            raise ValidationError(
                f"File exceeds maximum allowed size of {settings.MAX_UPLOAD_FILE_SIZE_MB} MB."
            )
        chunks.append(chunk)

    return b"".join(chunks)


@router.post(
    "/upload",
    response_model=DatasetIngestionSummary,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and ingest a customer churn CSV dataset",
)
async def upload_dataset(
    file: UploadFile = File(..., description="IBM Telco-format CSV dataset"),
    _current_user: User = Depends(require_roles("admin")),
    service: DatasetIngestionService = Depends(get_dataset_ingestion_service),
) -> DatasetIngestionSummary:
    """Validate, clean, and atomically ingest a CSV dataset."""
    service.validate_upload_metadata(file.filename)
    raw_bytes = await _read_upload_with_limit(file, settings.max_upload_size_bytes)
    return service.ingest_csv(filename=file.filename, raw_bytes=raw_bytes)
