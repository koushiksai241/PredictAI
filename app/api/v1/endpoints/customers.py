from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.orm import Session

from app.api.dependencies.auth import require_roles
from app.db.session import get_db
from app.models.user import User
from app.schemas.customer import (
    ContractType,
    CustomerCreate,
    CustomerListResponse,
    CustomerResponse,
    CustomerUpdate,
)
from app.services.customer_service import CustomerService

router = APIRouter()

DEFAULT_PAGE_SIZE = 20
MAX_PAGE_SIZE = 100


def get_customer_service(db: Session = Depends(get_db)) -> CustomerService:
    """Dependency provider for CustomerService."""
    return CustomerService(db)


@router.post(
    "",
    response_model=CustomerResponse,
    status_code=status.HTTP_201_CREATED,
    summary="Create a new customer",
)
def create_customer(
    payload: CustomerCreate,
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerResponse:
    """Create a new customer record."""
    customer = service.create_customer(payload)
    return CustomerResponse.model_validate(customer)


@router.get(
    "",
    response_model=CustomerListResponse,
    status_code=status.HTTP_200_OK,
    summary="List customers with pagination",
)
def list_customers(
    skip: int = Query(default=0, ge=0, description="Number of records to skip"),
    limit: int = Query(
        default=DEFAULT_PAGE_SIZE,
        ge=1,
        le=MAX_PAGE_SIZE,
        description="Maximum number of records to return (max 100)",
    ),
    is_active: bool | None = Query(default=None, description="Filter by active status"),
    contract_type: ContractType | None = Query(
        default=None,
        description="Filter by contract type",
    ),
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerListResponse:
    """List customers using offset/limit pagination."""
    items, total = service.list_customers(
        skip=skip,
        limit=limit,
        is_active=is_active,
        contract_type=contract_type,
    )
    return CustomerListResponse(
        items=[CustomerResponse.model_validate(item) for item in items],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get(
    "/{customer_id}",
    response_model=CustomerResponse,
    status_code=status.HTTP_200_OK,
    summary="Get a customer by ID",
)
def get_customer(
    customer_id: int,
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerResponse:
    """Retrieve a single customer by primary key ID."""
    customer = service.get_customer(customer_id)
    return CustomerResponse.model_validate(customer)


@router.put(
    "/{customer_id}",
    response_model=CustomerResponse,
    status_code=status.HTTP_200_OK,
    summary="Update a customer by ID",
)
def update_customer(
    customer_id: int,
    payload: CustomerUpdate,
    _current_user: User = Depends(require_roles("admin", "analyst")),
    service: CustomerService = Depends(get_customer_service),
) -> CustomerResponse:
    """Update an existing customer record."""
    customer = service.update_customer(customer_id, payload)
    return CustomerResponse.model_validate(customer)


@router.delete(
    "/{customer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    summary="Delete a customer by ID",
)
def delete_customer(
    customer_id: int,
    _current_user: User = Depends(require_roles("admin")),
    service: CustomerService = Depends(get_customer_service),
) -> Response:
    """Delete an existing customer record."""
    service.delete_customer(customer_id)
    return Response(status_code=status.HTTP_204_NO_CONTENT)
