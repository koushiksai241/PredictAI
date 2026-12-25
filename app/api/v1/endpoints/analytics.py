from fastapi import APIRouter, Depends, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.analytics import (
    AnalyticsOverviewResponse,
    ContractChurnResponse,
    TenureChurnResponse,
)
from app.services.analytics_service import AnalyticsService

router = APIRouter()


def get_analytics_service(db: Session = Depends(get_db)) -> AnalyticsService:
    """Dependency provider for AnalyticsService."""
    return AnalyticsService(db)


@router.get(
    "/overview",
    response_model=AnalyticsOverviewResponse,
    status_code=status.HTTP_200_OK,
    summary="Get overall customer, churn, and prediction analytics",
)
def get_analytics_overview(
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> AnalyticsOverviewResponse:
    """Return platform-wide churn and prediction analytics."""
    return service.get_overview()


@router.get(
    "/churn-by-contract",
    response_model=ContractChurnResponse,
    status_code=status.HTTP_200_OK,
    summary="Get actual churn breakdown by contract type",
)
def get_churn_by_contract(
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> ContractChurnResponse:
    """Return labeled churn statistics grouped by contract type."""
    return service.get_churn_by_contract()


@router.get(
    "/churn-by-tenure",
    response_model=TenureChurnResponse,
    status_code=status.HTTP_200_OK,
    summary="Get actual churn breakdown by tenure band",
)
def get_churn_by_tenure(
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: AnalyticsService = Depends(get_analytics_service),
) -> TenureChurnResponse:
    """Return labeled churn statistics grouped by customer tenure bands."""
    return service.get_churn_by_tenure()
