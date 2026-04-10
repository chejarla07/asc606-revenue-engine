"""
Pydantic v2 schemas for System models.
"""

from datetime import date, datetime
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from .base import BaseCreateSchema, BaseResponseSchema


# ============================================================================
# Accounting Calendar
# ============================================================================

class AccountingCalendarBase(BaseModel):
    """Base schema for accounting calendar."""
    period_name: str = Field(..., min_length=1, max_length=20)
    org_id: UUID
    period_start_date: date
    period_end_date: date
    period_type: str = Field(default="MONTH")
    fiscal_year: int
    fiscal_quarter: int
    is_adjustment_period: bool = False


class AccountingCalendarCreate(AccountingCalendarBase, BaseCreateSchema):
    """Schema for creating accounting calendar period."""
    pass


class AccountingCalendarUpdate(BaseModel):
    """Schema for updating accounting calendar period."""
    period_status: Optional[str] = None


class AccountingCalendarResponse(AccountingCalendarBase, BaseResponseSchema):
    """Schema for accounting calendar period response."""
    period_status: str
    created_at: datetime
    updated_at: Optional[datetime] = None


# ============================================================================
# Currency
# ============================================================================

class CurrencyBase(BaseModel):
    """Base schema for currency."""
    currency_code: str = Field(..., min_length=3, max_length=3)
    currency_name: str = Field(..., min_length=1, max_length=100)
    decimal_places: int = Field(default=2, ge=0, le=10)
    is_functional: bool = False
    is_reporting: bool = False
    is_transactional: bool = True


class CurrencyCreate(CurrencyBase, BaseCreateSchema):
    """Schema for creating currency."""
    pass


class CurrencyUpdate(BaseModel):
    """Schema for updating currency."""
    currency_name: Optional[str] = None
    is_functional: Optional[bool] = None
    is_reporting: Optional[bool] = None
    is_transactional: Optional[bool] = None


class CurrencyResponse(CurrencyBase, BaseResponseSchema):
    """Schema for currency response."""
    id: UUID
    created_at: datetime


# ============================================================================
# FX Rate
# ============================================================================

class FXRateBase(BaseModel):
    """Base schema for FX rate."""
    from_currency: str = Field(..., min_length=3, max_length=3)
    to_currency: str = Field(..., min_length=3, max_length=3)
    rate_date: date
    spot_rate: float = Field(..., gt=0)
    average_rate: Optional[float] = None
    rate_type: str = Field(default="SPOT")


class FXRateCreate(FXRateBase, BaseCreateSchema):
    """Schema for creating FX rate."""
    pass


class FXRateResponse(FXRateBase, BaseResponseSchema):
    """Schema for FX rate response."""
    id: UUID
    source_system: str
    created_at: datetime


# ============================================================================
# Organization
# ============================================================================

class OrganizationBase(BaseModel):
    """Base schema for organization."""
    org_code: str = Field(..., min_length=1, max_length=50)
    org_name: str = Field(..., min_length=1, max_length=255)
    legal_entity_id: Optional[str] = None
    functional_currency: str = Field(default="USD", min_length=3, max_length=3)
    reporting_currency: str = Field(default="USD", min_length=3, max_length=3)
    gl_system: str = Field(default="OTHER")
    timezone: str = Field(default="UTC")


class OrganizationCreate(OrganizationBase, BaseCreateSchema):
    """Schema for creating organization."""
    pass


class OrganizationUpdate(BaseModel):
    """Schema for updating organization."""
    org_name: Optional[str] = None
    legal_entity_id: Optional[str] = None
    functional_currency: Optional[str] = None
    reporting_currency: Optional[str] = None
    gl_system: Optional[str] = None
    timezone: Optional[str] = None


class OrganizationResponse(OrganizationBase, BaseResponseSchema):
    """Schema for organization response."""
    id: UUID
    is_active: bool
    created_at: datetime


# ============================================================================
# User
# ============================================================================

class UserBase(BaseModel):
    """Base schema for user."""
    username: str = Field(..., min_length=3, max_length=100)
    email: str = Field(..., min_length=1, max_length=255)
    full_name: str = Field(..., min_length=1, max_length=255)
    role: str = Field(default="READ_ONLY")
    org_ids: Optional[List[str]] = None


class UserCreate(UserBase, BaseCreateSchema):
    """Schema for creating user."""
    password: str = Field(..., min_length=8)


class UserUpdate(BaseModel):
    """Schema for updating user."""
    email: Optional[str] = None
    full_name: Optional[str] = None
    role: Optional[str] = None
    org_ids: Optional[List[str]] = None


class UserResponse(UserBase, BaseResponseSchema):
    """Schema for user response."""
    id: UUID
    is_active: bool
    mfa_enabled: bool
    last_login_at: Optional[datetime] = None
    created_at: datetime