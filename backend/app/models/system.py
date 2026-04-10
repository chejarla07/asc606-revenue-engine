"""
System configuration models.
Tables: accounting_calendar, currencies, fx_rates, organizations, users,
        user_roles_permissions, accounting_types, books
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column, relationship
from sqlalchemy.schema import UniqueConstraint, Index

from .base import Base, NonTenantBase, TenantBase, GUID

from .base import Base, NonTenantBase, TenantBase


# ============================================================================
# ENUMS
# ============================================================================

class PeriodStatus(str, Enum):
    """Accounting period status."""
    FUTURE = "FUTURE"
    OPEN = "OPEN"
    CLOSED = "CLOSED"
    ADJUSTMENT = "ADJUSTMENT"


class PeriodType(str, Enum):
    """Accounting period type."""
    MONTH = "MONTH"
    QUARTER = "QUARTER"
    YEAR = "YEAR"


class GLSystem(str, Enum):
    """Supported GL systems for integration."""
    ORACLE = "ORACLE"
    SAP = "SAP"
    WORKDAY = "WORKDAY"
    NETSUITE = "NETSUITE"
    INFOR = "INFOR"
    OTHER = "OTHER"


class UserRole(str, Enum):
    """User roles for RBAC."""
    ADMIN = "ADMIN"
    REVENUE_ACCOUNTANT = "REVENUE_ACCOUNTANT"
    REVENUE_ANALYST = "REVENUE_ANALYST"
    APPROVER = "APPROVER"
    READ_ONLY = "READ_ONLY"
    DEAL_DESK = "DEAL_DESK"


class AccountingTypeCode(str, Enum):
    """Accounting type codes."""
    REV = "REV"  # Revenue
    DEFERRED = "DEFERRED"  # Deferred Revenue
    CONTRACT_ASSET = "CONTRACT_ASSET"  # Contract Asset
    CONTRACT_LIABILITY = "CONTRACT_LIABILITY"  # Contract Liability
    UNBILLED = "UNBILLED"  # Unbilled Revenue
    COST = "COST"  # Cost of Goods Sold
    COMMISSION = "COMMISSION"  # Sales Commission
    CLAWBACK = "CLAWBACK"  # Commission Clawback
    AR = "AR"  # Accounts Receivable
    CONTRA_AR = "CONTRA_AR"  # Contra AR


class NormalBalance(str, Enum):
    """Normal balance for accounting types."""
    DEBIT = "DEBIT"
    CREDIT = "CREDIT"


class BookType(str, Enum):
    """Accounting book types."""
    PRIMARY = "Primary"
    TAX = "Tax"
    STATUTORY = "Statutory"


# ============================================================================
# SYSTEM CONFIGURATION TABLES (Non-Tenant)
# ============================================================================

class AccountingCalendar(NonTenantBase):
    """
    Accounting calendar periods.
    Supports fiscal years, quarters, and months.
    """
    __tablename__ = "accounting_calendar"
    __table_args__ = (
        Index("ix_accounting_calendar_period", "period_name", "org_id"),
        UniqueConstraint("period_name", "org_id", name="uq_period_org"),
    )

    period_name: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Period name (e.g., '2024-01', '2024-Q1')",
    )
    org_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        index=True,
        doc="Organization ID",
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
    period_status: Mapped[PeriodStatus] = mapped_column(
        SAEnum(PeriodStatus),
        default=PeriodStatus.FUTURE,
        nullable=False,
        doc="Period status (FUTURE/OPEN/CLOSED/ADJUSTMENT)",
    )
    period_type: Mapped[PeriodType] = mapped_column(
        SAEnum(PeriodType),
        default=PeriodType.MONTH,
        nullable=False,
        doc="Period type (MONTH/QUARTER/YEAR)",
    )
    fiscal_year: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Fiscal year",
    )
    fiscal_quarter: Mapped[int] = mapped_column(
        Integer,
        nullable=False,
        doc="Fiscal quarter (1-4)",
    )
    is_adjustment_period: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is an adjustment period",
    )
    closed_by: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User who closed the period",
    )
    closed_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when period was closed",
    )


class Currency(NonTenantBase):
    """
    Currency configuration.
    ISO 4217 currency codes with functional/reporting flags.
    """
    __tablename__ = "currencies"

    currency_code: Mapped[str] = mapped_column(
        String(3),
        unique=True,
        nullable=False,
        doc="ISO 4217 currency code (e.g., USD, EUR)",
    )
    currency_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Full currency name",
    )
    decimal_places: Mapped[int] = mapped_column(
        Integer,
        default=2,
        doc="Number of decimal places",
    )
    is_functional: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is a functional currency",
    )
    is_reporting: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is a reporting currency",
    )
    is_transactional: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether this is a transactional currency",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether this currency is active",
    )


class FXRate(NonTenantBase):
    """
    Foreign exchange rates.
    Supports spot, average, and budget rates.
    """
    __tablename__ = "fx_rates"
    __table_args__ = (
        UniqueConstraint(
            "from_currency", "to_currency", "rate_date", "rate_type",
            name="uq_fx_rate"
        ),
        Index("ix_fx_rates_date", "rate_date"),
    )

    from_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        doc="Source currency code",
    )
    to_currency: Mapped[str] = mapped_column(
        String(3),
        nullable=False,
        doc="Target currency code",
    )
    rate_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Rate effective date",
    )
    spot_rate: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Spot exchange rate",
    )
    average_rate: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Average exchange rate",
    )
    rate_type: Mapped[str] = mapped_column(
        String(20),
        default="SPOT",
        doc="Rate type (SPOT/AVERAGE/BUDGET)",
    )
    source_system: Mapped[str] = mapped_column(
        String(50),
        default="MANUAL",
        doc="Source of the rate (MANUAL/REUTERS/BLOOMBERG)",
    )


class Organization(TenantBase):
    """
    Organization/Legal entity configuration.
    Supports hierarchical org structures.
    """
    __tablename__ = "organizations"

    org_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Organization code",
    )
    org_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Organization name",
    )
    legal_entity_id: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Legal entity identifier",
    )
    parent_org_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Parent organization ID",
    )
    functional_currency: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Functional currency code",
    )
    reporting_currency: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Reporting currency code",
    )
    gl_system: Mapped[GLSystem] = mapped_column(
        SAEnum(GLSystem),
        default=GLSystem.OTHER,
        doc="GL system for integration",
    )
    gl_segment_mapping: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="GL segment mapping configuration",
    )
    timezone: Mapped[str] = mapped_column(
        String(50),
        default="UTC",
        doc="Organization timezone",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether organization is active",
    )


class User(TenantBase):
    """
    User account for the system.
    Supports RBAC with multiple roles.
    """
    __tablename__ = "users"
    __table_args__ = (
        UniqueConstraint("email", "tenant_id", name="uq_user_email_tenant"),
        Index("ix_users_email", "email"),
    )

    username: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Username for login",
    )
    email: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="User email address",
    )
    full_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="User's full name",
    )
    hashed_password: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Hashed password",
    )
    role: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole),
        default=UserRole.READ_ONLY,
        nullable=False,
        doc="User's primary role",
    )
    org_ids: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Organization IDs user has access to",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether user account is active",
    )
    mfa_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether MFA is enabled",
    )
    last_login_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Last login timestamp",
    )


class UserRolePermission(NonTenantBase):
    """
    Role-based permissions.
    Defines what actions each role can perform on resources.
    """
    __tablename__ = "user_roles_permissions"
    __table_args__ = (
        UniqueConstraint("role_name", "resource", "action", name="uq_role_permission"),
    )

    role_name: Mapped[UserRole] = mapped_column(
        SAEnum(UserRole),
        nullable=False,
        doc="Role name",
    )
    resource: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Resource type (RC/POB/LINE/MJE/REPORT/POLICY/ADMIN)",
    )
    action: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Action type (VIEW/CREATE/EDIT/APPROVE/RELEASE/TRANSFER/CLOSE)",
    )
    is_allowed: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether action is allowed",
    )


class AccountingType(NonTenantBase):
    """
    Accounting type configuration.
    Maps revenue types to GL account segments.
    """
    __tablename__ = "accounting_types"

    type_code: Mapped[AccountingTypeCode] = mapped_column(
        SAEnum(AccountingTypeCode),
        unique=True,
        nullable=False,
        doc="Accounting type code",
    )
    type_name: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Accounting type name",
    )
    normal_balance: Mapped[NormalBalance] = mapped_column(
        SAEnum(NormalBalance),
        nullable=False,
        doc="Normal balance (DEBIT/CREDIT)",
    )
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
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether type is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Type description",
    )


class Book(NonTenantBase):
    """
    Accounting book configuration.
    Supports parallel books (Primary GAAP, Tax, Statutory).
    """
    __tablename__ = "books"
    __table_args__ = (
        UniqueConstraint("book_name", name="uq_book_name"),
    )

    book_name: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Book name (Primary/Tax/Statutory)",
    )
    book_type: Mapped[BookType] = mapped_column(
        SAEnum(BookType),
        default=BookType.PRIMARY,
        doc="Book type",
    )
    accounting_standard: Mapped[str] = mapped_column(
        String(50),
        default="ASC_606",
        doc="Accounting standard (ASC_606/IFRS_15)",
    )
    currency: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Functional currency for this book",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether book is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Book description",
    )