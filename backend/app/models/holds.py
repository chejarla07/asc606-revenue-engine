"""
Holds, Approvals, and Actions models.
Tables: rc_holds, rc_approvals, rc_actions
"""

from datetime import datetime
from decimal import Decimal
from enum import Enum
from typing import Optional
from uuid import UUID

from sqlalchemy import Boolean, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index

from .base import TenantBase, GUID


# ============================================================================
# ENUMS
# ============================================================================

class HoldLevel(str, Enum):
    """Hold levels."""
    RC = "RC"
    POB = "POB"
    LINE = "LINE"


class HoldStatus(str, Enum):
    """Hold status."""
    ACTIVE = "ACTIVE"
    RELEASED = "RELEASED"
    OVERRIDDEN = "OVERRIDDEN"


class ApprovalStatus(str, Enum):
    """Approval status."""
    PENDING = "PENDING"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    ESCALATED = "ESCALATED"


class ApprovalType(str, Enum):
    """Approval types."""
    REVENUE_RELEASE = "REVENUE_RELEASE"
    MJE = "MJE"
    HOLD_RELEASE = "HOLD_RELEASE"


class ActionType(str, Enum):
    """RC action types."""
    DEFER = "DEFER"
    RELEASE = "RELEASE"
    REALLOCATE = "REALLOCATE"
    MODIFY = "MODIFY"
    CANCEL = "CANCEL"
    LINK = "LINK"
    DELINK = "DELINK"
    HOLD = "HOLD"
    UNHOLD = "UNHOLD"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    TRANSFER = "TRANSFER"
    CATCH_UP = "CATCH_UP"


class ActionByType(str, Enum):
    """Action by type."""
    SYSTEM = "SYSTEM"
    USER = "USER"


# ============================================================================
# HOLDS TABLE
# ============================================================================

class RCHold(TenantBase):
    """
    Revenue Contract Holds.
    Tracks holds applied to RCs, POBs, or Lines.
    Equivalent to Zuora REVENUECONTRACTHOLDS.
    """
    __tablename__ = "rc_holds"
    __table_args__ = (
        Index("ix_holds_contract", "rc_id", "tenant_id"),
        Index("ix_holds_pob", "pob_id", "tenant_id"),
        Index("ix_holds_line", "rc_line_id", "tenant_id"),
        Index("ix_holds_status", "hold_status", "tenant_id"),
    )

    # Hold level and reference
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )
    pob_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Performance obligation ID (if POB-level hold)",
    )
    rc_line_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Revenue contract line ID (if Line-level hold)",
    )

    # Hold level
    hold_level: Mapped[HoldLevel] = mapped_column(
        SAEnum(HoldLevel),
        nullable=False,
        doc="Hold level (RC/POB/LINE)",
    )

    # Hold definition reference
    hold_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_holds.id"),
        nullable=False,
        doc="Revenue hold definition ID",
    )

    # Hold status
    hold_status: Mapped[HoldStatus] = mapped_column(
        SAEnum(HoldStatus),
        default=HoldStatus.ACTIVE,
        nullable=False,
        doc="Hold status",
    )

    # Applied
    applied_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        doc="When hold was applied",
    )
    applied_by: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        doc="User who applied hold",
    )

    # Released
    released_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="When hold was released",
    )
    released_by: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User who released hold",
    )

    # Release reason
    release_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Reason for releasing hold",
    )

    # Auto-released flag
    auto_released: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether hold was auto-released",
    )


# ============================================================================
# APPROVALS TABLE
# ============================================================================

class RCApproval(TenantBase):
    """
    Revenue Contract Approvals.
    Tracks approval workflow for RCs and Journal Entries.
    Equivalent to Zuora REVENUECONTRACTAPPROVALS.
    """
    __tablename__ = "rc_approvals"
    __table_args__ = (
        Index("ix_approvals_contract", "rc_id", "tenant_id"),
        Index("ix_approvals_je", "je_id", "tenant_id"),
        Index("ix_approvals_status", "approval_status", "tenant_id"),
    )

    # References
    rc_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=True,
        doc="Revenue contract ID",
    )
    je_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Journal entry ID",
    )

    # Approval rule reference
    approval_rule_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Approval rule ID",
    )

    # Approval type
    approval_type: Mapped[ApprovalType] = mapped_column(
        SAEnum(ApprovalType),
        nullable=False,
        doc="Approval type",
    )

    # Multi-level approval
    approval_level: Mapped[int] = mapped_column(
        Integer,
        default=1,
        doc="Current approval level",
    )

    # Approver
    approver_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Approver user ID",
    )

    # Approval status
    approval_status: Mapped[ApprovalStatus] = mapped_column(
        SAEnum(ApprovalStatus),
        default=ApprovalStatus.PENDING,
        nullable=False,
        doc="Approval status",
    )

    # Submitted
    submitted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="When submitted for approval",
    )

    # Actioned
    actioned_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="When actioned",
    )

    # Comments
    comments: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Approval comments",
    )

    # Rejection
    rejection_reason: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Rejection reason if rejected",
    )


# ============================================================================
# ACTIONS TABLE
# ============================================================================

class RCAction(TenantBase):
    """
    Revenue Contract Actions.
    Full audit trail of every action on RCs/POBs/Lines.
    Equivalent to Zuora REVENUECONTRACTACTIONS.
    """
    __tablename__ = "rc_actions"
    __table_args__ = (
        Index("ix_actions_contract", "rc_id", "tenant_id"),
        Index("ix_actions_pob", "pob_id", "tenant_id"),
        Index("ix_actions_type", "action_type", "tenant_id"),
        Index("ix_actions_date", "action_date", "tenant_id"),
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
    rc_line_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Revenue contract line ID",
    )

    # Action details
    action_type: Mapped[ActionType] = mapped_column(
        SAEnum(ActionType),
        nullable=False,
        doc="Action type",
    )

    # Action by
    action_by_type: Mapped[ActionByType] = mapped_column(
        SAEnum(ActionByType),
        default=ActionByType.USER,
        nullable=False,
        doc="Action by type (SYSTEM/USER)",
    )
    action_by: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        doc="User or system ID",
    )

    # Action timestamp
    action_date: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        doc="Action timestamp",
    )

    # Period
    period_name: Mapped[Optional[str]] = mapped_column(
        String(20),
        nullable=True,
        doc="Accounting period name",
    )

    # Amounts
    amount_before: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Amount before action",
    )
    amount_after: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Amount after action",
    )

    # Reason
    reason_code: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Reason code for action",
    )
    notes: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Action notes",
    )