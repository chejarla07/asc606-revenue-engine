"""Policy configuration tables

Revision ID: 002
Create Date: 2024-01-16
"""

from typing import Sequence, Union
from alembic import op
import sqlalchemy as sa
from sqlalchemy.dialects.postgresql import UUID, JSONB, ARRAY


revision: str = "002"
down_revision: Union[str, None] = "001"
branch_labels: Union[str, Sequence[str], None] = None
depends_on: Union[str, Sequence[str], None] = None


def upgrade() -> None:
    # ============================================
    # RC GROUPING TEMPLATES
    # ============================================
    op.create_table(
        "rc_grouping_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("template_name", sa.String(255), nullable=False),
        sa.Column("grouping_keys", JSONB, nullable=False),
        sa.Column("grouping_logic", sa.String(50), default="EXACT_MATCH"),
        sa.Column("include_amendments", sa.Boolean, default=True),
        sa.Column("include_credit_memos", sa.Boolean, default=True),
        sa.Column("contract_type", sa.String(50), default="SUBSCRIPTION"),
        sa.Column("is_default", sa.Boolean, default=False),
        sa.Column("priority_order", sa.Integer, default=0),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_rc_grouping_tenant_active", "rc_grouping_templates", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE rc_grouping_templates ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON rc_grouping_templates
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # POB TEMPLATES
    # ============================================
    op.create_table(
        "pob_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("template_code", sa.String(50), nullable=False),
        sa.Column("template_name", sa.String(255), nullable=False),
        sa.Column("pob_type", sa.String(50), nullable=False),
        sa.Column("recognition_method", sa.String(50), nullable=False),
        sa.Column("recognition_basis", sa.String(50), default="OVER_TIME"),
        sa.Column("term_source", sa.String(50), default="CONTRACT_LINE"),
        sa.Column("cost_template_id", UUID(as_uuid=True)),
        sa.Column("is_allocatable", sa.Boolean, default=True),
        sa.Column("is_seed_pob", sa.Boolean, default=False),
        sa.Column("vc_types_enabled", ARRAY(sa.String)),
        sa.Column("offset_accounting_enabled", sa.Boolean, default=False),
        sa.Column("second_level_allocation_enabled", sa.Boolean, default=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_pob_templates_tenant_active", "pob_templates", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE pob_templates ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON pob_templates
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # POB ASSIGNMENT RULES
    # ============================================
    op.create_table(
        "pob_assignment_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("rule_name", sa.String(255), nullable=False),
        sa.Column("priority_order", sa.Integer, default=0),
        sa.Column("condition_field", sa.String(100), nullable=False),
        sa.Column("condition_operator", sa.String(20), nullable=False),
        sa.Column("condition_value", sa.Text, nullable=False),
        sa.Column("pob_template_id", UUID(as_uuid=True), nullable=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_pob_rules_tenant_active", "pob_assignment_rules", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE pob_assignment_rules ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON pob_assignment_rules
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # SSP CONFIGURATIONS
    # ============================================
    op.create_table(
        "ssp_configurations",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("config_name", sa.String(255), nullable=False),
        sa.Column("ssp_method", sa.String(50), nullable=False),
        sa.Column("ssp_hierarchy", JSONB, nullable=False),
        sa.Column("residual_ssp_enabled", sa.Boolean, default=False),
        sa.Column("residual_method", sa.String(50)),
        sa.Column("catalog_item_id", UUID(as_uuid=True)),
        sa.Column("obligation_type", sa.String(100)),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_ssp_config_tenant_active", "ssp_configurations", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE ssp_configurations ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON ssp_configurations
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # SSP CATALOG
    # ============================================
    op.create_table(
        "ssp_catalog",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("item_identifier", sa.String(255), nullable=False),
        sa.Column("item_name", sa.String(255), nullable=False),
        sa.Column("obligation_type", sa.String(100), nullable=False),
        sa.Column("currency_code", sa.String(3), default="USD"),
        sa.Column("effective_start_date", sa.Date, nullable=False),
        sa.Column("effective_end_date", sa.Date),
        sa.Column("ssp_floor", sa.Numeric(28, 10), nullable=False),
        sa.Column("ssp_midpoint", sa.Numeric(28, 10), nullable=False),
        sa.Column("ssp_ceiling", sa.Numeric(28, 10), nullable=False),
        sa.Column("ssp_method", sa.String(50), default="MANUAL"),
        sa.Column("confidence_score", sa.Numeric(5, 4)),
        sa.Column("sample_size", sa.Integer),
        sa.Column("last_calibrated_at", sa.DateTime(timezone=True)),
        sa.Column("version", sa.Integer, default=1),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_ssp_catalog_item", "ssp_catalog", ["item_identifier", "tenant_id"])
    op.create_index("ix_ssp_catalog_dates", "ssp_catalog", ["effective_start_date", "effective_end_date"])

    # Enable RLS
    op.execute("ALTER TABLE ssp_catalog ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON ssp_catalog
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # VC RULES
    # ============================================
    op.create_table(
        "vc_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("rule_name", sa.String(255), nullable=False),
        sa.Column("vc_type", sa.String(50), nullable=False),
        sa.Column("estimation_method", sa.String(50), nullable=False),
        sa.Column("constraint_method", sa.String(50), default="HIGHLY_PROBABLE"),
        sa.Column("formula_expression", sa.Text),
        sa.Column("pob_template_ids", ARRAY(sa.String)),
        sa.Column("applies_to", sa.String(20), default="LINE"),
        sa.Column("timing", sa.String(20), default="BOOKING"),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_vc_rules_tenant_active", "vc_rules", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE vc_rules ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON vc_rules
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # CONTRACT MODIFICATION RULES
    # ============================================
    op.create_table(
        "contract_modification_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("rule_name", sa.String(255), nullable=False),
        sa.Column("modification_type", sa.String(50), nullable=False),
        sa.Column("accounting_method", sa.String(50), default="PROSPECTIVE"),
        sa.Column("creates_new_rc", sa.Boolean, default=False),
        sa.Column("retain_ssp", sa.Boolean, default=True),
        sa.Column("reallocate_on_mod", sa.Boolean, default=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_mod_rules_tenant_active", "contract_modification_rules", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE contract_modification_rules ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON contract_modification_rules
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # REVENUE HOLDS
    # ============================================
    op.create_table(
        "revenue_holds",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("hold_name", sa.String(255), nullable=False),
        sa.Column("hold_code", sa.String(50), nullable=False),
        sa.Column("hold_level", sa.String(20), nullable=False),
        sa.Column("hold_reason", sa.Text, nullable=False),
        sa.Column("auto_release_condition", sa.Text),
        sa.Column("requires_approval", sa.Boolean, default=False),
        sa.Column("is_system_hold", sa.Boolean, default=False),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_revenue_holds_tenant_active", "revenue_holds", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE revenue_holds ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON revenue_holds
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # REVENUE APPROVAL RULES
    # ============================================
    op.create_table(
        "revenue_approval_rules",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("rule_name", sa.String(255), nullable=False),
        sa.Column("approval_type", sa.String(50), nullable=False),
        sa.Column("threshold_amount", sa.Numeric(28, 10), nullable=False),
        sa.Column("threshold_currency", sa.String(3), default="USD"),
        sa.Column("approver_role", sa.String(100), nullable=False),
        sa.Column("approval_levels", sa.Integer, default=1),
        sa.Column("escalation_days", sa.Integer, default=3),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_approval_rules_tenant_active", "revenue_approval_rules", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE revenue_approval_rules ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON revenue_approval_rules
        USING (tenant_id = current_tenant_id())
    """)

    # ============================================
    # FORECAST TEMPLATES
    # ============================================
    op.create_table(
        "forecast_templates",
        sa.Column("id", UUID(as_uuid=True), primary_key=True),
        sa.Column("tenant_id", UUID(as_uuid=True), nullable=False),
        sa.Column("template_name", sa.String(255), nullable=False),
        sa.Column("forecast_type", sa.String(50), nullable=False),
        sa.Column("calculation_method", sa.String(50), default="SCHEDULED"),
        sa.Column("period_count", sa.Integer, default=12),
        sa.Column("include_backlog", sa.Boolean, default=True),
        sa.Column("is_active", sa.Boolean, default=True),
        sa.Column("description", sa.Text),
        sa.Column("is_deleted", sa.Boolean, default=False),
        sa.Column("deleted_at", sa.DateTime(timezone=True)),
        sa.Column("deleted_by", UUID(as_uuid=True)),
        sa.Column("created_at", sa.DateTime(timezone=True), server_default=sa.func.now()),
        sa.Column("updated_at", sa.DateTime(timezone=True), server_default=sa.func.now(), onupdate=sa.func.now()),
    )
    op.create_index("ix_forecast_tenant_active", "forecast_templates", ["tenant_id", "is_active"])

    # Enable RLS
    op.execute("ALTER TABLE forecast_templates ENABLE ROW LEVEL SECURITY")
    op.execute("""
        CREATE POLICY tenant_isolation_policy ON forecast_templates
        USING (tenant_id = current_tenant_id())
    """)


def downgrade() -> None:
    op.drop_table("forecast_templates")
    op.drop_table("revenue_approval_rules")
    op.drop_table("revenue_holds")
    op.drop_table("contract_modification_rules")
    op.drop_table("vc_rules")
    op.drop_table("ssp_catalog")
    op.drop_table("ssp_configurations")
    op.drop_table("pob_assignment_rules")
    op.drop_table("pob_templates")
    op.drop_table("rc_grouping_templates")