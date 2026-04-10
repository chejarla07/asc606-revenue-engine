"""
Reporting models.
Tables: rc_netting_status, rc_rollforward_details
"""

from datetime import date
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import Date, Enum as SAEnum, ForeignKey, String
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index

from .base import TenantBase, MonetaryFields, GUID


# ============================================================================
# ENUMS
# ============================================================================

class NetPosition(str, Enum):
    """Net position for contract asset/liability."""
    ASSET = "ASSET"
    LIABILITY = "LIABILITY"
    ZERO = "ZERO"


# ============================================================================
# RC NETTING STATUS
# ============================================================================

class RCNettingStatus(TenantBase):
    """
    Revenue Contract Netting Status.
    Tracks net position of contract asset/liability.
    Equivalent to Zuora REVENUECONTRACTNETTINGSTATUS.
    """
    __tablename__ = "rc_netting_status"
    __table_args__ = (
        Index("ix_netting_contract", "rc_id", "tenant_id"),
        Index("ix_netting_pob", "pob_id", "tenant_id"),
        Index("ix_netting_period", "period_name", "tenant_id"),
    )

    # References
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )
    pob_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Performance obligation ID",
    )

    # Period
    period_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Accounting period name",
    )

    # Net position
    net_position: Mapped[NetPosition] = mapped_column(
        SAEnum(NetPosition),
        nullable=False,
        doc="Net position (ASSET/LIABILITY/ZERO)",
    )

    # Amounts
    contract_asset: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract asset amount"
    )
    contract_liability: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Contract liability amount"
    )
    netting_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Net amount (asset - liability)"
    )


# ============================================================================
# RC ROLLFORWARD DETAILS
# ============================================================================

class RCRollforwardDetail(TenantBase):
    """
    Revenue Contract Rollforward Details.
    Period-by-period rollforward of contract balances.
    Equivalent to Zuora RCROLLFORWARDDETAILS.
    """
    __tablename__ = "rc_rollforward_details"
    __table_args__ = (
        Index("ix_rollforward_contract", "rc_id", "tenant_id"),
        Index("ix_rollforward_pob", "pob_id", "tenant_id"),
        Index("ix_rollforward_period", "period_name", "tenant_id"),
    )

    # References
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )
    pob_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Performance obligation ID",
    )

    # Period
    period_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Accounting period name",
    )

    # Rollforward amounts
    opening_balance: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Opening balance"
    )
    new_contracts: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="New contracts added"
    )
    modifications: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Modifications impact"
    )
    recognized_in_period: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Revenue recognized in period"
    )
    billings_in_period: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Billings in period"
    )
    vc_adjustments: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Variable consideration adjustments"
    )
    fx_adjustments: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Foreign exchange adjustments"
    )
    closing_balance: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Closing balance"
    )