"""
Transaction staging models.
Tables: staging_transactions, transaction_lines
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index

from .base import TenantBase, GUID


# ============================================================================
# ENUMS
# ============================================================================

class SourceSystem(str, Enum):
    """Source systems for transactions."""
    ORACLE = "ORACLE"
    SAP = "SAP"
    WORKDAY = "WORKDAY"
    ZUORA = "ZUORA"
    SF_CPQ = "SF_CPQ"
    SF_RCA = "SF_RCA"
    STRIPE = "STRIPE"
    BILLING_PLATFORM = "BILLING_PLATFORM"
    ZONE = "ZONE"
    INFOR = "INFOR"
    MANUAL = "MANUAL"


class DocumentType(str, Enum):
    """Document types for transactions."""
    SO = "SO"  # Sales Order
    INV = "INV"  # Invoice
    CM = "CM"  # Credit Memo
    CM_R = "CM_R"  # Credit Memo - Return
    CM_C = "CM_C"  # Credit Memo - Cancellation
    CM_RO = "CM_RO"  # Credit Memo - Rollover
    RORD = "RORD"  # Replacement Order
    SUBSCRIPTION = "SUBSCRIPTION"
    USAGE = "USAGE"


class ValidationStatus(str, Enum):
    """Validation status for staging transactions."""
    PENDING = "PENDING"
    VALID = "VALID"
    ERROR = "ERROR"
    DUPLICATE = "DUPLICATE"


class LineStatus(str, Enum):
    """Status of transaction lines."""
    PENDING = "PENDING"
    ACTIVE = "ACTIVE"
    CANCELLED = "CANCELLED"
    SUPERSEDED = "SUPERSEDED"


class AmendmentType(str, Enum):
    """Amendment types."""
    NEW = "NEW"
    UPGRADE = "UPGRADE"
    DOWNGRADE = "DOWNGRADE"
    EXTENSION = "EXTENSION"
    RENEWAL = "RENEWAL"
    CANCELLATION = "CANCELLATION"


# ============================================================================
# TRANSACTION TABLES
# ============================================================================

class StagingTransaction(TenantBase):
    """
    Staging table for incoming transactions from source systems.
    Raw data is validated and normalized before processing.
    """
    __tablename__ = "staging_transactions"
    __table_args__ = (
        Index("ix_staging_source_system", "source_system", "tenant_id"),
        Index("ix_staging_validation", "validation_status", "tenant_id"),
        Index("ix_staging_processed", "processed_at", "tenant_id"),
    )

    source_system: Mapped[SourceSystem] = mapped_column(
        SAEnum(SourceSystem),
        nullable=False,
        doc="Source system identifier",
    )
    source_transaction_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Transaction ID in source system",
    )
    source_document_type: Mapped[DocumentType] = mapped_column(
        SAEnum(DocumentType),
        nullable=False,
        doc="Document type in source system",
    )
    raw_payload: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        doc="Raw JSON payload from source system",
    )
    validation_status: Mapped[ValidationStatus] = mapped_column(
        SAEnum(ValidationStatus),
        default=ValidationStatus.PENDING,
        nullable=False,
        doc="Validation status",
    )
    validation_errors: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Validation errors if any",
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when processed",
    )
    # Additional tracking fields
    batch_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Batch ID for grouping transactions",
    )
    retry_count: Mapped[int] = mapped_column(
        Integer,
        default=0,
        doc="Number of retry attempts",
    )
    error_message: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Error message if validation failed",
    )


class TransactionLine(TenantBase):
    """
    Normalized transaction lines.
    Derived from staging_transactions after validation.
    This is the canonical contract line for processing.
    """
    __tablename__ = "transaction_lines"
    __table_args__ = (
        Index("ix_txn_lines_source", "source_system", "source_transaction_id", "tenant_id"),
        Index("ix_txn_lines_customer", "customer_number", "tenant_id"),
        Index("ix_txn_lines_grouping", "rc_grouping_key", "tenant_id"),
        Index("ix_txn_lines_status", "line_status", "tenant_id"),
        Index("ix_txn_lines_dates", "revenue_start_date", "revenue_end_date"),
    )

    # Source identification
    source_system: Mapped[SourceSystem] = mapped_column(
        SAEnum(SourceSystem),
        nullable=False,
        doc="Source system identifier",
    )
    source_transaction_id: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Transaction ID in source system",
    )
    source_line_number: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Line number in source transaction",
    )

    # Document references
    document_type: Mapped[DocumentType] = mapped_column(
        SAEnum(DocumentType),
        nullable=False,
        doc="Document type",
    )
    sales_order_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Sales order number",
    )
    sales_order_line_number: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Sales order line number",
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
    bill_to_country: Mapped[Optional[str]] = mapped_column(
        String(3),
        nullable=True,
        doc="Bill-to country code",
    )

    # Product/Item information
    item_number: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Item number/SKU",
    )
    item_description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Item description",
    )
    product_category: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Product category",
    )
    product_family: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Product family",
    )

    # Business unit information
    business_unit: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Business unit",
    )
    project_number: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Project number",
    )
    cost_center: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Cost center",
    )

    # Date information
    transaction_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Transaction date",
    )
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

    # Amounts
    quantity: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Quantity",
    )
    unit_selling_price: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Unit selling price",
    )
    extended_selling_price: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Extended selling price (quantity * unit price)",
    )
    list_price: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="List price",
    )
    discount_amount: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Discount amount",
    )
    discount_percentage: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Discount percentage",
    )

    # Currency and FX
    currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Transaction currency code",
    )
    functional_currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Functional currency code",
    )
    fx_rate: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="FX rate to functional currency",
    )
    functional_amount: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Amount in functional currency",
    )

    # Contract value
    contract_value_committed: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Total contract value committed",
    )

    # Amendment tracking
    is_amendment: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is an amendment",
    )
    amendment_type: Mapped[Optional[AmendmentType]] = mapped_column(
        SAEnum(AmendmentType),
        nullable=True,
        doc="Type of amendment",
    )
    original_line_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Original line ID if amendment",
    )

    # RC grouping
    rc_grouping_key: Mapped[Optional[str]] = mapped_column(
        String(255),
        nullable=True,
        doc="RC grouping key (SHA256 of grouping fields)",
    )

    # Line status
    line_status: Mapped[LineStatus] = mapped_column(
        SAEnum(LineStatus),
        default=LineStatus.PENDING,
        nullable=False,
        doc="Line status",
    )

    # Processing tracking
    staging_transaction_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Reference to staging transaction",
    )
    processed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when line was processed",
    )

    # Additional metadata
    custom_fields: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Custom fields from source system",
    )