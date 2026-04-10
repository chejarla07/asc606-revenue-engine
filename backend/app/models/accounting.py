"""
Accounting models.
Tables: journal_entries, journal_entry_lines, accounting_segments, billing_dimensions
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, ForeignKey, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import Index

from .base import TenantBase, MonetaryFields, GUID


# ============================================================================
# ENUMS
# ============================================================================

class JEType(str, Enum):
    """Journal entry types."""
    SYSTEM = "SYSTEM"
    MANUAL = "MANUAL"
    REVERSAL = "REVERSAL"
    ADJUSTMENT = "ADJUSTMENT"


class JEStatus(str, Enum):
    """Journal entry status."""
    DRAFT = "DRAFT"
    PENDING_APPROVAL = "PENDING_APPROVAL"
    APPROVED = "APPROVED"
    TRANSFERRED = "TRANSFERRED"
    ERROR = "ERROR"
    REVERSED = "REVERSED"


class DebitCredit(str, Enum):
    """Debit/Credit indicator."""
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class BillingDocumentType(str, Enum):
    """Billing document types."""
    INV = "INV"  # Invoice
    CM = "CM"  # Credit Memo
    CM_R = "CM_R"  # Credit Memo - Return
    CM_C = "CM_C"  # Credit Memo - Cancellation
    CM_RO = "CM_RO"  # Credit Memo - Rollover
    RORD = "RORD"  # Replacement Order


class PaymentStatus(str, Enum):
    """Payment status."""
    PENDING = "PENDING"
    PAID = "PAID"
    PARTIAL = "PARTIAL"
    CANCELLED = "CANCELLED"


class SegmentType(str, Enum):
    """Accounting segment types."""
    DEFERRAL = "DEFERRAL"
    RELEASE = "RELEASE"


# ============================================================================
# JOURNAL ENTRY TABLES
# ============================================================================

class JournalEntry(TenantBase):
    """
    Journal Entry.
    Double-entry accounting records for GL transfer.
    Equivalent to Zuora REVENUECONTRACTACCOUNTINGENTRIES.
    """
    __tablename__ = "journal_entries"
    __table_args__ = (
        Index("ix_je_number", "je_number", "tenant_id", unique=True),
        Index("ix_je_contract", "rc_id", "tenant_id"),
        Index("ix_je_period", "period_name", "tenant_id"),
        Index("ix_je_status", "je_status", "tenant_id"),
        Index("ix_je_transferred", "is_transferred", "tenant_id"),
    )

    # Entry identification
    je_number: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Unique journal entry number",
    )
    je_type: Mapped[JEType] = mapped_column(
        SAEnum(JEType),
        default=JEType.SYSTEM,
        nullable=False,
        doc="Journal entry type",
    )

    # Contract reference
    rc_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="SET NULL"),
        nullable=True,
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
    je_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Journal entry date",
    )

    # Status
    je_status: Mapped[JEStatus] = mapped_column(
        SAEnum(JEStatus),
        default=JEStatus.DRAFT,
        nullable=False,
        doc="Journal entry status",
    )

    # Transfer tracking
    is_transferred: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether transferred to GL",
    )
    transferred_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="GL transfer timestamp",
    )
    gl_batch_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="GL batch ID from transfer",
    )

    # Source system
    source_system: Mapped[str] = mapped_column(
        String(50),
        default="INTERNAL",
        doc="Source system",
    )

    # Description
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Journal entry description",
    )

    # Currency
    functional_currency: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Functional currency",
    )
    reporting_currency: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Reporting currency",
    )

    # Totals (must balance)
    total_debit: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Total debit amount"
    )
    total_credit: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Total credit amount"
    )

    # Reversal tracking
    reversal_je_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Reversal journal entry ID",
    )

    # Additional metadata
    extra_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Additional metadata",
    )

    # Relationships
    lines: Mapped[list["JournalEntryLine"]] = relationship(
        back_populates="journal_entry",
        cascade="all, delete-orphan",
    )


class JournalEntryLine(TenantBase):
    """
    Journal Entry Line.
    Individual debit/credit lines within a journal entry.
    """
    __tablename__ = "journal_entry_lines"
    __table_args__ = (
        Index("ix_jel_je", "je_id", "tenant_id"),
        Index("ix_jel_accounting_type", "accounting_type_id", "tenant_id"),
    )

    # Journal entry reference
    je_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("journal_entries.id", ondelete="CASCADE"),
        nullable=False,
        doc="Journal entry ID",
    )

    # Line details
    line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Line sequence number",
    )

    # Accounting type
    accounting_type_id: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        doc="Accounting type ID",
    )

    # Debit/Credit
    debit_credit: Mapped[DebitCredit] = mapped_column(
        SAEnum(DebitCredit),
        nullable=False,
        doc="Debit or Credit",
    )

    # Amounts (three currencies)
    transactional_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Amount in transaction currency"
    )
    functional_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Amount in functional currency"
    )
    reporting_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Amount in reporting currency"
    )

    # Account segments
    account_segment_1: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Account segment 1 (Company)",
    )
    account_segment_2: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Account segment 2 (Department)",
    )
    account_segment_3: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Account segment 3 (Account)",
    )
    account_segment_4: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Account segment 4 (Project)",
    )
    account_segment_5: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Account segment 5 (Location)",
    )
    account_segment_6: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Account segment 6 (Intercompany)",
    )

    # Additional dimensions
    cost_center: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Cost center",
    )
    project_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Project number",
    )
    intercompany_segment: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Intercompany segment",
    )

    # Description
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Line description",
    )

    # Relationship
    journal_entry: Mapped["JournalEntry"] = relationship(back_populates="lines")


class AccountingSegment(TenantBase):
    """
    Accounting Segments.
    Stores deferral and release account segments for RCs.
    Equivalent to Zuora REVENUECONTRACTACCOUNTINGSEGMENTS.
    """
    __tablename__ = "accounting_segments"
    __table_args__ = (
        Index("ix_seg_contract", "rc_id", "tenant_id"),
        Index("ix_seg_je", "je_id", "tenant_id"),
    )

    # Contract reference
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )
    je_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Journal entry ID",
    )

    # Segment type
    segment_type: Mapped[SegmentType] = mapped_column(
        SAEnum(SegmentType),
        nullable=False,
        doc="Segment type (DEFERRAL/RELEASE)",
    )

    # Account segments
    segment_1: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Segment 1",
    )
    segment_2: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Segment 2",
    )
    segment_3: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Segment 3",
    )
    segment_4: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Segment 4",
    )
    segment_5: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Segment 5",
    )
    segment_6: Mapped[Optional[str]] = mapped_column(
        String(50),
        nullable=True,
        doc="Segment 6",
    )

    # Amounts
    deferral_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Deferral amount"
    )
    release_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Release amount"
    )

    # Period
    period_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Accounting period name",
    )


class BillingDimension(TenantBase):
    """
    Billing Dimensions.
    Billing reconciliation data for RCs.
    Equivalent to Zuora REVENUECONTRACTBILLSDIMENSIONS.
    """
    __tablename__ = "billing_dimensions"
    __table_args__ = (
        Index("ix_billing_contract", "rc_id", "tenant_id"),
        Index("ix_billing_line", "rc_line_id", "tenant_id"),
        Index("ix_billing_invoice", "invoice_number", "tenant_id"),
    )

    # Contract references
    rc_id: Mapped[UUID] = mapped_column(
        GUID,
        ForeignKey("revenue_contracts.id", ondelete="CASCADE"),
        nullable=False,
        doc="Revenue contract ID",
    )
    rc_line_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Revenue contract line ID",
    )

    # Billing transaction
    billing_transaction_id: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Billing transaction ID",
    )
    billing_document_type: Mapped[BillingDocumentType] = mapped_column(
        SAEnum(BillingDocumentType),
        nullable=False,
        doc="Billing document type",
    )

    # Invoice details
    invoice_number: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Invoice number",
    )
    invoice_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Invoice date",
    )
    invoice_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Invoice total amount"
    )

    # Billing period
    billing_period_start: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Billing period start",
    )
    billing_period_end: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Billing period end",
    )

    # Revenue amounts
    billing_extended_selling_price: Mapped[Decimal] = MonetaryFields.monetary_column(
        doc="Extended selling price billed"
    )
    billing_deferred_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Deferred amount billed"
    )
    billing_recognized_amount: Mapped[Decimal] = MonetaryFields.monetary_column(
        default=Decimal("0"),
        doc="Recognized amount billed"
    )

    # Payment
    payment_status: Mapped[PaymentStatus] = mapped_column(
        SAEnum(PaymentStatus),
        default=PaymentStatus.PENDING,
        nullable=False,
        doc="Payment status",
    )
    payment_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="Payment date",
    )