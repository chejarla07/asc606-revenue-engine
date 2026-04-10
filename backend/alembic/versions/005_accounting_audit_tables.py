"""Accounting, holds, cost, and audit tables

Revision ID: 005
Create Date: 2024-01-19
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB, INET


revision: str = "005"
down_revision: Union[str, None] = "004"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ============================================
    # JOURNAL ENTRIES
    # ============================================
    op.create_table(
        "journal_entries",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Entry identification
        sa.Column("je_number", sa.String(50), nullable=False),
        sa.Column("je_type", sa.String(20), default="SYSTEM"),
        # Contract reference
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="SET NULL")),
        sa.Column("pob_id", UUID(as_uuid=True)),
        # Period
        sa.Column("period_name", sa.String(20), nullable=False),
        sa.Column("je_date", sa.Date, nullable=False),
        # Status
        sa.Column("je_status", sa.String(20), default="DRAFT"),
        # Transfer tracking
        sa.Column("is_transferred", sa.Boolean, default=False),
        sa.Column("transferred_at", sa.DateTime(timezone=True)),
        sa.Column("gl_batch_id", sa.String(100)),
        # Source system
        sa.Column("source_system", sa.String(50), default="INTERNAL"),
        # Description
        sa.Column("description", sa.Text),
        # Currency
        sa.Column("functional_currency", sa.String(3), default="USD"),
        sa.Column("reporting_currency", sa.String(3), default="USD"),
        # Totals
        sa.Column("total_debit", sa.Numeric(28, 10), default=0),
        sa.Column("total_credit", sa.Numeric(28, 10), default=0),
        # Reversal tracking
        sa.Column("reversal_je_id", UUID(as_uuid=True)),
        # Additional metadata
        sa.Column("metadata", JSONB),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_je_number", "journal_entries", ["je_number", "tenant_id"], unique=True)
    op.create_index("ix_je_contract", "journal_entries", ["rc_id", "tenant_id"])
    op.create_index("ix_je_period", "journal_entries", ["period_name", "tenant_id"])
    op.create_index("ix_je_status", "journal_entries", ["je_status", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE journal_entries ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON journal_entries
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # JOURNAL ENTRY LINES
    # ============================================
    op.create_table(
        "journal_entry_lines",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Journal entry reference
        sa.Column("je_id", UUID(as_uuid=True), sa.ForeignKey("journal_entries.id", ondelete="CASCADE"), nullable=False),
        # Line details
        sa.Column("line_number", sa.Integer, nullable=False),
        # Accounting type
        sa.Column("accounting_type_id", UUID(as_uuid=True), nullable=False),
        # Debit/Credit
        sa.Column("debit_credit", sa.String(10), nullable=False),
        # Amounts
        sa.Column("transactional_amount", sa.Numeric(28, 10), nullable=False),
        sa.Column("functional_amount", sa.Numeric(28, 10), nullable=False),
        sa.Column("reporting_amount", sa.Numeric(28, 10), nullable=False),
        # Account segments
        sa.Column("account_segment_1", sa.String(50)),
        sa.Column("account_segment_2", sa.String(50)),
        sa.Column("account_segment_3", sa.String(50)),
        sa.Column("account_segment_4", sa.String(50)),
        sa.Column("account_segment_5", sa.String(50)),
        sa.Column("account_segment_6", sa.String(50)),
        # Additional dimensions
        sa.Column("cost_center", sa.String(50)),
        sa.Column("project_number", sa.String(100)),
        sa.Column("intercompany_segment", sa.String(50)),
        # Description
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_jel_je", "journal_entry_lines", ["je_id", "tenant_id"])
    op.create_index("ix_jel_accounting_type", "journal_entry_lines", ["accounting_type_id", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE journal_entry_lines ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON journal_entry_lines
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # BILLING DIMENSIONS
    # ============================================
    op.create_table(
        "billing_dimensions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Contract references
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("rc_line_id", UUID(as_uuid=True)),
        # Billing transaction
        sa.Column("billing_transaction_id", sa.String(100), nullable=False),
        sa.Column("billing_document_type", sa.String(20), nullable=False),
        # Invoice details
        sa.Column("invoice_number", sa.String(100), nullable=False),
        sa.Column("invoice_date", sa.Date, nullable=False),
        sa.Column("invoice_amount", sa.Numeric(28, 10), nullable=False),
        # Billing period
        sa.Column("billing_period_start", sa.Date, nullable=False),
        sa.Column("billing_period_end", sa.Date, nullable=False),
        # Revenue amounts
        sa.Column("billing_extended_selling_price", sa.Numeric(28, 10), nullable=False),
        sa.Column("billing_deferred_amount", sa.Numeric(28, 10), default=0),
        sa.Column("billing_recognized_amount", sa.Numeric(28, 10), default=0),
        # Payment
        sa.Column("payment_status", sa.String(20), default="PENDING"),
        sa.Column("payment_date", sa.Date),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_billing_contract", "billing_dimensions", ["rc_id", "tenant_id"])
    op.create_index("ix_billing_invoice", "billing_dimensions", ["invoice_number", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE billing_dimensions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON billing_dimensions
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # RC HOLDS
    # ============================================
    op.create_table(
        "rc_holds",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Hold level and reference
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pob_id", UUID(as_uuid=True)),
        sa.Column("rc_line_id", UUID(as_uuid=True)),
        # Hold level
        sa.Column("hold_level", sa.String(20), nullable=False),
        # Hold definition reference
        sa.Column("hold_id", UUID(as_uuid=True), sa.ForeignKey("revenue_holds.id"), nullable=False),
        # Hold status
        sa.Column("hold_status", sa.String(20), default="ACTIVE"),
        # Applied
        sa.Column("applied_at", sa.DateTime(timezone=True), nullable=False),
        sa.Column("applied_by", UUID(as_uuid=True), nullable=False),
        # Released
        sa.Column("released_at", sa.DateTime(timezone=True)),
        sa.Column("released_by", UUID(as_uuid=True)),
        sa.Column("release_reason", sa.Text),
        # Auto-released flag
        sa.Column("auto_released", sa.Boolean, default=False),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_holds_contract", "rc_holds", ["rc_id", "tenant_id"])
    op.create_index("ix_holds_status", "rc_holds", ["hold_status", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE rc_holds ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON rc_holds
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # RC APPROVALS
    # ============================================
    op.create_table(
        "rc_approvals",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # References
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE")),
        sa.Column("je_id", UUID(as_uuid=True)),
        # Approval rule reference
        sa.Column("approval_rule_id", UUID(as_uuid=True)),
        # Approval type
        sa.Column("approval_type", sa.String(20), nullable=False),
        # Multi-level approval
        sa.Column("approval_level", sa.Integer, default=1),
        # Approver
        sa.Column("approver_id", UUID(as_uuid=True)),
        # Approval status
        sa.Column("approval_status", sa.String(20), default="PENDING"),
        # Submitted
        sa.Column("submitted_at", sa.DateTime(timezone=True)),
        # Actioned
        sa.Column("actioned_at", sa.DateTime(timezone=True)),
        # Comments
        sa.Column("comments", sa.Text),
        sa.Column("rejection_reason", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_approvals_contract", "rc_approvals", ["rc_id", "tenant_id"])
    op.create_index("ix_approvals_status", "rc_approvals", ["approval_status", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE rc_approvals ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON rc_approvals
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # RC ACTIONS
    # ============================================
    op.create_table(
        "rc_actions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # References
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pob_id", UUID(as_uuid=True)),
        sa.Column("rc_line_id", UUID(as_uuid=True)),
        # Action details
        sa.Column("action_type", sa.String(20), nullable=False),
        # Action by
        sa.Column("action_by_type", sa.String(20), default="USER"),
        sa.Column("action_by", UUID(as_uuid=True), nullable=False),
        # Action timestamp
        sa.Column("action_date", sa.DateTime(timezone=True), nullable=False),
        # Period
        sa.Column("period_name", sa.String(20)),
        # Amounts
        sa.Column("amount_before", sa.Numeric(28, 10)),
        sa.Column("amount_after", sa.Numeric(28, 10)),
        # Reason
        sa.Column("reason_code", sa.String(50)),
        sa.Column("notes", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_actions_contract", "rc_actions", ["rc_id", "tenant_id"])
    op.create_index("ix_actions_type", "rc_actions", ["action_type", "tenant_id"])
    op.create_index("ix_actions_date", "rc_actions", ["action_date", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE rc_actions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON rc_actions
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # COST TEMPLATES
    # ============================================
    op.create_table(
        "cost_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("template_name", sa.String(255), nullable=False),
        sa.Column("cost_type", sa.String(50), nullable=False),
        sa.Column("amortization_method", sa.String(50), default="PRO_RATA"),
        sa.Column("amortization_basis", sa.String(50), default="CONTRACT_TERM"),
        sa.Column("percent_formula", sa.Numeric(8, 6)),
        sa.Column("impairment_test_required", sa.Boolean, default=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_cost_templates_tenant_active", "cost_templates", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE cost_templates ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON cost_templates
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # COST SCHEDULES
    # ============================================
    op.create_table(
        "cost_schedules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # References
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE"), nullable=False),
        sa.Column("pob_id", UUID(as_uuid=True), sa.ForeignKey("performance_obligations.id", ondelete="CASCADE"), nullable=False),
        sa.Column("cost_template_id", UUID(as_uuid=True), sa.ForeignKey("cost_templates.id"), nullable=False),
        # Cost type
        sa.Column("cost_type", sa.String(50), nullable=False),
        # Amounts
        sa.Column("original_cost_amount", sa.Numeric(28, 10), nullable=False),
        sa.Column("unamortized_cost", sa.Numeric(28, 10), default=0),
        sa.Column("accumulated_amortization", sa.Numeric(28, 10), default=0),
        # Period amortization
        sa.Column("period_name", sa.String(20), nullable=False),
        sa.Column("period_amortization", sa.Numeric(28, 10), default=0),
        # Impairment
        sa.Column("impairment_amount", sa.Numeric(28, 10), default=0),
        # Dates
        sa.Column("cost_start_date", sa.Date, nullable=False),
        sa.Column("cost_end_date", sa.Date),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_cost_schedule_contract", "cost_schedules", ["rc_id", "tenant_id"])
    op.create_index("ix_cost_schedule_period", "cost_schedules", ["period_name", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE cost_schedules ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON cost_schedules
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # AUDIT LOG (immutable - partitioned by month)
    # ============================================
    op.execute("""
        CREATE TABLE audit_log (
            event_id UUID NOT NULL,
            tenant_id UUID NOT NULL,
            org_id VARCHAR(50) NOT NULL,
            user_id UUID,
            event_type VARCHAR(100) NOT NULL,
            entity_type VARCHAR(100) NOT NULL,
            entity_id UUID,
            event_timestamp TIMESTAMPTZ NOT NULL,
            ip_address INET,
            user_agent TEXT,
            before_state JSONB,
            after_state JSONB,
            session_id UUID,
            request_id UUID,
            description TEXT,
            metadata JSONB,
            PRIMARY KEY (event_id, event_timestamp)
        ) PARTITION BY RANGE (event_timestamp)
    """)

    # Create initial partitions (current month and next 2 months)
    from datetime import datetime, timedelta
    current = datetime.utcnow().replace(day=1, hour=0, minute=0, second=0, microsecond=0)
    for i in range(3):
        start = current + timedelta(days=i*30)
        start = start.replace(day=1)
        if start.month == 12:
            end = start.replace(year=start.year + 1, month=1)
        else:
            end = start.replace(month=start.month + 1)

        partition_name = f"audit_log_{start.strftime('%Y%m')}"
        op.execute(f"""
            CREATE TABLE {partition_name}
            PARTITION OF audit_log
            FOR VALUES FROM ('{start.strftime('%Y-%m-%d')}') TO ('{end.strftime('%Y-%m-%d')}')
        """)

    # Create indexes
    op.execute("CREATE INDEX ix_audit_tenant ON audit_log (tenant_id, event_timestamp)")
    op.execute("CREATE INDEX ix_audit_user ON audit_log (user_id, event_timestamp)")
    op.execute("CREATE INDEX ix_audit_entity ON audit_log (entity_type, entity_id)")
    op.execute("CREATE INDEX ix_audit_event_type ON audit_log (event_type, event_timestamp)")

    # Create trigger to prevent modifications
    op.execute("""
        CREATE TRIGGER prevent_audit_log_modification
        BEFORE UPDATE OR DELETE ON audit_log
        FOR EACH ROW
        EXECUTE FUNCTION prevent_audit_log_modification()
    """)


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS audit_log CASCADE")
    op.drop_table("cost_schedules")
    op.drop_table("cost_templates")
    op.drop_table("rc_actions")
    op.drop_table("rc_approvals")
    op.drop_table("rc_holds")
    op.drop_table("billing_dimensions")
    op.drop_table("journal_entry_lines")
    op.drop_table("journal_entries")