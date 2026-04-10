"""Initial schema - System configuration tables

Revision ID: 001
Create Date: 2024-01-15
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY, INET


# revision identifiers
revision: str = "001"
down_revision: Union[str, None] = None
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # Enable required extensions
    op.execute("CREATE EXTENSION IF NOT EXISTS \"uuid-ossp\"")
    op.execute("CREATE EXTENSION IF NOT EXISTS \"pgcrypto\"")

    # Create tenant context function for RLS
    op.execute("""
        CREATE OR REPLACE FUNCTION set_tenant_context(tenant_id UUID)
        RETURNS VOID AS $$
        BEGIN
            EXECUTE format('SET app.current_tenant = %L', tenant_id::text);
        END;
        $$ LANGUAGE plpgsql SECURITY DEFINER;
    """)

    op.execute("""
        CREATE OR REPLACE FUNCTION current_tenant_id()
        RETURNS UUID AS $$
        BEGIN
            RETURN NULLIF(current_setting('app.current_tenant', TRUE), '')::UUID;
        END;
        $$ LANGUAGE plpgsql STABLE;
    """)

    # Create immutable audit log trigger function
    op.execute("""
        CREATE OR REPLACE FUNCTION prevent_audit_log_modification()
        RETURNS TRIGGER AS $$
        BEGIN
            RAISE EXCEPTION 'Audit log cannot be modified';
        END;
        $$ LANGUAGE plpgsql;
    """)

    # ============================================
    # TENANTS TABLE
    # ============================================
    op.create_table(
        "tenants",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("name", sa.String(255), nullable=False),
        sa.Column("code", sa.String(50), unique=True, nullable=False),
        sa.Column("status", sa.String(20), default="active"),
        sa.Column("config", JSONB),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_tenants_code", "tenants", ["code"])
    op.create_index("ix_tenants_status", "tenants", ["status"])

    # ============================================
    # ACCOUNTING CALENDAR
    # ============================================
    op.create_table(
        "accounting_calendar",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("period_name", sa.String(20), nullable=False),
        sa.Column("org_id", sa.String(50), nullable=False),
        sa.Column("period_start_date", sa.Date, nullable=False),
        sa.Column("period_end_date", sa.Date, nullable=False),
        sa.Column("period_status", sa.String(20), default="FUTURE"),
        sa.Column("period_type", sa.String(20), default="MONTH"),
        sa.Column("fiscal_year", sa.Integer, nullable=False),
        sa.Column("fiscal_quarter", sa.Integer, nullable=False),
        sa.Column("is_adjustment_period", sa.Boolean, default=False),
        sa.Column("closed_by", UUID(as_uuid=True)),
        sa.Column("closed_at", sa.DateTime(timezone=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_accounting_calendar_period", "accounting_calendar", ["period_name", "org_id"])
    op.create_unique_constraint("uq_period_org", "accounting_calendar", ["period_name", "org_id"])

    # ============================================
    # CURRENCIES
    # ============================================
    op.create_table(
        "currencies",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("currency_code", sa.String(3), unique=True, nullable=False),
        sa.Column("currency_name", sa.String(100), nullable=False),
        sa.Column("decimal_places", sa.Integer, default=2),
        sa.Column("is_functional", sa.Boolean, default=False),
        sa.Column("is_reporting", sa.Boolean, default=False),
        sa.Column("is_transactional", sa.Boolean, default=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ============================================
    # FX RATES
    # ============================================
    op.create_table(
        "fx_rates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("from_currency", sa.String(3), nullable=False),
        sa.Column("to_currency", sa.String(3), nullable=False),
        sa.Column("rate_date", sa.Date, nullable=False),
        sa.Column("spot_rate", sa.Numeric(18, 10), nullable=False),
        sa.Column("average_rate", sa.Numeric(18, 10)),
        sa.Column("rate_type", sa.String(20), default="SPOT"),
        sa.Column("source_system", sa.String(50), default="MANUAL"),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_unique_constraint("uq_fx_rate", "fx_rates", ["from_currency", "to_currency", "rate_date", "rate_type"])
    op.create_index("ix_fx_rates_date", "fx_rates", ["rate_date"])

    # ============================================
    # ORGANIZATIONS
    # ============================================
    op.create_table(
        "organizations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("org_code", sa.String(50), nullable=False),
        sa.Column("org_name", sa.String(255), nullable=False),
        sa.Column("legal_entity_id", sa.String(100)),
        sa.Column("parent_org_id", UUID(as_uuid=True)),
        sa.Column("functional_currency", sa.String(3), default="USD"),
        sa.Column("reporting_currency", sa.String(3), default="USD"),
        sa.Column("gl_system", sa.String(20), default="OTHER"),
        sa.Column("gl_segment_mapping", JSONB),
        sa.Column("timezone", sa.String(50), default="UTC"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_organizations_tenant", "organizations", ["tenant_id"])
    op.create_index("ix_organizations_code", "organizations", ["org_code", "tenant_id"])

    # Enable RLS on organizations
    op.execute("ALTER TABLE organizations ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON organizations
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # USERS
    # ============================================
    op.create_table(
        "users",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("username", sa.String(100), nullable=False),
        sa.Column("email", sa.String(255), nullable=False),
        sa.Column("full_name", sa.String(255), nullable=False),
        sa.Column("hashed_password", sa.String(255), nullable=False),
        sa.Column("role", sa.String(50), default="READ_ONLY"),
        sa.Column("org_ids", ARRAY(sa.String)),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("mfa_enabled", sa.Boolean, default=False),
        sa.Column("last_login_at", sa.DateTime(timezone=True)),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_unique_constraint("uq_user_email_tenant", "users", ["email", "tenant_id"])
    op.create_index("ix_users_email", "users", ["email"])
    op.create_index("ix_users_tenant", "users", ["tenant_id"])

    # Enable RLS on users
    op.execute("ALTER TABLE users ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON users
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # USER ROLES PERMISSIONS
    # ============================================
    op.create_table(
        "user_roles_permissions",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("role_name", sa.String(50), nullable=False),
        sa.Column("resource", sa.String(50), nullable=False),
        sa.Column("action", sa.String(20), nullable=False),
        sa.Column("is_allowed", sa.Boolean, default=True),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_unique_constraint("uq_role_permission", "user_roles_permissions", ["role_name", "resource", "action"])

    # ============================================
    # ACCOUNTING TYPES
    # ============================================
    op.create_table(
        "accounting_types",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("type_code", sa.String(20), unique=True, nullable=False),
        sa.Column("type_name", sa.String(100), nullable=False),
        sa.Column("normal_balance", sa.String(10), nullable=False),
        sa.Column("account_segment_1", sa.String(50)),
        sa.Column("account_segment_2", sa.String(50)),
        sa.Column("account_segment_3", sa.String(50)),
        sa.Column("account_segment_4", sa.String(50)),
        sa.Column("account_segment_5", sa.String(50)),
        sa.Column("account_segment_6", sa.String(50)),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )

    # ============================================
    # BOOKS
    # ============================================
    op.create_table(
        "books",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("book_name", sa.String(50), unique=True, nullable=False),
        sa.Column("book_type", sa.String(20), default="Primary"),
        sa.Column("accounting_standard", sa.String(50), default="ASC_606"),
        sa.Column("currency", sa.String(3), default="USD"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )


def downgrade() -> None:
    # Drop tables in reverse order
    op.drop_table("books")
    op.drop_table("accounting_types")
    op.drop_table("user_roles_permissions")
    op.drop_table("users")
    op.drop_table("organizations")
    op.drop_table("fx_rates")
    op.drop_table("currencies")
    op.drop_table("accounting_calendar")
    op.drop_table("tenants")

    # Drop functions
    op.execute("DROP FUNCTION IF EXISTS current_tenant_id()")
    op.execute("DROP FUNCTION IF EXISTS set_tenant_context(UUID)")
    op.execute("DROP FUNCTION IF EXISTS prevent_audit_log_modification()")