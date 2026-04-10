"""Transaction staging tables

Revision ID: 003
Create Date: 2024-01-17
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB


revision: str = "003"
down_revision: Union[str, None] = "002"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ============================================
    # STAGING TRANSACTIONS
    # ============================================
    op.create_table(
        "staging_transactions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("source_system", sa.String(50), nullable=False),
        sa.Column("source_transaction_id", sa.String(255), nullable=False),
        sa.Column("source_document_type", sa.String(50), nullable=False),
        sa.Column("raw_payload", JSONB, nullable=False),
        sa.Column("validation_status", sa.String(20), default="PENDING"),
        sa.Column("validation_errors", JSONB),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        sa.Column("batch_id", UUID(as_uuid=True)),
        sa.Column("retry_count", sa.Integer, default=0),
        sa.Column("error_message", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_staging_source_system", "staging_transactions", ["source_system", "tenant_id"])
    op.create_index("ix_staging_validation", "staging_transactions", ["validation_status", "tenant_id"])
    op.create_index("ix_staging_processed", "staging_transactions", ["processed_at", "tenant_id"])

    # Enable RLS
    op.execute("ALTER TABLE staging_transactions ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON staging_transactions
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # TRANSACTION LINES
    # ============================================
    op.create_table(
        "transaction_lines",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        # Source identification
        sa.Column("source_system", sa.String(50), nullable=False),
        sa.Column("source_transaction_id", sa.String(255), nullable=False),
        sa.Column("source_line_number", sa.Integer, nullable=False),
        # Document references
        sa.Column("document_type", sa.String(50), nullable=False),
        sa.Column("sales_order_number", sa.String(100)),
        sa.Column("sales_order_line_number", sa.Integer),
        # Customer information
        sa.Column("customer_number", sa.String(100), nullable=False),
        sa.Column("customer_name", sa.String(255), nullable=False),
        sa.Column("bill_to_country", sa.String(3)),
        # Product/Item information
        sa.Column("item_number", sa.String(255), nullable=False),
        sa.Column("item_description", sa.Text),
        sa.Column("product_category", sa.String(100)),
        sa.Column("product_family", sa.String(100)),
        # Business unit information
        sa.Column("business_unit", sa.String(100)),
        sa.Column("project_number", sa.String(100)),
        sa.Column("cost_center", sa.String(100)),
        # Date information
        sa.Column("transaction_date", sa.Date, nullable=False),
        sa.Column("revenue_start_date", sa.Date, nullable=False),
        sa.Column("revenue_end_date", sa.Date),
        # Amounts
        sa.Column("quantity", sa.Numeric(18, 4), nullable=False),
        sa.Column("unit_selling_price", sa.Numeric(28, 10), nullable=False),
        sa.Column("extended_selling_price", sa.Numeric(28, 10), nullable=False),
        sa.Column("list_price", sa.Numeric(28, 10)),
        sa.Column("discount_amount", sa.Numeric(28, 10)),
        sa.Column("discount_percentage", sa.Numeric(10, 6)),
        # Currency and FX
        sa.Column("currency_code", sa.String(3), default="USD"),
        sa.Column("functional_currency_code", sa.String(3), default="USD"),
        sa.Column("fx_rate", sa.Numeric(18, 10)),
        sa.Column("functional_amount", sa.Numeric(28, 10), nullable=False),
        # Contract value
        sa.Column("contract_value_committed", sa.Numeric(28, 10), nullable=False),
        # Amendment tracking
        sa.Column("is_amendment", sa.Boolean, default=False),
        sa.Column("amendment_type", sa.String(50)),
        sa.Column("original_line_id", UUID(as_uuid=True)),
        # RC grouping
        sa.Column("rc_grouping_key", sa.String(255)),
        # Line status
        sa.Column("line_status", sa.String(20), default="PENDING"),
        # Processing tracking
        sa.Column("staging_transaction_id", UUID(as_uuid=True)),
        sa.Column("processed_at", sa.DateTime(timezone=True)),
        # Additional metadata
        sa.Column("custom_fields", JSONB),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_txn_lines_source", "transaction_lines", ["source_system", "source_transaction_id", "tenant_id"])
    op.create_index("ix_txn_lines_customer", "transaction_lines", ["customer_number", "tenant_id"])
    op.create_index("ix_txn_lines_grouping", "transaction_lines", ["rc_grouping_key", "tenant_id"])
    op.create_index("ix_txn_lines_status", "transaction_lines", ["line_status", "tenant_id"])
    op.create_index("ix_txn_lines_dates", "transaction_lines", ["revenue_start_date", "revenue_end_date"])

    # Enable RLS
    op.execute("ALTER TABLE transaction_lines ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON transaction_lines
        USING (tenant_id = current_tenant_id())
    """)


def downgrade() -> None:
    op.drop_table("transaction_lines")
    op.drop_table("staging_transactions")