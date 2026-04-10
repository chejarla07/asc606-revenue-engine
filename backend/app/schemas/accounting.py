"""
Pydantic v2 schemas for Accounting models.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Optional
from uuid import UUID

from pydantic import BaseModel, Field

from .base import BaseCreateSchema, BaseResponseSchema


# ============================================================================
# Journal Entry
# ============================================================================

class JournalEntryLineBase(BaseModel):
    """Base schema for journal entry line."""
    line_number: int = Field(..., ge=1)
    account_code: str
    account_name: str
    debit_amount: Optional[Decimal] = Field(default=None, ge=0)
    credit_amount: Optional[Decimal] = Field(default=None, ge=0)
    currency_code: str = Field(default="USD")
    rc_id: Optional[UUID] = None
    pob_id: Optional[UUID] = None
    description: Optional[str] = None


class JournalEntryLineCreate(JournalEntryLineBase):
    """Schema for creating journal entry line."""
    pass


class JournalEntryBase(BaseModel):
    """Base schema for journal entry."""
    journal_number: str = Field(..., min_length=1, max_length=50)
    period_name: str = Field(..., min_length=1, max_length=20)
    journal_type: str
    functional_currency: str = Field(default="USD", min_length=3, max_length=3)
    description: Optional[str] = None


class JournalEntryCreate(JournalEntryBase, BaseCreateSchema):
    """Schema for creating journal entry."""
    lines: List[JournalEntryLineCreate] = Field(..., min_length=2)


class JournalEntryUpdate(BaseModel):
    """Schema for updating journal entry."""
    description: Optional[str] = None
    lines: Optional[List[JournalEntryLineCreate]] = None


class JournalEntryLineResponse(JournalEntryLineBase, BaseResponseSchema):
    """Schema for journal entry line response."""
    id: UUID
    accounting_type_id: Optional[UUID] = None


class JournalEntryResponse(JournalEntryBase, BaseResponseSchema):
    """Schema for journal entry response."""
    id: UUID
    org_id: UUID
    status: str
    total_debits: Decimal
    total_credits: Decimal
    created_at: datetime
    lines: List[JournalEntryLineResponse] = []


# ============================================================================
# Accounting Segment
# ============================================================================

class AccountingSegmentBase(BaseModel):
    """Base schema for accounting segment."""
    segment_number: int = Field(..., ge=1, le=10)
    segment_name: str = Field(..., min_length=1, max_length=100)
    segment_type: str
    segment_length: int = Field(..., ge=1, le=50)
    is_required: bool = True
    valid_values: Optional[List[str]] = None


class AccountingSegmentCreate(AccountingSegmentBase, BaseCreateSchema):
    """Schema for creating accounting segment."""
    pass


class AccountingSegmentResponse(AccountingSegmentBase, BaseResponseSchema):
    """Schema for accounting segment response."""
    id: UUID
    org_id: UUID


# ============================================================================
# Billing Dimension
# ============================================================================

class BillingDimensionBase(BaseModel):
    """Base schema for billing dimension."""
    dimension_code: str = Field(..., min_length=1, max_length=50)
    dimension_name: str = Field(..., min_length=1, max_length=255)
    dimension_type: str
    is_active: bool = True


class BillingDimensionCreate(BillingDimensionBase, BaseCreateSchema):
    """Schema for creating billing dimension."""
    pass


class BillingDimensionResponse(BillingDimensionBase, BaseResponseSchema):
    """Schema for billing dimension response."""
    id: UUID