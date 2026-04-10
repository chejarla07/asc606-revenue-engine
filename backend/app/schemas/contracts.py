"""Pydantic schemas for Revenue Contracts."""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator

from .base import BaseCreateSchema, BaseUpdateSchema, BaseResponseSchema


# ============================================================================
# ENUMS
# ============================================================================

class ContractStatus(str, Enum):
    """Revenue Contract status."""
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    ACTIVE = "ACTIVE"
    CLOSED = "CLOSED"
    CANCELLED = "CANCELLED"


class POBStatus(str, Enum):
    """Performance Obligation status."""
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    PARTIALLY_SATISFIED = "PARTIALLY_SATISFIED"
    SATISFIED = "SATISFIED"
    CANCELLED = "CANCELLED"


class RecognitionMethod(str, Enum):
    """Recognition methods."""
    STRAIGHT_LINE = "STRAIGHT_LINE"
    MILESTONE = "MILESTONE"
    USAGE_BASED = "USAGE_BASED"
    POINT_IN_TIME = "POINT_IN_TIME"
    RATABLE_WITH_VC = "RATABLE_WITH_VC"
    IMMEDIATE = "IMMEDIATE"


class ApprovalStatus(str, Enum):
    """Approval status."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NOT_REQUIRED = "NOT_REQUIRED"


# ============================================================================
# CONTRACT LINE SCHEMAS
# ============================================================================

class ContractLineBase(BaseModel):
    """Base schema for contract lines."""

    model_config = ConfigDict(str_strip_whitespace=True)

    transaction_line_id: UUID = Field(description="Source transaction line ID")
    pob_id: Optional[UUID] = Field(default=None, description="Performance obligation ID")
    pob_template_id: Optional[UUID] = Field(default=None, description="POB template ID")
    line_sequence: int = Field(ge=1, description="Line sequence number")
    extended_selling_price: Decimal = Field(ge=0, description="Extended selling price")
    extended_allocatable_price: Decimal = Field(ge=0, description="Allocatable price")
    allocated_price: Decimal = Field(ge=0, description="Allocated price")
    revenue_start_date: date = Field(description="Revenue start date")
    revenue_end_date: Optional[date] = Field(default=None, description="Revenue end date")
    recognition_method: RecognitionMethod = Field(
        default=RecognitionMethod.STRAIGHT_LINE,
        description="Recognition method",
    )


class ContractLineCreate(ContractLineBase):
    """Schema for creating a contract line."""

    pass


class ContractLineResponse(ContractLineBase, BaseResponseSchema):
    """Schema for contract line response."""

    rc_id: UUID
    ssp_value: Decimal
    ssp_method: str
    carve_adjustment: Decimal
    unreleased_revenue: Decimal
    released_revenue: Decimal
    vc_amount: Decimal
    hold_name: Optional[str]
    line_status: str


# ============================================================================
# PERFORMANCE OBLIGATION SCHEMAS
# ============================================================================

class PerformanceObligationBase(BaseModel):
    """Base schema for performance obligations."""

    model_config = ConfigDict(str_strip_whitespace=True)

    pob_number: str = Field(min_length=1, max_length=50, description="POB number")
    pob_name: str = Field(min_length=1, max_length=255, description="POB name")
    pob_type: str = Field(description="POB type")
    pob_template_id: Optional[UUID] = Field(default=None, description="POB template ID")
    recognition_method: RecognitionMethod = Field(description="Recognition method")
    recognition_basis: str = Field(default="OVER_TIME", description="Recognition basis")
    start_date: date = Field(description="Start date")
    end_date: Optional[date] = Field(default=None, description="End date")
    total_allocated_amount: Decimal = Field(ge=0, description="Total allocated amount")


class PerformanceObligationCreate(PerformanceObligationBase):
    """Schema for creating a performance obligation."""

    @field_validator("end_date")
    @classmethod
    def validate_dates(cls, v: Optional[date], info) -> Optional[date]:
        if v and "start_date" in info.data and v < info.data["start_date"]:
            raise ValueError("end_date must be >= start_date")
        return v


class PerformanceObligationResponse(PerformanceObligationBase, BaseResponseSchema):
    """Schema for performance obligation response."""

    rc_id: UUID
    pob_status: POBStatus
    released_amount: Decimal
    unreleased_amount: Decimal
    contract_asset: Decimal
    contract_liability: Decimal
    hold_name: Optional[str]
    approval_status: ApprovalStatus
    is_satisfied: bool
    satisfaction_date: Optional[date]
    vc_amount: Decimal
    second_level_allocation_enabled: bool


# ============================================================================
# REVENUE CONTRACT SCHEMAS
# ============================================================================

class RevenueContractBase(BaseModel):
    """Base schema for revenue contracts."""

    model_config = ConfigDict(str_strip_whitespace=True)

    rc_number: str = Field(min_length=1, max_length=50, description="Contract number")
    customer_number: str = Field(min_length=1, max_length=100, description="Customer number")
    customer_name: str = Field(min_length=1, max_length=255, description="Customer name")
    contract_date: date = Field(description="Contract date")
    contract_start_date: date = Field(description="Contract start date")
    contract_end_date: Optional[date] = Field(default=None, description="Contract end date")
    contract_value: Decimal = Field(ge=0, description="Contract value")
    currency_code: str = Field(
        min_length=3, max_length=3, default="USD", description="Currency code"
    )
    rc_grouping_template_id: Optional[UUID] = Field(
        default=None, description="RC grouping template ID"
    )
    notes: Optional[str] = Field(default=None, description="Notes")
    custom_fields: Optional[Dict[str, Any]] = Field(
        default=None, description="Custom fields"
    )


class RevenueContractCreate(RevenueContractBase):
    """Schema for creating a revenue contract."""

    lines: List[ContractLineCreate] = Field(
        min_length=1, description="Contract lines"
    )

    @field_validator("contract_end_date")
    @classmethod
    def validate_dates(cls, v: Optional[date], info) -> Optional[date]:
        if v and "contract_start_date" in info.data and v < info.data["contract_start_date"]:
            raise ValueError("contract_end_date must be >= contract_start_date")
        return v


class RevenueContractUpdate(BaseUpdateSchema):
    """Schema for updating a revenue contract."""

    customer_name: Optional[str] = Field(default=None, max_length=255)
    contract_end_date: Optional[date] = Field(default=None)
    contract_value: Optional[Decimal] = Field(default=None, ge=0)
    notes: Optional[str] = Field(default=None)
    hold_revenue: Optional[bool] = Field(default=None)
    hold_transfer: Optional[bool] = Field(default=None)


class RevenueContractResponse(RevenueContractBase, BaseResponseSchema):
    """Schema for revenue contract response."""

    tenant_id: UUID
    rc_status: ContractStatus
    booked_value: Decimal
    transaction_price: Decimal
    billing_amount: Decimal
    contra_ar_amount: Decimal
    billings_backlog: Decimal
    revenue_to_date: Decimal
    contract_asset: Decimal
    contract_liability: Decimal
    unreleased_revenue: Decimal
    future_scheduled_revenue: Decimal
    hold_revenue: bool
    hold_transfer: bool
    is_transferred: bool
    last_transferred_at: Optional[datetime]
    approval_status: ApprovalStatus
    functional_currency_code: str
    reporting_currency_code: str
    modification_count: int
    parent_rc_id: Optional[UUID]
    lines: List[ContractLineResponse] = []
    performance_obligations: List[PerformanceObligationResponse] = []


class RevenueContractListResponse(BaseModel):
    """Schema for revenue contract list response."""

    model_config = ConfigDict(from_attributes=True)

    id: UUID
    rc_number: str
    customer_number: str
    customer_name: str
    rc_status: ContractStatus
    contract_value: Decimal
    billing_amount: Decimal
    revenue_to_date: Decimal
    contract_asset: Decimal
    contract_liability: Decimal
    currency_code: str
    hold_revenue: bool
    approval_status: ApprovalStatus
    created_at: datetime


# ============================================================================
# REVENUE SCHEDULE SCHEMAS
# ============================================================================

class RevenueScheduleBase(BaseModel):
    """Base schema for revenue schedules."""

    model_config = ConfigDict(str_strip_whitespace=True)

    period_name: str = Field(description="Period name (e.g., '2024-01')")
    period_start_date: date = Field(description="Period start date")
    period_end_date: date = Field(description="Period end date")
    schedule_type: str = Field(default="ACTUAL", description="Schedule type")
    scheduled_amount: Decimal = Field(ge=0, description="Scheduled amount")
    currency_code: str = Field(default="USD", description="Currency code")


class RevenueScheduleResponse(RevenueScheduleBase, BaseResponseSchema):
    """Schema for revenue schedule response."""

    rc_id: UUID
    pob_id: UUID
    rc_line_id: Optional[UUID]
    released_amount: Decimal
    deferred_amount: Decimal
    billing_amount: Decimal
    contract_asset: Decimal
    contract_liability: Decimal
    cost_amount: Decimal
    commission_amount: Decimal
    functional_currency_code: str
    reporting_currency_code: str
    functional_amount: Decimal
    reporting_amount: Decimal
    is_released: bool
    released_at: Optional[datetime]
    released_by: Optional[UUID]


# ============================================================================
# WATERFALL SCHEMAS
# ============================================================================

class WaterfallPeriod(BaseModel):
    """Schema for a single period in the waterfall."""

    period_name: str
    period_start_date: date
    period_end_date: date
    opening_balance: Decimal
    new_contracts: Decimal
    modifications: Decimal
    recognized_in_period: Decimal
    billings_in_period: Decimal
    vc_adjustments: Decimal
    fx_adjustments: Decimal
    closing_balance: Decimal


class WaterfallResponse(BaseModel):
    """Schema for waterfall response."""

    rc_id: UUID
    currency: str
    level: str  # RC, POB, or LINE
    periods: List[WaterfallPeriod]
    total_recognized: Decimal
    total_deferred: Decimal
    total_unbilled: Decimal