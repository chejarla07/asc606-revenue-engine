"""
Admin API Routes for System Configuration.

Provides endpoints for:
- Accounting Calendar management
- Currencies and FX rates
- Organizations
- Users and Roles
"""

from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.system import (
    AccountingCalendar,
    Currency,
    FXRate,
    Organization,
    User,
    UserRolePermission,
    AccountingType,
    Book,
    PeriodStatus,
    PeriodType,
    GLSystem,
    UserRole,
)

router = APIRouter(tags=["Administration"])


# ============================================================================
# ACCOUNTING CALENDAR
# ============================================================================

@router.get("/calendar", response_model=List[dict])
async def list_accounting_periods(
    fiscal_year: Optional[int] = Query(default=None),
    period_status: Optional[str] = Query(default=None),
    org_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List accounting calendar periods."""
    query = select(AccountingCalendar)

    if fiscal_year:
        query = query.where(AccountingCalendar.fiscal_year == fiscal_year)
    if period_status:
        query = query.where(AccountingCalendar.period_status == period_status)
    if org_id:
        query = query.where(AccountingCalendar.org_id == org_id)

    query = query.order_by(AccountingCalendar.period_start_date)

    result = await db.execute(query)
    periods = list(result.scalars().all())

    return [
        {
            "id": str(p.id),
            "period_name": p.period_name,
            "org_id": p.org_id,
            "period_start_date": p.period_start_date.isoformat(),
            "period_end_date": p.period_end_date.isoformat(),
            "period_status": p.period_status,
            "period_type": p.period_type,
            "fiscal_year": p.fiscal_year,
            "fiscal_quarter": p.fiscal_quarter,
            "is_adjustment_period": p.is_adjustment_period,
        }
        for p in periods
    ]


@router.post("/calendar", status_code=status.HTTP_201_CREATED)
async def create_accounting_period(
    period_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new accounting period."""
    period = AccountingCalendar(
        id=UUID(period_data.get("id")) if period_data.get("id") else UUID.uuid4(),
        period_name=period_data["period_name"],
        org_id=period_data["org_id"],
        period_start_date=date.fromisoformat(period_data["period_start_date"]),
        period_end_date=date.fromisoformat(period_data["period_end_date"]),
        period_status=period_data.get("period_status", "FUTURE"),
        period_type=period_data.get("period_type", "MONTH"),
        fiscal_year=period_data["fiscal_year"],
        fiscal_quarter=period_data["fiscal_quarter"],
        is_adjustment_period=period_data.get("is_adjustment_period", False),
    )

    db.add(period)
    await db.commit()

    return {"id": str(period.id), "message": "Period created successfully"}


@router.post("/calendar/{period_id}/open")
async def open_period(
    period_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Open an accounting period."""
    result = await db.execute(
        select(AccountingCalendar).where(AccountingCalendar.id == period_id)
    )
    period = result.scalar_one_or_none()

    if not period:
        raise HTTPException(status_code=404, detail="Period not found")

    if period.period_status != "FUTURE":
        raise HTTPException(status_code=400, detail="Only FUTURE periods can be opened")

    period.period_status = "OPEN"
    await db.commit()

    return {"message": f"Period {period.period_name} opened successfully"}


@router.post("/calendar/{period_id}/close")
async def close_period(
    period_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Close an accounting period."""
    result = await db.execute(
        select(AccountingCalendar).where(AccountingCalendar.id == period_id)
    )
    period = result.scalar_one_or_none()

    if not period:
        raise HTTPException(status_code=404, detail="Period not found")

    if period.period_status != "OPEN":
        raise HTTPException(status_code=400, detail="Only OPEN periods can be closed")

    # In production, would check for unreleased transactions, pending approvals, etc.
    period.period_status = "CLOSED"
    await db.commit()

    return {"message": f"Period {period.period_name} closed successfully"}


# ============================================================================
# CURRENCIES
# ============================================================================

@router.get("/currencies", response_model=List[dict])
async def list_currencies(
    is_functional: Optional[bool] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List configured currencies."""
    query = select(Currency).where(Currency.is_active == True)

    if is_functional is not None:
        query = query.where(Currency.is_functional == is_functional)

    result = await db.execute(query)
    currencies = list(result.scalars().all())

    return [
        {
            "id": str(c.id),
            "currency_code": c.currency_code,
            "currency_name": c.currency_name,
            "decimal_places": c.decimal_places,
            "is_functional": c.is_functional,
            "is_reporting": c.is_reporting,
            "is_transactional": c.is_transactional,
        }
        for c in currencies
    ]


@router.post("/currencies", status_code=status.HTTP_201_CREATED)
async def create_currency(
    currency_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new currency."""
    from uuid import uuid4

    currency = Currency(
        id=uuid4(),
        currency_code=currency_data["currency_code"],
        currency_name=currency_data["currency_name"],
        decimal_places=currency_data.get("decimal_places", 2),
        is_functional=currency_data.get("is_functional", False),
        is_reporting=currency_data.get("is_reporting", False),
        is_transactional=currency_data.get("is_transactional", True),
    )

    db.add(currency)
    await db.commit()

    return {"id": str(currency.id), "message": "Currency created successfully"}


# ============================================================================
# FX RATES
# ============================================================================

@router.get("/fx-rates", response_model=List[dict])
async def list_fx_rates(
    from_currency: Optional[str] = Query(default=None),
    to_currency: Optional[str] = Query(default=None),
    rate_date: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List FX rates."""
    query = select(FXRate)

    if from_currency:
        query = query.where(FXRate.from_currency == from_currency)
    if to_currency:
        query = query.where(FXRate.to_currency == to_currency)
    if rate_date:
        query = query.where(FXRate.rate_date == date.fromisoformat(rate_date))

    query = query.order_by(FXRate.rate_date.desc())

    result = await db.execute(query)
    rates = list(result.scalars().all())

    return [
        {
            "id": str(r.id),
            "from_currency": r.from_currency,
            "to_currency": r.to_currency,
            "rate_date": r.rate_date.isoformat(),
            "spot_rate": float(r.spot_rate),
            "average_rate": float(r.average_rate) if r.average_rate else None,
            "rate_type": r.rate_type,
            "source_system": r.source_system,
        }
        for r in rates
    ]


@router.post("/fx-rates", status_code=status.HTTP_201_CREATED)
async def create_fx_rate(
    rate_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new FX rate."""
    from uuid import uuid4
    from decimal import Decimal

    rate = FXRate(
        id=uuid4(),
        from_currency=rate_data["from_currency"],
        to_currency=rate_data["to_currency"],
        rate_date=date.fromisoformat(rate_data["rate_date"]),
        spot_rate=Decimal(str(rate_data["spot_rate"])),
        average_rate=Decimal(str(rate_data["average_rate"])) if rate_data.get("average_rate") else None,
        rate_type=rate_data.get("rate_type", "SPOT"),
        source_system=rate_data.get("source_system", "MANUAL"),
    )

    db.add(rate)
    await db.commit()

    return {"id": str(rate.id), "message": "FX rate created successfully"}


# ============================================================================
# ORGANIZATIONS
# ============================================================================

@router.get("/organizations", response_model=List[dict])
async def list_organizations(
    db: AsyncSession = Depends(get_session),
):
    """List organizations."""
    result = await db.execute(
        select(Organization).where(Organization.is_deleted == False)
    )
    orgs = list(result.scalars().all())

    return [
        {
            "id": str(o.id),
            "org_code": o.org_code,
            "org_name": o.org_name,
            "legal_entity_id": o.legal_entity_id,
            "parent_org_id": str(o.parent_org_id) if o.parent_org_id else None,
            "functional_currency": o.functional_currency,
            "reporting_currency": o.reporting_currency,
            "gl_system": o.gl_system,
            "timezone": o.timezone,
            "is_active": o.is_active,
        }
        for o in orgs
    ]


@router.post("/organizations", status_code=status.HTTP_201_CREATED)
async def create_organization(
    org_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Create a new organization."""
    from uuid import uuid4, UUID

    org = Organization(
        id=uuid4(),
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),  # Would get from context
        org_code=org_data["org_code"],
        org_name=org_data["org_name"],
        legal_entity_id=org_data.get("legal_entity_id"),
        functional_currency=org_data.get("functional_currency", "USD"),
        reporting_currency=org_data.get("reporting_currency", "USD"),
        gl_system=org_data.get("gl_system", "OTHER"),
        timezone=org_data.get("timezone", "UTC"),
    )

    db.add(org)
    await db.commit()

    return {"id": str(org.id), "message": "Organization created successfully"}


# ============================================================================
# USERS
# ============================================================================

@router.get("/users", response_model=List[dict])
async def list_users(
    role: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """List users."""
    query = select(User).where(User.is_deleted == False)

    if role:
        query = query.where(User.role == role)

    result = await db.execute(query)
    users = list(result.scalars().all())

    return [
        {
            "id": str(u.id),
            "username": u.username,
            "email": u.email,
            "full_name": u.full_name,
            "role": u.role,
            "org_ids": u.org_ids,
            "is_active": u.is_active,
            "mfa_enabled": u.mfa_enabled,
            "last_login_at": u.last_login_at.isoformat() if u.last_login_at else None,
        }
        for u in users
    ]


# ============================================================================
# ACCOUNTING TYPES
# ============================================================================

@router.get("/accounting-types", response_model=List[dict])
async def list_accounting_types(
    db: AsyncSession = Depends(get_session),
):
    """List accounting types."""
    result = await db.execute(
        select(AccountingType).where(AccountingType.is_active == True)
    )
    types = list(result.scalars().all())

    return [
        {
            "id": str(t.id),
            "type_code": t.type_code,
            "type_name": t.type_name,
            "normal_balance": t.normal_balance,
            "account_segment_1": t.account_segment_1,
            "account_segment_2": t.account_segment_2,
            "account_segment_3": t.account_segment_3,
            "description": t.description,
        }
        for t in types
    ]


# ============================================================================
# BOOKS
# ============================================================================

@router.get("/books", response_model=List[dict])
async def list_books(
    db: AsyncSession = Depends(get_session),
):
    """List accounting books."""
    result = await db.execute(
        select(Book).where(Book.is_active == True)
    )
    books = list(result.scalars().all())

    return [
        {
            "id": str(b.id),
            "book_name": b.book_name,
            "book_type": b.book_type,
            "accounting_standard": b.accounting_standard,
            "currency": b.currency,
            "description": b.description,
        }
        for b in books
    ]


from uuid import uuid4