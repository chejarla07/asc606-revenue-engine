"""
Cost amortization models (ASC 340).
Tables: cost_templates, cost_schedules
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index

from .base import TenantBase, MonetaryFields, GUID


# ============================================================================
# ENUMS
# ============================================================================

class CostType(str, Enum):
    """Cost types for amortization."""
    INCREMENTAL_OBTAINING = "INCREMENTAL_OBTAINING"
    FULFILLMENT = "FULFILLMENT"


class AmortizationMethod(str, Enum):
    """Amortization methods."""
    PRO_RATA = "PRO_RATA"
    REMAINING_TERM = "REMAINING_TERM"
    STRAIGHT_LINE = "STRAIGHT_LINE"


class AmortizationBasis(str, Enum):
    """Amortization basis."""
    CONTRACT_TERM = "CONTRACT_TERM"
    EXPECTED_CUSTOMER_LIFE = "EXPECTED_CUSTOMER_LIFE"


# ============================================================================
# COST TEMPLATES
# ============================================================================

class CostTemplate(TenantBase):
    """
    Cost Templates.
    Defines amortization rules for contract costs (ASC 340-40).
    """
    __tablename__ = "cost_templates"
    __table_args__ = (
        Index("ix_cost_templates_tenant_active", "tenant_id", "is_active"),
    )

    template_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Template name",
    )

    cost_type: Mapped[CostType] = mapped_column(
        SAEnum(CostType),
        nullable=False,
        doc="Cost type (Incremental Obtaining/Fulfillment)",
    )

    amortization_method: Mapped[AmortizationMethod] = mapped_column(
        SAEnum(AmortizationMethod),
        default=AmortizationMethod.PRO_RATA,
        doc="Amortization method",
    )

    amortization_basis: Mapped[AmortizationBasis] = mapped_column(
        SAEnum(AmortizationBasis),
        default=AmortizationBasis.CONTRACT_TERM,
        doc="Amortization basis",
    )

    percent_formula: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Percentage formula (e.g., 0.05 for 5%)",
    )

    impairment_test_required: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether impairment test is required",
    )

    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether template is active",
    )

    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Template description",
    )


# ============================================================================
# COST SCHEDULES
# ============================================================================

class CostSchedule(TenantBase):
    """
    Cost Schedules.
    Tracks amortization of capitalized contract costs.
    """
    __tablename__ = "cost_schedules"
    __table_args__ = (
        Index("ix_cost_schedule_contract", "rc_id", "tenant_id"),
        Index("ix_cost_schedule_pob", "pob_id", "tenant_id"),
        Index("ix_cost_schedule_period", "period_name", "tenant_id"),
    )

    # References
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
    cost_template_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("cost_templates.id"),
        nullable=False,
        doc="Cost template ID",
    )

    # Cost type
    cost_type: Mapped[CostType] = mapped_column(
        SAEnum(CostType),
        nullable=False,
        doc="Cost type",
    )

    # Amounts
    original_cost_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Original capitalized cost"
    )
    unamortized_cost: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Unamortized cost balance"
    )
    accumulated_amortization: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Accumulated amortization"
    )

    # Period amortization
    period_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Accounting period name",
    )
    period_amortization: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Amortization for this period"
    )

    # Impairment
    impairment_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Impairment amount"
    )

    # Dates
    cost_start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Cost start date",
    )
    cost_end_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="Cost end date",
    )