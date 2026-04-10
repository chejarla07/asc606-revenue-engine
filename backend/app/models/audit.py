"""
Audit log model.
Table: audit_log (immutable - no UPDATE, no DELETE)
"""

from datetime import datetime
from enum import Enum
from typing import Any, Dict, Optional
from uuid import UUID

from sqlalchemy import DateTime, Enum as SAEnum, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index

from .base import Base, GUID


# ============================================================================
# ENUMS
# ============================================================================

class EventType(str, Enum):
    """Audit event types."""
    CREATE = "CREATE"
    UPDATE = "UPDATE"
    DELETE = "DELETE"
    APPROVE = "APPROVE"
    REJECT = "REJECT"
    RELEASE = "RELEASE"
    HOLD = "HOLD"
    UNHOLD = "UNHOLD"
    TRANSFER = "TRANSFER"
    MODIFY = "MODIFY"
    CLOSE = "CLOSE"
    REOPEN = "REOPEN"


class EntityType(str, Enum):
    """Entity types for audit."""
    REVENUE_CONTRACT = "REVENUE_CONTRACT"
    PERFORMANCE_OBLIGATION = "PERFORMANCE_OBLIGATION"
    JOURNAL_ENTRY = "JOURNAL_ENTRY"
    TRANSACTION_LINE = "TRANSACTION_LINE"
    SSP_CATALOG = "SSP_CATALOG"
    USER = "USER"
    ORGANIZATION = "ORGANIZATION"
    POLICY = "POLICY"
    HOLD = "HOLD"
    APPROVAL = "APPROVAL"


# ============================================================================
# AUDIT LOG TABLE
# ============================================================================

class AuditLog(Base):
    """
    Immutable Audit Log.
    Records all system changes for compliance and traceability.
    This table is INSERT-only - no UPDATE or DELETE operations allowed.
    Partitioned by month for performance.
    """
    __tablename__ = "audit_log"
    __table_args__ = (
        Index("ix_audit_tenant", "tenant_id", "event_timestamp"),
        Index("ix_audit_user", "user_id", "event_timestamp"),
        Index("ix_audit_entity", "entity_type", "entity_id"),
        Index("ix_audit_event_type", "event_type", "event_timestamp"),
    )

    # Primary key (not auto-generated for partitioning support)
    event_id: Mapped[UUID] = mapped_column(
        GUID,
        primary_key=True,
        doc="Unique event ID",
    )

    # Tenant context
    tenant_id: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        index=True,
        doc="Tenant ID for multi-tenancy",
    )

    # Organization
    org_id: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Organization ID",
    )

    # User context
    user_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="User who performed the action",
    )

    # Event details
    event_type: Mapped[EventType] = mapped_column(
        SAEnum(EventType),
        nullable=False,
        doc="Type of event (CREATE/UPDATE/DELETE/etc.)",
    )

    # Entity reference
    entity_type: Mapped[EntityType] = mapped_column(
        SAEnum(EntityType),
        nullable=False,
        doc="Type of entity affected",
    )
    entity_id: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        doc="ID of entity affected",
    )

    # Timestamp
    event_timestamp: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        doc="When the event occurred",
    )

    # Network context
    ip_address: Mapped[Optional[str]] = mapped_column(
        String(45),  # IPv6 max length
        nullable=True,
        doc="Client IP address",
    )
    user_agent: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Client user agent",
    )

    # State changes
    before_state: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Entity state before the change",
    )
    after_state: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Entity state after the change",
    )

    # Session tracking
    session_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Session ID for correlation",
    )
    request_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Request ID for tracing",
    )

    # Additional context
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Human-readable description of the event",
    )

    extra_metadata: Mapped[Optional[Dict[str, Any]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Additional metadata",
    )

    # Note: This table should have UPDATE and DELETE triggers disabled
    # to ensure immutability. This is enforced via PostgreSQL triggers.
    # CREATE TRIGGER prevent_audit_log_update
    # BEFORE UPDATE ON audit_log
    # FOR EACH ROW EXECUTE FUNCTION raise_error('Audit log cannot be updated');
    #
    # CREATE TRIGGER prevent_audit_log_delete
    # BEFORE DELETE ON audit_log
    # FOR EACH ROW EXECUTE FUNCTION raise_error('Audit log cannot be deleted');