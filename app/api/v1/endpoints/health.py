
from fastapi import APIRouter

router = APIRouter()


@router.get("/health")
def health_check():

    return {
        "status": "healthy",
        "application": "PredictAI",
        "version": "1.0.0"
    }
