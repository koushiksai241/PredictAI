from fastapi import APIRouter, Depends, Query, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.prediction import (
    BatchPredictionRequest,
    BatchPredictionResponse,
    GlobalFeatureImportanceResponse,
    PredictionHistoryItem,
    PredictionHistoryListResponse,
    PredictionResponse,
    RiskLevelType,
    SinglePredictionRequest,
)
from app.services.prediction_service import PredictionService

router = APIRouter()

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def get_prediction_service(db: Session = Depends(get_db)) -> PredictionService:
    """Dependency provider for PredictionService."""
    return PredictionService(db)


@router.post(
    "/single",
    response_model=PredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Predict churn for a single customer",
)
def predict_single(
    payload: SinglePredictionRequest,
    include_explanations: bool = Query(
        default=True,
        description="Include top SHAP feature contributions",
    ),
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: PredictionService = Depends(get_prediction_service),
) -> PredictionResponse:
    """Predict churn probability, risk level, and SHAP explanations for one customer."""
    return service.predict_single(
        request=payload,
        include_explanations=include_explanations,
    )


@router.post(
    "/batch",
    response_model=BatchPredictionResponse,
    status_code=status.HTTP_200_OK,
    summary="Predict churn for a batch of customers",
)
def predict_batch(
    payload: BatchPredictionRequest,
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: PredictionService = Depends(get_prediction_service),
) -> BatchPredictionResponse:
    """Run vectorized batch churn prediction and persist all records atomically."""
    return service.predict_batch(payload)


@router.get(
    "/history",
    response_model=PredictionHistoryListResponse,
    status_code=status.HTTP_200_OK,
    summary="List prediction history",
)
def list_prediction_history(
    skip: int = Query(default=0, ge=0),
    limit: int = Query(default=DEFAULT_PAGE_SIZE, ge=1, le=MAX_PAGE_SIZE),
    customer_id: int | None = Query(default=None, ge=1),
    risk_level: RiskLevelType | None = Query(default=None),
    predicted_churn: bool | None = Query(default=None),
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: PredictionService = Depends(get_prediction_service),
) -> PredictionHistoryListResponse:
    """Retrieve paginated prediction history records."""
    items, total = service.list_history(
        skip=skip,
        limit=limit,
        customer_id=customer_id,
        risk_level=risk_level,
        predicted_churn=predicted_churn,
    )
    return PredictionHistoryListResponse(
        items=[PredictionHistoryItem.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/explain/global",
    response_model=GlobalFeatureImportanceResponse,
    status_code=status.HTTP_200_OK,
    summary="Get global feature importance",
)
def get_global_feature_importance(
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: PredictionService = Depends(get_prediction_service),
) -> GlobalFeatureImportanceResponse:
    """Return normalized global feature importance for the active churn model."""
    return service.get_global_importance()
