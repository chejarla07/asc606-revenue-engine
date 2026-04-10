"""
Pydantic v2 schemas for Policy models.
"""

from datetime import date
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from .base import BaseCreateSchema, BaseResponseSchema


# ============================================================================
# RC Grouping Template
# ============================================================================

class RCGroupingTemplateBase(BaseModel):
    """Base schema for RC grouping template."""
    template_name: str = Field(..., min_length=1, max_length=255)
    grouping_keys: List[str]
    grouping_logic: str = Field(default="EXACT_MATCH")
    include_amendments: bool = True
    include_credit_memos: bool = True
    contract_type: str = Field(default="SUBSCRIPTION")
    is_default: bool = False
    priority_order: int = Field(default=0, ge=0)
    description: Optional[str] = None


class RCGroupingTemplateCreate(RCGroupingTemplateBase, BaseCreateSchema):
    """Schema for creating RC grouping template."""
    pass


class RCGroupingTemplateUpdate(BaseModel):
    """Schema for updating RC grouping template."""
    template_name: Optional[str] = None
    grouping_keys: Optional[List[str]] = None
    grouping_logic: Optional[str] = None
    include_amendments: Optional[bool] = None
    include_credit_memos: Optional[bool] = None
    contract_type: Optional[str] = None
    is_default: Optional[bool] = None
    priority_order: Optional[int] = None
    is_active: Optional[bool] = None
    description: Optional[str] = None


class RCGroupingTemplateResponse(RCGroupingTemplateBase, BaseResponseSchema):
    """Schema for RC grouping template response."""
    id: UUID
    is_active: bool
    created_at: date


# ============================================================================
# POB Template
# ============================================================================

class POBTemplateBase(BaseModel):
    """Base schema for POB template."""
    template_code: str = Field(..., min_length=1, max_length=50)
    template_name: str = Field(..., min_length=1, max_length=255)
    pob_type: str
    recognition_method: str
    recognition_basis: str = Field(default="OVER_TIME")
    term_source: str = Field(default="CONTRACT_LINE")
    is_allocatable: bool = True
    is_seed_pob: bool = False
    vc_types_enabled: Optional[List[str]] = None
    description: Optional[str] = None


class POBTemplateCreate(POBTemplateBase, BaseCreateSchema):
    """Schema for creating POB template."""
    pass


class POBTemplateUpdate(BaseModel):
    """Schema for updating POB template."""
    template_name: Optional[str] = None
    pob_type: Optional[str] = None
    recognition_method: Optional[str] = None
    recognition_basis: Optional[str] = None
    term_source: Optional[str] = None
    is_allocatable: Optional[bool] = None
    is_seed_pob: Optional[bool] = None
    vc_types_enabled: Optional[List[str]] = None
    is_active: Optional[bool] = None
    description: Optional[str] = None


class POBTemplateResponse(POBTemplateBase, BaseResponseSchema):
    """Schema for POB template response."""
    id: UUID
    is_active: bool
    created_at: date


# ============================================================================
# POB Assignment Rule
# ============================================================================

class POBAssignmentRuleBase(BaseModel):
    """Base schema for POB assignment rule."""
    rule_name: str = Field(..., min_length=1, max_length=255)
    priority_order: int = Field(default=0, ge=0)
    condition_field: str
    condition_operator: str
    condition_value: str
    pob_template_id: UUID
    description: Optional[str] = None


class POBAssignmentRuleCreate(POBAssignmentRuleBase, BaseCreateSchema):
    """Schema for creating POB assignment rule."""
    pass


class POBAssignmentRuleResponse(POBAssignmentRuleBase, BaseResponseSchema):
    """Schema for POB assignment rule response."""
    id: UUID
    is_active: bool


# ============================================================================
# SSP Catalog
# ============================================================================

class SSPCatalogBase(BaseModel):
    """Base schema for SSP catalog entry."""
    item_identifier: str = Field(..., min_length=1, max_length=100)
    item_name: str = Field(..., min_length=1, max_length=255)
    obligation_type: str
    currency_code: str = Field(default="USD", min_length=3, max_length=3)
    effective_start_date: date
    effective_end_date: Optional[date] = None
    ssp_floor: Decimal = Field(..., ge=0)
    ssp_midpoint: Decimal = Field(..., ge=0)
    ssp_ceiling: Decimal = Field(..., ge=0)
    ssp_method: str = Field(default="MANUAL")
    confidence_score: Optional[Decimal] = None
    sample_size: Optional[int] = None


class SSPCatalogCreate(SSPCatalogBase, BaseCreateSchema):
    """Schema for creating SSP catalog entry."""
    pass


class SSPCatalogUpdate(BaseModel):
    """Schema for updating SSP catalog entry."""
    item_name: Optional[str] = None
    ssp_floor: Optional[Decimal] = None
    ssp_midpoint: Optional[Decimal] = None
    ssp_ceiling: Optional[Decimal] = None
    ssp_method: Optional[str] = None
    confidence_score: Optional[Decimal] = None
    effective_end_date: Optional[date] = None


class SSPCatalogResponse(SSPCatalogBase, BaseResponseSchema):
    """Schema for SSP catalog response."""
    id: UUID
    version: int
    is_active: bool
    created_at: date


# ============================================================================
# VC Rule
# ============================================================================

class VCRuleBase(BaseModel):
    """Base schema for VC rule."""
    rule_name: str = Field(..., min_length=1, max_length=255)
    vc_type: str
    estimation_method: str
    constraint_method: str
    formula_expression: Optional[str] = None
    pob_template_ids: Optional[List[UUID]] = None
    applies_to: Optional[str] = None
    timing: str = Field(default="PER_PERIOD")
    is_active: bool = True


class VCRuleCreate(VCRuleBase, BaseCreateSchema):
    """Schema for creating VC rule."""
    pass


class VCRuleResponse(VCRuleBase, BaseResponseSchema):
    """Schema for VC rule response."""
    id: UUID


# ============================================================================
# Revenue Hold
# ============================================================================

class RevenueHoldBase(BaseModel):
    """Base schema for revenue hold."""
    hold_name: str = Field(..., min_length=1, max_length=255)
    hold_code: str = Field(..., min_length=1, max_length=50)
    hold_level: str
    hold_reason: str
    auto_release_condition: Optional[str] = None
    requires_approval: bool = False
    is_system_hold: bool = False


class RevenueHoldCreate(RevenueHoldBase, BaseCreateSchema):
    """Schema for creating revenue hold."""
    pass


class RevenueHoldResponse(RevenueHoldBase, BaseResponseSchema):
    """Schema for revenue hold response."""
    id: UUID
    is_active: bool