"""
Policy configuration models.
Tables: rc_grouping_templates, pob_templates, pob_assignment_rules,
        ssp_configurations, ssp_catalog, vc_rules, contract_modification_rules,
        revenue_holds, revenue_approval_rules, forecast_templates
"""

from datetime import date, datetime
from decimal import Decimal
from enum import Enum
from typing import Any, Dict, List, Optional
from uuid import UUID

from sqlalchemy import Boolean, Date, DateTime, Enum as SAEnum, Integer, String, Text, JSON
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.schema import Index

from .base import TenantBase, GUID


# ============================================================================
# ENUMS
# ============================================================================

class GroupingLogic(str, Enum):
    """RC grouping logic types."""
    EXACT_MATCH = "EXACT_MATCH"
    PARTIAL_MATCH = "PARTIAL_MATCH"
    CUSTOM_RULE = "CUSTOM_RULE"


class ContractType(str, Enum):
    """Contract types for grouping."""
    SUBSCRIPTION = "SUBSCRIPTION"
    ONE_TIME = "ONE_TIME"
    USAGE = "USAGE"
    HYBRID = "HYBRID"


class POBType(str, Enum):
    """Performance obligation types."""
    SUBSCRIPTION = "SUBSCRIPTION"
    LICENSE_PERPETUAL = "LICENSE_PERPETUAL"
    PROFESSIONAL_SERVICES = "PROFESSIONAL_SERVICES"
    HARDWARE = "HARDWARE"
    SUPPORT = "SUPPORT"
    USAGE_CONSUMPTION = "USAGE_CONSUMPTION"
    USAGE_RATABLE = "USAGE_RATABLE"
    MATERIAL_RIGHT = "MATERIAL_RIGHT"


class RecognitionMethod(str, Enum):
    """Revenue recognition methods."""
    STRAIGHT_LINE = "STRAIGHT_LINE"
    MILESTONE = "MILESTONE"
    USAGE_BASED = "USAGE_BASED"
    POINT_IN_TIME = "POINT_IN_TIME"
    RATABLE_WITH_VC = "RATABLE_WITH_VC"
    IMMEDIATE = "IMMEDIATE"


class RecognitionBasis(str, Enum):
    """Recognition basis."""
    OVER_TIME = "OVER_TIME"
    POINT_IN_TIME = "POINT_IN_TIME"


class TermSource(str, Enum):
    """Term source for recognition."""
    CONTRACT_LINE = "CONTRACT_LINE"
    FIXED = "FIXED"
    NONE = "NONE"


class SSPMethod(str, Enum):
    """SSP derivation methods."""
    DIRECT_UPLOAD = "DIRECT_UPLOAD"
    FORMULA = "FORMULA"
    ANALYZER = "ANALYZER"


class ResidualMethod(str, Enum):
    """Residual SSP methods."""
    OBSERVABLE_PRICE = "OBSERVABLE_PRICE"
    ESTIMATED = "ESTIMATED"


class VCType(str, Enum):
    """Variable consideration types."""
    DISCOUNT = "DISCOUNT"
    REFUND = "REFUND"
    REBATE = "REBATE"
    PENALTY = "PENALTY"
    PRICE_CONCESSION = "PRICE_CONCESSION"
    CONSUMPTION_ADJUSTMENT = "CONSUMPTION_ADJUSTMENT"
    CUSTOM = "CUSTOM"


class EstimationMethod(str, Enum):
    """VC estimation methods."""
    MOST_LIKELY_AMOUNT = "MOST_LIKELY_AMOUNT"
    EXPECTED_VALUE = "EXPECTED_VALUE"


class ConstraintMethod(str, Enum):
    """VC constraint methods."""
    PROBABLE = "PROBABLE"
    HIGHLY_PROBABLE = "HIGHLY_PROBABLE"


class ModificationType(str, Enum):
    """Contract modification types."""
    UPGRADE = "UPGRADE"
    DOWNGRADE = "DOWNGRADE"
    ADD_ON = "ADD_ON"
    CANCELLATION = "CANCELLATION"
    RENEWAL = "RENEWAL"
    EXTENSION = "EXTENSION"
    PRICE_CHANGE = "PRICE_CHANGE"


class AccountingMethod(str, Enum):
    """Modification accounting methods."""
    PROSPECTIVE = "PROSPECTIVE"
    CUMULATIVE_CATCH_UP = "CUMULATIVE_CATCH_UP"
    FULL_RETROSPECTIVE = "FULL_RETROSPECTIVE"


class HoldLevel(str, Enum):
    """Hold levels."""
    RC = "RC"
    POB = "POB"
    LINE = "LINE"


class ApprovalType(str, Enum):
    """Approval types."""
    REVENUE_RELEASE = "REVENUE_RELEASE"
    MJE = "MJE"
    HOLD_RELEASE = "HOLD_RELEASE"


class ForecastType(str, Enum):
    """Forecast types."""
    REVENUE = "REVENUE"
    BILLING = "BILLING"
    BOOKINGS = "BOOKINGS"


class CalculationMethod(str, Enum):
    """Forecast calculation methods."""
    SCHEDULED = "SCHEDULED"
    EVENT_DRIVEN = "EVENT_DRIVEN"


# ============================================================================
# POLICY TABLES
# ============================================================================

class RCGroupingTemplate(TenantBase):
    """
    Revenue Contract grouping templates.
    Defines rules for grouping transactions into RCs.
    """
    __tablename__ = "rc_grouping_templates"
    __table_args__ = (
        Index("ix_rc_grouping_tenant_active", "tenant_id", "is_active"),
    )

    template_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Template name",
    )
    grouping_keys: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        doc="JSON array of grouping keys (e.g., customer_id, contract_date)",
    )
    grouping_logic: Mapped[GroupingLogic] = mapped_column(
        SAEnum(GroupingLogic),
        default=GroupingLogic.EXACT_MATCH,
        doc="Grouping logic type",
    )
    include_amendments: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Include amendments in grouping",
    )
    include_credit_memos: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Include credit memos in grouping",
    )
    contract_type: Mapped[ContractType] = mapped_column(
        SAEnum(ContractType),
        default=ContractType.SUBSCRIPTION,
        doc="Contract type for this template",
    )
    is_default: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is the default template",
    )
    priority_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        doc="Priority order for template application",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether template is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Template description",
    )


class POBTemplate(TenantBase):
    """
    Performance Obligation templates.
    Defines recognition methods for different POB types.
    """
    __tablename__ = "pob_templates"
    __table_args__ = (
        Index("ix_pob_templates_tenant_active", "tenant_id", "is_active"),
    )

    template_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Template code (unique within tenant)",
    )
    template_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Template name",
    )
    pob_type: Mapped[POBType] = mapped_column(
        SAEnum(POBType),
        nullable=False,
        doc="POB type",
    )
    recognition_method: Mapped[RecognitionMethod] = mapped_column(
        SAEnum(RecognitionMethod),
        nullable=False,
        doc="Recognition method",
    )
    recognition_basis: Mapped[RecognitionBasis] = mapped_column(
        SAEnum(RecognitionBasis),
        default=RecognitionBasis.OVER_TIME,
        doc="Recognition basis",
    )
    term_source: Mapped[TermSource] = mapped_column(
        SAEnum(TermSource),
        default=TermSource.CONTRACT_LINE,
        doc="Term source",
    )
    cost_template_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Associated cost template ID",
    )
    is_allocatable: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether this POB participates in allocation",
    )
    is_seed_pob: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is a seed POB for residual allocation",
    )
    vc_types_enabled: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Enabled VC types for this template",
    )
    offset_accounting_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether offset accounting is enabled",
    )
    second_level_allocation_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether second-level allocation is enabled",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether template is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Template description",
    )


class POBAssignmentRule(TenantBase):
    """
    POB assignment rules.
    Maps products to POB templates based on conditions.
    """
    __tablename__ = "pob_assignment_rules"
    __table_args__ = (
        Index("ix_pob_rules_tenant_active", "tenant_id", "is_active"),
    )

    rule_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Rule name",
    )
    priority_order: Mapped[int] = mapped_column(
        Integer,
        default=0,
        doc="Priority order (lower = higher priority)",
    )
    condition_field: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Field to evaluate (product_category/item_number/product_family/custom)",
    )
    condition_operator: Mapped[str] = mapped_column(
        String(20),
        nullable=False,
        doc="Operator (EQUALS/CONTAINS/STARTS_WITH/REGEX/IN_LIST)",
    )
    condition_value: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="Value to match",
    )
    pob_template_id: Mapped[UUID] = mapped_column(
        GUID,
        nullable=False,
        doc="POB template to assign when condition matches",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether rule is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Rule description",
    )


class SSPConfiguration(TenantBase):
    """
    SSP (Standalone Selling Price) configuration.
    Defines SSP derivation methods and hierarchy.
    """
    __tablename__ = "ssp_configurations"
    __table_args__ = (
        Index("ix_ssp_config_tenant_active", "tenant_id", "is_active"),
    )

    config_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Configuration name",
    )
    ssp_method: Mapped[SSPMethod] = mapped_column(
        SAEnum(SSPMethod),
        nullable=False,
        doc="SSP derivation method",
    )
    ssp_hierarchy: Mapped[Dict[str, Any]] = mapped_column(
        JSON,
        nullable=False,
        doc="SSP hierarchy configuration",
    )
    residual_ssp_enabled: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether residual SSP is enabled",
    )
    residual_method: Mapped[Optional[ResidualMethod]] = mapped_column(
        SAEnum(ResidualMethod),
        nullable=True,
        doc="Residual SSP method",
    )
    catalog_item_id: Mapped[Optional[UUID]] = mapped_column(
        GUID,
        nullable=True,
        doc="Associated catalog item ID",
    )
    obligation_type: Mapped[Optional[str]] = mapped_column(
        String(100),
        nullable=True,
        doc="Obligation type this applies to",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether configuration is active",
    )


class SSPCatalog(TenantBase):
    """
    SSP Catalog with prices.
    Stores floor/midpoint/ceiling prices for items.
    """
    __tablename__ = "ssp_catalog"
    __table_args__ = (
        Index("ix_ssp_catalog_item", "item_identifier", "tenant_id"),
        Index("ix_ssp_catalog_dates", "effective_start_date", "effective_end_date"),
    )

    item_identifier: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Item identifier/SKU",
    )
    item_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Item name",
    )
    obligation_type: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Associated obligation type",
    )
    currency_code: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Currency code",
    )
    effective_start_date: Mapped[date] = mapped_column(
        Date,
        nullable=False,
        doc="Effective start date",
    )
    effective_end_date: Mapped[Optional[date]] = mapped_column(
        Date,
        nullable=True,
        doc="Effective end date",
    )
    ssp_floor: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="SSP floor price",
    )
    ssp_midpoint: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="SSP midpoint price",
    )
    ssp_ceiling: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="SSP ceiling price",
    )
    ssp_method: Mapped[str] = mapped_column(
        String(50),
        default="MANUAL",
        doc="Method used to derive SSP (MEDIAN/REGRESSION/MANUAL)",
    )
    confidence_score: Mapped[Optional[Decimal]] = mapped_column(
        nullable=True,
        doc="Confidence score (R²) for regression-derived SSP",
    )
    sample_size: Mapped[Optional[int]] = mapped_column(
        Integer,
        nullable=True,
        doc="Sample size used for SSP calculation",
    )
    last_calibrated_at: Mapped[Optional[datetime]] = mapped_column(
        DateTime(timezone=True),
        nullable=True,
        doc="Last calibration timestamp",
    )
    version: Mapped[int] = mapped_column(
        Integer,
        default=1,
        doc="Version number",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether catalog entry is active",
    )


class VCRule(TenantBase):
    """
    Variable Consideration rules.
    Defines VC estimation and constraint methods.
    """
    __tablename__ = "vc_rules"
    __table_args__ = (
        Index("ix_vc_rules_tenant_active", "tenant_id", "is_active"),
    )

    rule_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Rule name",
    )
    vc_type: Mapped[VCType] = mapped_column(
        SAEnum(VCType),
        nullable=False,
        doc="VC type",
    )
    estimation_method: Mapped[EstimationMethod] = mapped_column(
        SAEnum(EstimationMethod),
        nullable=False,
        doc="Estimation method",
    )
    constraint_method: Mapped[ConstraintMethod] = mapped_column(
        SAEnum(ConstraintMethod),
        default=ConstraintMethod.HIGHLY_PROBABLE,
        doc="Constraint method",
    )
    formula_expression: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Formula expression for VC calculation",
    )
    pob_template_ids: Mapped[Optional[List[str]]] = mapped_column(
        JSON,
        nullable=True,
        doc="Associated POB template IDs",
    )
    applies_to: Mapped[str] = mapped_column(
        String(20),
        default="LINE",
        doc="Applies to level (LINE/POB/CONTRACT)",
    )
    timing: Mapped[str] = mapped_column(
        String(20),
        default="BOOKING",
        doc="Timing (BOOKING/BILLING/PERIOD_END)",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether rule is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Rule description",
    )


class ContractModificationRule(TenantBase):
    """
    Contract modification rules.
    Defines accounting treatment for contract changes.
    """
    __tablename__ = "contract_modification_rules"
    __table_args__ = (
        Index("ix_mod_rules_tenant_active", "tenant_id", "is_active"),
    )

    rule_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Rule name",
    )
    modification_type: Mapped[ModificationType] = mapped_column(
        SAEnum(ModificationType),
        nullable=False,
        doc="Modification type",
    )
    accounting_method: Mapped[AccountingMethod] = mapped_column(
        SAEnum(AccountingMethod),
        default=AccountingMethod.PROSPECTIVE,
        doc="Accounting method",
    )
    creates_new_rc: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether modification creates a new RC",
    )
    retain_ssp: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether to retain original SSP",
    )
    reallocate_on_mod: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether to reallocate on modification",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether rule is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Rule description",
    )


class RevenueHold(TenantBase):
    """
    Revenue hold definitions.
    Defines system and user holds that prevent recognition.
    """
    __tablename__ = "revenue_holds"
    __table_args__ = (
        Index("ix_revenue_holds_tenant_active", "tenant_id", "is_active"),
    )

    hold_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Hold name",
    )
    hold_code: Mapped[str] = mapped_column(
        String(50),
        nullable=False,
        doc="Unique hold code",
    )
    hold_level: Mapped[HoldLevel] = mapped_column(
        SAEnum(HoldLevel),
        nullable=False,
        doc="Level at which hold applies (RC/POB/LINE)",
    )
    hold_reason: Mapped[str] = mapped_column(
        Text,
        nullable=False,
        doc="Reason for hold",
    )
    auto_release_condition: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Condition for auto-release",
    )
    requires_approval: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether approval is required for release",
    )
    is_system_hold: Mapped[bool] = mapped_column(
        Boolean,
        default=False,
        doc="Whether this is a system-defined hold",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether hold is active",
    )


class RevenueApprovalRule(TenantBase):
    """
    Revenue approval rules.
    Defines approval requirements and thresholds.
    """
    __tablename__ = "revenue_approval_rules"
    __table_args__ = (
        Index("ix_approval_rules_tenant_active", "tenant_id", "is_active"),
    )

    rule_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Rule name",
    )
    approval_type: Mapped[ApprovalType] = mapped_column(
        SAEnum(ApprovalType),
        nullable=False,
        doc="Approval type",
    )
    threshold_amount: Mapped[Decimal] = mapped_column(
        nullable=False,
        doc="Amount threshold requiring approval",
    )
    threshold_currency: Mapped[str] = mapped_column(
        String(3),
        default="USD",
        doc="Threshold currency",
    )
    approver_role: Mapped[str] = mapped_column(
        String(100),
        nullable=False,
        doc="Role required to approve",
    )
    approval_levels: Mapped[int] = mapped_column(
        Integer,
        default=1,
        doc="Number of approval levels",
    )
    escalation_days: Mapped[int] = mapped_column(
        Integer,
        default=3,
        doc="Days before escalation",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether rule is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Rule description",
    )


class ForecastTemplate(TenantBase):
    """
    Forecast templates.
    Defines forecast generation rules.
    """
    __tablename__ = "forecast_templates"
    __table_args__ = (
        Index("ix_forecast_tenant_active", "tenant_id", "is_active"),
    )

    template_name: Mapped[str] = mapped_column(
        String(255),
        nullable=False,
        doc="Template name",
    )
    forecast_type: Mapped[ForecastType] = mapped_column(
        SAEnum(ForecastType),
        nullable=False,
        doc="Forecast type (REVENUE/BILLING/BOOKINGS)",
    )
    calculation_method: Mapped[CalculationMethod] = mapped_column(
        SAEnum(CalculationMethod),
        default=CalculationMethod.SCHEDULED,
        doc="Calculation method",
    )
    period_count: Mapped[int] = mapped_column(
        Integer,
        default=12,
        doc="Number of periods to forecast",
    )
    include_backlog: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether to include backlog",
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        default=True,
        doc="Whether template is active",
    )
    description: Mapped[Optional[str]] = mapped_column(
        Text,
        nullable=True,
        doc="Template description",
    )