from fastapi import APIRouter, status
from fastapi.responses import JSONResponse

from app.db.session import check_db_connection

router = APIRouter()


@router.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "PredictAI",
        "version": "1.0.0"
    }


@router.get("/health/ready", summary="Database readiness check")
def readiness_check() -> JSONResponse:
    """Verify PostgreSQL connectivity without requiring trained ML artifacts."""
    if check_db_connection():
        return JSONResponse(
            status_code=status.HTTP_200_OK,
            content={"status": "ready", "database": "connected"},
        )
    return JSONResponse(
        status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
        content={"status": "not_ready", "database": "disconnected"},
    )
