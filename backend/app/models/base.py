"""
Base SQLAlchemy models with common fields.
All models inherit from these base classes for consistent behavior.
"""

from datetime import datetime
from decimal import Decimal
from typing import Any, Dict, Optional
from uuid import UUID, uuid4

from sqlalchemy import DateTime, func, Numeric, JSON, String, TypeDecorator
from sqlalchemy import JSON, UUID as PG_UUID
from sqlalchemy.orm import DeclarativeBase, Mapped, declared_attr, mapped_column
from sqlalchemy.ext.asyncio import AsyncAttrs


class GUID(TypeDecorator):
    """
    Platform-independent GUID type that stores UUIDs as CHAR(36) strings.
    Works with both PostgreSQL and SQLite.
    """
    impl = String(36)
    cache_ok = True

    def load_dialect_impl(self, dialect):
        if dialect.name == 'postgresql':
            return dialect.type_descriptor(PG_UUID(as_uuid=True))
        else:
            return dialect.type_descriptor(String(36))

    def process_bind_param(self, value, dialect):
        if value is None:
            return value
        elif dialect.name == 'postgresql':
            return value
        else:
            # Convert UUID to string for SQLite
            if isinstance(value, UUID):
                return str(value)
            return value

    def process_result_value(self, value, dialect):
        if value is None:
            return value
        elif dialect.name == 'postgresql':
            return value
        else:
            # Convert string back to UUID for SQLite
            if isinstance(value, str):
                return UUID(value)
            return value


class Base(AsyncAttrs, DeclarativeBase):
    """
    Base class for all models.
    Provides async attribute loading and declarative mapping.
    """

    # Custom type decorators for common column types
    # Use JSON instead of JSONB for SQLite compatibility
    # Use GUID instead of PG_UUID for SQLite compatibility
    type_annotation_map = {
        UUID: GUID,
        Dict[str, Any]: JSON,  # Use JSON for SQLite compatibility
        Decimal: Numeric(28, 10),
    }

    def __repr__(self) -> str:
        class_name = self.__class__.__name__
        pk = getattr(self, "id", None)
        return f"<{class_name}(id={pk})>"

    def to_dict(self) -> Dict[str, Any]:
        """Convert model to dictionary."""
        return {c.name: getattr(self, c.name) for c in self.__table__.columns}


class TimestampMixin:
    """
    Mixin that adds created_at and updated_at timestamps.
    These are automatically managed by the database.
    """

    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        nullable=False,
        doc="Timestamp when the record was created",
    )

    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        server_default=func.now(),
        onupdate=func.now(),
        nullable=False,
        doc="Timestamp when the record was last updated",
    )


class SoftDeleteMixin:
    """
    Mixin that adds soft delete capability.
    Records are never hard deleted, only marked as deleted.
    """

    is_deleted: Mapped[bool] = mapped_column(
        default=False,
        nullable=False,
        index=True,
        doc="Soft delete flag - True if record is deleted",
    )

    deleted_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Timestamp when the record was soft deleted",
    )

    deleted_by: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User ID who deleted the record",
    )


class TenantBase(Base, TimestampMixin, SoftDeleteMixin):
    """
    Base class for all multi-tenant models.
    Includes tenant_id for Row-Level Security (RLS).
    """

    __abstract__ = True

    id: Mapped[UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid4,
        doc="Unique identifier for the record",
    )

    tenant_id: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        index=True,
        doc="Tenant ID for Row-Level Security isolation",
    )

    # RLS policies will use tenant_id to filter rows
    # Policies are defined in Alembic migrations

    @declared_attr.directive
    @classmethod
    def __table_args__(cls):
        """
        Add RLS policy to the table.
        Each tenant can only access their own data.
        """
        # For SQLite compatibility, we don't specify schema
        return ()


class NonTenantBase(Base, TimestampMixin):
    """
    Base class for models that don't require tenant isolation.
    Used for system-level tables like accounting calendar, currencies.
    """

    __abstract__ = True

    id: Mapped[UUID] = mapped_column(
        GUID,
        primary_key=True,
        default=uuid4,
        doc="Unique identifier for the record",
    )


class AuditMixin:
    """
    Mixin that adds audit trail fields.
    Tracks who created and modified the record.
    """

    created_by: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User ID who created the record",
    )

    updated_by: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User ID who last modified the record",
    )


class OrganizationMixin:
    """
    Mixin that adds organization (legal entity) context.
    A tenant can have multiple organizations for reporting purposes.
    """

    org_id: Mapped[str] = mapped_column(
        nullable=False,
        index=True,
        doc="Organization/Legal Entity ID",
    )

    book_name: Mapped[str] = mapped_column(
        default="Primary",
        nullable=False,
        doc="Accounting book name (Primary, Tax, Statutory)",
    )


class MonetaryFields:
    """
    Helper class for monetary field definitions.
    All monetary amounts use NUMERIC(28, 10) for precision.
    """

    @staticmethod
    def monetary_column(
        nullable: bool = False,
        default: Decimal = Decimal("0"),
        doc: Optional[str] = None,
    ) -> Mapped[Decimal]:
        """
        Create a monetary column with high precision.
        NUMERIC(28, 10) allows for:
        - 18 digits before decimal (handles billions/trillions)
        - 10 digits after decimal (handles fractional cents)
        """
        from sqlalchemy import Numeric
        return mapped_column(
            Numeric(28, 10),
            nullable=nullable,
            default=default,
            doc=doc,
        )


class EnumFields:
    """
    Helper class for enum field definitions.
    Uses PostgreSQL ENUM types for type safety.
    """

    @staticmethod
    def status_column(
        enum_class: type,
        default: str = "pending",
        nullable: bool = False,
    ):
        """Create a status column using the provided enum."""
        from sqlalchemy import Enum as SAEnum
        return mapped_column(
            SAEnum(enum_class),
            nullable=nullable,
            default=default,
        )