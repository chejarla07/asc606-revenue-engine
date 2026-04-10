"""Pydantic v2 schemas for the Revenue Recognition Engine."""

from .base import (
    BaseCreateSchema,
    BaseUpdateSchema,
    BaseResponseSchema,
    PaginationParams,
    PaginatedResponse,
)
from .system import (
    AccountingCalendarCreate,
    AccountingCalendarUpdate,
    AccountingCalendarResponse,
    CurrencyCreate,
    CurrencyResponse,
    OrganizationCreate,
    OrganizationResponse,
    UserCreate,
    UserResponse,
)
from .policy import (
    RCGroupingTemplateCreate,
    RCGroupingTemplateResponse,
    POBTemplateCreate,
    POBTemplateResponse,
    SSPCatalogCreate,
    SSPCatalogResponse,
)
from .contracts import (
    RevenueContractCreate,
    RevenueContractUpdate,
    RevenueContractResponse,
    RevenueContractListResponse,
    PerformanceObligationCreate,
    PerformanceObligationResponse,
)
from .accounting import (
    JournalEntryCreate,
    JournalEntryResponse,
)

__all__ = [
    # Base
    "BaseCreateSchema",
    "BaseUpdateSchema",
    "BaseResponseSchema",
    "PaginationParams",
    "PaginatedResponse",
    # System
    "AccountingCalendarCreate",
    "AccountingCalendarUpdate",
    "AccountingCalendarResponse",
    "CurrencyCreate",
    "CurrencyResponse",
    "OrganizationCreate",
    "OrganizationResponse",
    "UserCreate",
    "UserResponse",
    # Policy
    "RCGroupingTemplateCreate",
    "RCGroupingTemplateResponse",
    "POBTemplateCreate",
    "POBTemplateResponse",
    "SSPCatalogCreate",
    "SSPCatalogResponse",
    # Contracts
    "RevenueContractCreate",
    "RevenueContractUpdate",
    "RevenueContractResponse",
    "RevenueContractListResponse",
    "PerformanceObligationCreate",
    "PerformanceObligationResponse",
    # Accounting
    "JournalEntryCreate",
    "JournalEntryResponse",
]