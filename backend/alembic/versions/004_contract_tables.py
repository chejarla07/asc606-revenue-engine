"""Revenue Contract tables

Revision ID: 004
Create Date: 2024-01-18
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB


revision: str = "004"
down_revision: Union[str, None] = "003"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ============================================
    # REVENUE CONTRACTS
    # ============================================
    op.create_table(
        "revenue_contracts",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Contract identification
        sa.Column("rc_number", sa.String(50), nullable=False),
        sa.Column("rc_status", sa.String(20), default="DRAFT"),
        sa.Column("rc_grouping_template_id", UUID(as_uuid=True)),
        # Customer information
        sa.Column("customer_number", sa.String(100), nullable=False),
        sa.Column("customer_name", sa.String(255), nullable=False),
        # Contract dates
        sa.Column("contract_date", sa.Date, nullable=False),
        sa.Column("contract_start_date", sa.Date, nullable=False),
        sa.Column("contract_end_date", sa.Date),
        # Contract values
        sa.Column("contract_value", sa.Numeric(28, 10), nullable=False),
        sa.Column("booked_value", sa.Numeric(28, 10), nullable=False),
        sa.Column("transaction_price", sa.Numeric(28, 10), nullable=False),
        sa.Column("billing_amount", sa.Numeric(28, 10), nullable=False),
        # Balance sheet amounts
        sa.Column("contra_ar_amount", sa.Numeric(28, 10), default=0),
        sa.Column("billings_backlog", sa.Numeric(28, 10), default=0),
        sa.Column("revenue_to_date", sa.Numeric(28, 10), default=0),
        sa.Column("contract_asset", sa.Numeric(28, 10), default=0),
        sa.Column("contract_liability", sa.Numeric(28, 10), default=0),
        sa.Column("unreleased_revenue", sa.Numeric(28, 10), default=0),
        sa.Column("future_scheduled_revenue", sa.Numeric(28, 10), default=0),
        # Hold and transfer flags
        sa.Column("hold_revenue", sa.Boolean, default=False),
        sa.Column("hold_transfer", sa.Boolean, default=False),
        sa.Column("is_transferred", sa.Boolean, default=False),
        sa.Column("last_transferred_at", sa.DateTime(timezone=True)),
        # Approval
        sa.Column("approval_status", sa.String(20), default="NOT_REQUIRED"),
        # Currency
        sa.Column("currency_code", sa.String(3), default="USD"),
        sa.Column("functional_currency_code", sa.String(3), default="USD"),
        sa.Column("reporting_currency_code", sa.String(3), default="USD"),
        # Modification tracking
        sa.Column("modification_count", sa.Integer, default=0),
        sa.Column("parent_rc_id", UUID(as_uuid=True)),
        # Additional fields
        sa.Column("notes", sa.Text),
        sa.Column("custom_fields", JSONB),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_rc_number", "revenue_contracts", ["rc_number", "tenant_id"], unique=True)
    op.create_index("ix_rc_customer", "revenue_contracts", ["customer_number", "tenant_id"])
    op.create_index("ix_rc_status", "revenue_contracts", ["rc_status", "tenant_id"])
    op.create_index("ix_rc_dates", "revenue_contracts", ["contract_start_date", "contract_end_date"])

    # Enable RLS
    op.execute("ALTER TABLE revenue_contracts ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON revenue_contracts
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # REVENUE CONTRACT LINES
    # ============================================
    op.create_table(
        "revenue_contract_lines",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Contract reference
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE"), nullable=False),
        # Transaction line reference
        sa.Column("transaction_line_id", UUID(as_uuid=True), nullable=False),
        # POB reference
        sa.Column("pob_id", UUID(as_uuid=True)),
        sa.Column("pob_template_id", UUID(as_uuid=True)),
        # Line details
        sa.Column("line_sequence", sa.Integer, nullable=False),
        # Allocation amounts
        sa.Column("extended_selling_price", sa.Numeric(28, 10), nullable=False),
        sa.Column("extended_allocatable_price", sa.Numeric(28, 10), nullable=False),
        sa.Column("allocated_price", sa.Numeric(28, 10), nullable=False),
        # Carve adjustment
        sa.Column("carve_adjustment", sa.Numeric(28, 10), default=0),
        sa.Column("carve_adjustment_pct", sa.Numeric(10, 6)),
        # SSP
        sa.Column("ssp_value", sa.Numeric(28, 10), nullable=False),
        sa.Column("ssp_method", sa.String(50), default="MANUAL"),
        # Revenue amounts
        sa.Column("unreleased_revenue", sa.Numeric(28, 10), default=0),
        sa.Column("released_revenue", sa.Numeric(28, 10), default=0),
        sa.Column("impairment_retrieve_amount", sa.Numeric(28, 10), default=0),
        # Variable consideration
        sa.Column("vc_amount", sa.Numeric(28, 10), default=0),
        # Recognition
        sa.Column("revenue_start_date", sa.Date, nullable=False),
        sa.Column("revenue_end_date", sa.Date),
        sa.Column("recognition_method", sa.String(50), default="STRAIGHT_LINE"),
        # Hold
        sa.Column("hold_name", sa.String(100)),
        # Line status
        sa.Column("line_status", sa.String(20), default="ACTIVE"),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_rc_line_contract", "revenue_contract_lines", ["rc_id", "tenant_id"])
    op.create_index("ix_rc_line_pob", "revenue_contract_lines", ["pob_id", "tenant_id"])
    op.create_index("ix_rc_line_txn", "revenue_contract_lines", ["transaction_line_id", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE revenue_contract_lines ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON revenue_contract_lines
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # PERFORMANCE OBLIGATIONS
    # ============================================
    op.create_table(
        "performance_obligations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Contract reference
        sa.Column("rc_id", UUID(as_uuid=True), sa.ForeignKey("revenue_contracts.id", ondelete="CASCADE"), nullable=False),
        # POB identification
        sa.Column("pob_number", sa.String(50), nullable=False),
        sa.Column("pob_template_id", UUID(as_uuid=True)),
        sa.Column("pob_name", sa.String(255), nullable=False),
        sa.Column("pob_type", sa.String(50), nullable=False),
        # Status
        sa.Column("pob_status", sa.String(20), default="PENDING"),
        # Recognition
        sa.Column("recognition_method", sa.String(50), nullable=False),
        sa.Column("recognition_basis", sa.String(50), default="OVER_TIME"),
        # Term dates
        sa.Column("start_date", sa.Date, nullable=False),
        sa.Column("end_date", sa.Date),
        # Amounts
        sa.Column("total_allocated_amount", sa.Numeric(28, 10), nullable=False),
        sa.Column("released_amount", sa.Numeric(28, 10), default=0),
        sa.Column("unreleased_amount", sa.Numeric(28, 10), default=0),
        sa.Column("contract_asset", sa.Numeric(28, 10), default=0),
        sa.Column("contract_liability", sa.Numeric(28, 10), default=0),
        # Hold
        sa.Column("hold_name", sa.String(100)),
        # Approval
        sa.Column("approval_status", sa.String(20), default="NOT_REQUIRED"),
        # Satisfaction
        sa.Column("is_satisfied", sa.Boolean, default=False),
        sa.Column("satisfaction_date", sa.Date),
        # Variable consideration
        sa.Column("vc_amount", sa.Numeric(28, 10), default=0),
        # Second-level allocation
        sa.Column("second_level_allocation_enabled", sa.Boolean, default=False),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_pob_contract", "performance_obligations", ["rc_id", "tenant_id"])
    op.create_index("ix_pob_number", "performance_obligations", ["pob_number", "tenant_id"])
    op.create_index("ix_pob_status", "performance_obligations", ["pob_status", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE performance_obligations ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON performance_obligations
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # REVENUE SCHEDULES (partitioned)
    # ============================================
    # Create partitioned table
    op.execute("""
        CREATE TABLE revenue_schedules (
            id UUID NOT NULL,
            tenant_id UUID NOT NULL,
            rc_id UUID NOT NULL,
            pob_id UUID NOT NULL,
            rc_line_id UUID,
            period_name VARCHAR(20) NOT NULL,
            period_start_date DATE NOT NULL,
            period_end_date DATE NOT NULL,
            schedule_type VARCHAR(20) DEFAULT 'ACTUAL',
            scheduled_amount NUMERIC(28,10) NOT NULL,
            released_amount NUMERIC(28,10) DEFAULT 0,
            deferred_amount NUMERIC(28,10) DEFAULT 0,
            billing_amount NUMERIC(28,10) DEFAULT 0,
            contract_asset NUMERIC(28,10) DEFAULT 0,
            contract_liability NUMERIC(28,10) DEFAULT 0,
            cost_amount NUMERIC(28,10) DEFAULT 0,
            commission_amount NUMERIC(28,10) DEFAULT 0,
            currency_code VARCHAR(3) DEFAULT 'USD',
            functional_currency_code VARCHAR(3) DEFAULT 'USD',
            reporting_currency_code VARCHAR(3) DEFAULT 'USD',
            fx_rate_spot NUMERIC(18,10),
            fx_rate_avg NUMERIC(18,10),
            functional_amount NUMERIC(28,10) DEFAULT 0,
            reporting_amount NUMERIC(28,10) DEFAULT 0,
            is_released BOOLEAN DEFAULT FALSE,
            released_at TIMESTAMPTZ,
            released_by UUID,
            is_deleted BOOLEAN DEFAULT FALSE,
            deleted_at TIMESTAMPTZ,
            deleted_by UUID,
            created_at TIMESTAMPTZ DEFAULT NOW(),
            updated_at TIMESTAMPTZ DEFAULT NOW(),
            PRIMARY KEY (id, tenant_id)
        ) PARTITION BY HASH (tenant_id)
    """)

    # Create partitions
    for i in range(4):
        op.execute(f"""
            CREATE TABLE revenue_schedules_p{i}
            PARTITION OF revenue_schedules
            FOR VALUES WITH (modulus 4, remainder {i})
        """)

    # Create indexes
    op.execute("CREATE INDEX ix_schedule_contract ON revenue_schedules (rc_id, tenant_id)")
    op.execute("CREATE INDEX ix_schedule_pob ON revenue_schedules (pob_id, tenant_id)")
    op.execute("CREATE INDEX ix_schedule_period ON revenue_schedules (period_name, tenant_id)")

    # Enable RLS
    op.execute("ALTER TABLE revenue_schedules ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON revenue_schedules
        USING (tenant_id = current_tenant_id())
    """)

    # Add foreign key constraints after table creation
    op.create_foreign_key(
        "fk_revenue_schedules_rc",
        "revenue_schedules",
        "revenue_contracts",
        ["rc_id"],
        ["id"],
        ondelete="CASCADE"
    )
    op.create_foreign_key(
        "fk_revenue_schedules_pob",
        "revenue_schedules",
        "performance_obligations",
        ["pob_id"],
        ["id"],
        ondelete="CASCADE"
    )


def downgrade() -> None:
    op.execute("DROP TABLE IF EXISTS revenue_schedules CASCADE")
    op.drop_table("performance_obligations")
    op.drop_table("revenue_contract_lines")
    op.drop_table("revenue_contracts")