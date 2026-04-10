"""
Revenue Contract models.
Tables: revenue_contracts, revenue_contract_lines, performance_obligations,
        revenue_schedules, revenue_schedule_lines
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, ForeignKey, Integer, Numeric, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import Index

from .base import TenantBase, MonetaryFields, GUID


# ============================================================================
# ENUMS
# ============================================================================

class RCStatus(str, Enum):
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


class RecognitionBasis(str, Enum):
    """Recognition basis."""
    OVER_TIME = "OVER_TIME"
    POINT_IN_TIME = "POINT_IN_TIME"


class ScheduleType(str, Enum):
    """Schedule type."""
    ACTUAL = "ACTUAL"
    FORECAST = "FORECAST"


class ScheduleLineStatus(str, Enum):
    """Schedule line status."""
    PENDING = "PENDING"
    RELEASED = "RELEASED"
    DEFERRED = "DEFERRED"
    ON_HOLD = "ON_HOLD"


class ApprovalStatus(str, Enum):
    """Approval status."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    NOT_REQUIRED = "NOT_REQUIRED"


# ============================================================================
# REVENUE CONTRACT TABLES
# ============================================================================

class RevenueContract(TenantBase):
    """
    Revenue Contract (RC).
    Equivalent to Zuora REVENUECONTRACT.
    Groups related performance obligations for revenue recognition.
    """
    __tablename__ = "revenue_contracts"
    __table_args__ = (
        Index("ix_rc_number", "rc_number", "tenant_id", unique=True),
        Index("ix_rc_customer", "customer_number", "tenant_id"),
        Index("ix_rc_status", "rc_status", "tenant_id"),
        Index("ix_rc_dates", "contract_start_date", "contract_end_date"),
        Index("ix_rc_grouping", "rc_grouping_template_id", "tenant_id"),
    )

    # Contract identification
    rc_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Unique contract number",
    )
    rc_status: Mapped[RCStatus] = mapped_column(
        SAEnum(RCStatus),
        default=RCStatus.DRAFT,
        nullable=False,
        doc="Contract status",
    )
    rc_grouping_template_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="RC grouping template used",
    )

    # Customer information
    customer_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Customer number",
    )
    customer_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Customer name",
    )

    # Contract dates
    contract_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Contract date",
    )
    contract_start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Contract start date",
    )
    contract_end_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="Contract end date",
    )

    # Contract values
    contract_value: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Total contract value"
    )
    booked_value: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Booked value"
    )
    transaction_price: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Transaction price after VC adjustment"
    )
    billing_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Total billing amount"
    )

    # Balance sheet amounts
    contra_ar_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contra AR amount"
    )
    billings_backlog: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Billings backlog"
    )
    revenue_to_date: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Revenue recognized to date"
    )
    contract_asset: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract asset (unbilled revenue)"
    )
    contract_liability: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract liability (deferred revenue)"
    )
    unreleased_revenue: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Unreleased revenue on hold"
    )
    future_scheduled_revenue: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Future scheduled revenue"
    )

    # Hold and transfer flags
    hold_revenue: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether revenue is on hold",
    )
    hold_transfer: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether GL transfer is on hold",
    )
    is_transferred: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether contract has been transferred to GL",
    )
    last_transferred_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Last GL transfer timestamp",
    )

    # Approval
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus),
        default=ApprovalStatus.NOT_REQUIRED,
        nullable=False,
        doc="Approval status",
    )

    # Currency
    currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Transaction currency",
    )
    functional_currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Functional currency",
    )
    reporting_currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Reporting currency",
    )

    # Modification tracking
    modification_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        doc="Number of modifications",
    )
    parent_rc_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Parent RC ID if this is a modification",
    )

    # Additional fields
    notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Additional notes",
    )
    custom_fields: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Custom fields",
    )

    # Relationships
    lines: Mapped[list["RevenueContractLine"]] = relationship(
        back_populates="contract",
        cascade="all, delete-orphan",
    )
    performance_obligations: Mapped[list["PerformanceObligation"]] = relationship(
        back_populates="contract",
        cascade="all, delete-orphan",
    )


class RevenueContractLine(TenantBase):
    """
    Revenue Contract Line.
    Links transaction lines to performance obligations.
    Contains allocation and recognition details.
    """
    __tablename__ = "revenue_contract_lines"
    __table_args__ = (
        Index("ix_rc_line_contract", "rc_id", "tenant_id"),
        Index("ix_rc_line_pob", "pob_id", "tenant_id"),
        Index("ix_rc_line_txn", "transaction_line_id", "tenant_id"),
    )

    # Contract reference
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )

    # Transaction line reference
    transaction_line_id: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        doc="Source transaction line ID",
    )

    # POB reference
    pob_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Performance obligation ID",
    )
    pob_template_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="POB template ID",
    )

    # Line details
    line_sequence: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Line sequence number",
    )

    # Allocation amounts
    extended_selling_price: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Extended selling price"
    )
    extended_allocatable_price: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Allocatable price after exclusions"
    )
    allocated_price: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Allocated price after allocation"
    )

    # Carve adjustment
    carve_adjustment: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Carve-in/carve-out adjustment"
    )
    carve_adjustment_pct: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(10, 6),
        nullable=True,
        doc="Carve adjustment percentage",
    )

    # SSP
    ssp_value: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="SSP value (midpoint)"
    )
    ssp_method: Mapped[str] = mapped_column(
        String(50),
        default="MANUAL",
        doc="SSP derivation method",
    )

    # Revenue amounts
    unreleased_revenue: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Unreleased revenue"
    )
    released_revenue: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Released revenue"
    )
    impairment_retrieve_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Impairment retrieve amount"
    )

    # Variable consideration
    vc_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Variable consideration amount"
    )

    # Recognition
    revenue_start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Revenue start date",
    )
    revenue_end_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="Revenue end date",
    )
    recognition_method: Mapped[RecognitionMethod] = mapped_column(
        SAEnum(RecognitionMethod),
        default=RecognitionMethod.STRAIGHT_LINE,
        doc="Recognition method",
    )

    # Hold
    hold_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Hold name if on hold",
    )

    # Line status
    line_status: Mapped[str] = mapped_column(
        String(20),
        default="ACTIVE",
        doc="Line status",
    )

    # Relationship
    contract: Mapped["RevenueContract"] = relationship(back_populates="lines")


class PerformanceObligation(TenantBase):
    """
    Performance Obligation (POB).
    A distinct good or service within a contract.
    """
    __tablename__ = "performance_obligations"
    __table_args__ = (
        Index("ix_pob_contract", "rc_id", "tenant_id"),
        Index("ix_pob_number", "pob_number", "tenant_id"),
        Index("ix_pob_status", "pob_status", "tenant_id"),
    )

    # Contract reference
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )

    # POB identification
    pob_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="POB number",
    )
    pob_template_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="POB template ID",
    )
    pob_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="POB name",
    )
    pob_type: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="POB type",
    )

    # Status
    pob_status: Mapped[POBStatus] = mapped_column(
        SAEnum(POBStatus),
        default=POBStatus.PENDING,
        nullable=False,
        doc="POB status",
    )

    # Recognition
    recognition_method: Mapped[RecognitionMethod] = mapped_column(
        SAEnum(RecognitionMethod),
        nullable=False,
        doc="Recognition method",
    )
    recognition_basis: Mapped[RecognitionBasis] = mapped_column(
        SAEnum(RecognitionBasis),
        default=RecognitionBasis.OVER_TIME,
        doc="Recognition basis",
    )

    # Term dates
    start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="POB start date",
    )
    end_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="POB end date",
    )

    # Amounts
    total_allocated_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Total allocated amount"
    )
    released_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Released amount"
    )
    unreleased_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Unreleased amount"
    )
    contract_asset: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract asset"
    )
    contract_liability: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract liability"
    )

    # Hold
    hold_name: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Hold name if on hold",
    )

    # Approval
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus),
        default=ApprovalStatus.NOT_REQUIRED,
        nullable=False,
        doc="Approval status",
    )

    # Satisfaction
    is_satisfied: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether POB is fully satisfied",
    )
    satisfaction_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="Date when POB was satisfied",
    )

    # Variable consideration
    vc_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Variable consideration amount"
    )

    # Second-level allocation
    second_level_allocation_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether second-level allocation is enabled",
    )

    # Relationship
    contract: Mapped["RevenueContract"] = relationship(back_populates="performance_obligations")


class RevenueSchedule(TenantBase):
    """
    Revenue Schedule.
    Period-by-period recognition schedule for a POB.
    Partitioned by period_name for performance.
    """
    __tablename__ = "revenue_schedules"
    __table_args__ = (
        Index("ix_schedule_contract", "rc_id", "tenant_id"),
        Index("ix_schedule_pob", "pob_id", "tenant_id"),
        Index("ix_schedule_period", "period_name", "tenant_id"),
        Index("ix_schedule_type", "schedule_type", "tenant_id"),
    )

    # Contract and POB references
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )
    pob_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("performance_obligations.id", ondelete="CASCADE"),
        nullable=False,
        doc="Performance obligation ID",
    )
    rc_line_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Revenue contract line ID",
    )

    # Period
    period_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Period name (e.g., '2024-01')",
    )
    period_start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Period start date",
    )
    period_end_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Period end date",
    )

    # Schedule type
    schedule_type: Mapped[ScheduleType] = mapped_column(
        SAEnum(ScheduleType),
        default=ScheduleType.ACTUAL,
        nullable=False,
        doc="Schedule type (ACTUAL/FORECAST)",
    )

    # Amounts (transactional currency)
    scheduled_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Scheduled amount for this period"
    )
    released_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Released amount"
    )
    deferred_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Deferred amount"
    )
    billing_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Billing amount for this period"
    )

    # Balance sheet amounts
    contract_asset: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract asset"
    )
    contract_liability: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract liability"
    )

    # Cost and commission
    cost_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Cost amount"
    )
    commission_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Commission amount"
    )

    # Currency
    currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Transaction currency",
    )
    functional_currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Functional currency",
    )
    reporting_currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Reporting currency",
    )

    # FX rates
    fx_rate_spot: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 10),
        nullable=True,
        doc="Spot FX rate",
    )
    fx_rate_avg: Mapped[Optional[Decimal]] = mapped_column(
        Numeric(18, 10),
        nullable=True,
        doc="Average FX rate",
    )

    # Converted amounts
    functional_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Amount in functional currency"
    )
    reporting_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Amount in reporting currency"
    )

    # Release status
    is_released: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether schedule is released",
    )
    released_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Release timestamp",
    )
    released_by: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User who released",
    )


class RevenueScheduleLine(TenantBase):
    """
    Revenue Schedule Line.
    Individual line within a schedule for detailed tracking.
    """
    __tablename__ = "revenue_schedule_lines"
    __table_args__ = (
        Index("ix_schedule_line_schedule", "schedule_id", "tenant_id"),
        Index("ix_schedule_line_status", "status", "tenant_id"),
    )

    # Schedule reference
    schedule_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_schedules.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue schedule ID",
    )

    # Line details
    line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Line sequence number",
    )
    recognition_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Recognition date",
    )

    # Amounts
    amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Amount for this line"
    )
    recognized_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Recognized amount"
    )

    # Status
    status: Mapped[ScheduleLineStatus] = mapped_column(
        SAEnum(ScheduleLineStatus),
        default=ScheduleLineStatus.PENDING,
        nullable=False,
        doc="Line status",
    )

    # Journal entry reference
    journal_entry_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Associated journal entry ID",
    )

    # Recognition tracking
    recognized_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Recognition timestamp",
    )