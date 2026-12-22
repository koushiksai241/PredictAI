import re
from datetime import datetime
from decimal import Decimal
from typing import Annotated, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

EMAIL_REGEX = re.compile(r"^[^@\s]+@[^@\s]+\.[^@\s]+$")

GenderType = Literal["Male", "Female", "Other"]
MultipleLinesType = Literal["Yes", "No", "No phone service"]
InternetServiceType = Literal["DSL", "Fiber optic", "No"]
InternetAddonType = Literal["Yes", "No", "No internet service"]
ContractType = Literal["Month-to-month", "One year", "Two year"]


def _validate_optional_email(value: str | None) -> str | None:
    if value is None:
        return None
    cleaned = value.strip().lower()
    if not cleaned:
        return None
    if not EMAIL_REGEX.match(cleaned):
        raise ValueError("Invalid email address format")
    return cleaned


class CustomerBase(BaseModel):
    """Shared customer input feature and profile attributes."""

    external_customer_id: Annotated[str, Field(min_length=1, max_length=64)]
    full_name: Annotated[str | None, Field(default=None, max_length=150)]
    email: Annotated[str | None, Field(default=None, max_length=255)]
    is_active: bool = True

    # Demographics
    gender: GenderType
    senior_citizen: bool = False
    partner: bool = False
    dependents: bool = False

    # Account & Services
    tenure_months: Annotated[int, Field(ge=0)]
    phone_service: bool = True
    multiple_lines: MultipleLinesType
    internet_service: InternetServiceType
    online_security: InternetAddonType
    online_backup: InternetAddonType
    device_protection: InternetAddonType
    tech_support: InternetAddonType
    streaming_tv: InternetAddonType
    streaming_movies: InternetAddonType

    # Contract & Billing
    contract_type: ContractType
    paperless_billing: bool = True
    payment_method: Annotated[str, Field(min_length=1, max_length=64)]
    monthly_charges: Annotated[Decimal, Field(ge=0, max_digits=10, decimal_places=2)]
    total_charges: Annotated[
        Decimal,
        Field(default=Decimal("0.00"), ge=0, max_digits=12, decimal_places=2),
    ]

    @field_validator("external_customer_id", "payment_method")
    @classmethod
    def strip_required_text(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _validate_optional_email(value)


class CustomerCreate(CustomerBase):
    """Schema for creating a new customer record."""


class CustomerUpdate(BaseModel):
    """Schema for updating an existing customer record."""

    external_customer_id: Annotated[str | None, Field(default=None, min_length=1, max_length=64)]
    full_name: Annotated[str | None, Field(default=None, max_length=150)]
    email: Annotated[str | None, Field(default=None, max_length=255)]
    is_active: bool | None = None

    gender: GenderType | None = None
    senior_citizen: bool | None = None
    partner: bool | None = None
    dependents: bool | None = None

    tenure_months: Annotated[int | None, Field(default=None, ge=0)]
    phone_service: bool | None = None
    multiple_lines: MultipleLinesType | None = None
    internet_service: InternetServiceType | None = None
    online_security: InternetAddonType | None = None
    online_backup: InternetAddonType | None = None
    device_protection: InternetAddonType | None = None
    tech_support: InternetAddonType | None = None
    streaming_tv: InternetAddonType | None = None
    streaming_movies: InternetAddonType | None = None

    contract_type: ContractType | None = None
    paperless_billing: bool | None = None
    payment_method: Annotated[str | None, Field(default=None, min_length=1, max_length=64)]
    monthly_charges: Annotated[Decimal | None, Field(default=None, ge=0, max_digits=10, decimal_places=2)]
    total_charges: Annotated[Decimal | None, Field(default=None, ge=0, max_digits=12, decimal_places=2)]

    @field_validator("external_customer_id", "payment_method")
    @classmethod
    def strip_optional_required_text(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("Field cannot be blank")
        return cleaned

    @field_validator("full_name")
    @classmethod
    def strip_optional_name(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("email")
    @classmethod
    def validate_email(cls, value: str | None) -> str | None:
        return _validate_optional_email(value)


class CustomerResponse(CustomerBase):
    """Schema returned for a single customer resource."""

    model_config = ConfigDict(from_attributes=True)

    id: int
    created_at: datetime
    updated_at: datetime


class CustomerListResponse(BaseModel):
    """Paginated response wrapper for customer listings."""

    items: list[CustomerResponse]
    total: int
    skip: int
    limit: int
