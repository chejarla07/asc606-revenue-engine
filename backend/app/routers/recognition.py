"""
Recognition API Routes.

Provides endpoints for:
- Revenue release
- Period close operations
- Mass processing
- Journal entry generation
"""

from datetime import date
from typing import List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.contracts import RevenueContract, RevenueSchedule
from ..models.accounting import JournalEntry, JournalEntryLine
from ..models.system import AccountingCalendar

router = APIRouter(tags=["Revenue Recognition"])


# ============================================================================
# REVENUE RELEASE
# ============================================================================

@router.post("/release")
async def release_revenue(
    release_data: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """
    Release revenue for a specific period.

    This creates journal entries for all contracts with revenue due in the period.
    """
    from ..services.journal_entry import JournalEntryGenerator

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    period_name = release_data["period_name"]
    org_id = UUID(release_data.get("org_id", "00000000-0000-0000-0000-000000000001"))

    # Validate period is open
    result = await db.execute(
        select(AccountingCalendar)
        .where(AccountingCalendar.org_id == org_id)
        .where(AccountingCalendar.period_name == period_name)
    )
    period = result.scalar_one_or_none()

    if not period:
        raise HTTPException(status_code=404, detail=f"Period {period_name} not found")

    if period.period_status != "OPEN":
        raise HTTPException(
            status_code=400,
            detail=f"Period {period_name} is not open. Current status: {period.period_status}"
        )

    # Queue background task
    je_generator = JournalEntryGenerator(db, tenant_id)
    background_tasks.add_task(
        je_generator.generate_period_entries,
        period_name,
        org_id
    )

    return {
        "period_name": period_name,
        "status": "PROCESSING",
        "message": f"Revenue release started for period {period_name}",
    }


@router.get("/release/status")
async def get_release_status(
    period_name: str,
    db: AsyncSession = Depends(get_session),
):
    """Get the status of a revenue release for a period."""
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Count contracts pending release
    pending_count = await db.execute(
        select(func.count(RevenueContract.id))
        .where(RevenueContract.tenant_id == tenant_id)
        .where(RevenueContract.is_deleted == False)
    )

    # Count schedules for the period
    schedule_count = await db.execute(
        select(func.count(RevenueSchedule.id))
        .where(RevenueSchedule.tenant_id == tenant_id)
        .where(RevenueSchedule.period_name == period_name)
    )

    # Count journal entries created
    je_count = await db.execute(
        select(func.count(JournalEntry.id))
        .where(JournalEntry.tenant_id == tenant_id)
        .where(JournalEntry.period_name == period_name)
    )

    return {
        "period_name": period_name,
        "pending_contracts": pending_count.scalar() or 0,
        "schedules_in_period": schedule_count.scalar() or 0,
        "journal_entries_created": je_count.scalar() or 0,
    }


# ============================================================================
# PERIOD CLOSE
# ============================================================================

@router.post("/period-close/validate")
async def validate_period_close(
    period_name: str,
    org_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """
    Validate readiness for period close.

    Checks:
    1. All contracts processed
    2. No pending holds
    3. All journal entries created
    4. No pending approvals
    """
    from ..services.period_close import PeriodCloseService

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    org_uuid = UUID(org_id) if org_id else UUID("00000000-0000-0000-0000-000000000001")

    close_service = PeriodCloseService(db, tenant_id)
    validation_result = await close_service.validate_close(period_name, org_uuid)

    return validation_result


@router.post("/period-close/execute")
async def execute_period_close(
    close_data: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """
    Execute period close.

    This runs the full period close workflow:
    1. Validate readiness
    2. Generate closing entries
    3. Create rollforward records
    4. Mark period as CLOSED
    """
    from ..services.period_close import PeriodCloseService

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    period_name = close_data["period_name"]
    org_id = UUID(close_data.get("org_id", "00000000-0000-0000-0000-000000000001"))

    # Validate period exists and is open
    result = await db.execute(
        select(AccountingCalendar)
        .where(AccountingCalendar.org_id == org_id)
        .where(AccountingCalendar.period_name == period_name)
    )
    period = result.scalar_one_or_none()

    if not period:
        raise HTTPException(status_code=404, detail=f"Period {period_name} not found")

    if period.period_status != "OPEN":
        raise HTTPException(
            status_code=400,
            detail=f"Period {period_name} is not open. Current status: {period.period_status}"
        )

    # Queue background task
    close_service = PeriodCloseService(db, tenant_id)
    background_tasks.add_task(
        close_service.execute_close,
        period_name,
        org_id
    )

    return {
        "period_name": period_name,
        "status": "CLOSING",
        "message": f"Period close started for {period_name}",
    }


@router.get("/period-close/status")
async def get_period_close_status(
    period_name: str,
    db: AsyncSession = Depends(get_session),
):
    """Get the status of a period close operation."""
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    result = await db.execute(
        select(AccountingCalendar)
        .where(AccountingCalendar.period_name == period_name)
    )
    period = result.scalar_one_or_none()

    if not period:
        raise HTTPException(status_code=404, detail=f"Period {period_name} not found")

    return {
        "period_name": period_name,
        "period_status": period.period_status,
        "is_adjustment_period": period.is_adjustment_period,
    }


# ============================================================================
# MASS OPERATIONS
# ============================================================================

@router.post("/mass/reallocate")
async def mass_reallocate(
    contract_ids: List[str],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """
    Trigger reallocation for multiple contracts.

    Use when SSP values change and contracts need re-allocation.
    """
    from ..services.allocation import AllocationEngine

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Validate contracts exist
    result = await db.execute(
        select(RevenueContract.id)
        .where(RevenueContract.id.in_([UUID(cid) for cid in contract_ids]))
        .where(RevenueContract.tenant_id == tenant_id)
    )
    valid_ids = [str(row.id) for row in result.scalars().all()]

    if len(valid_ids) != len(contract_ids):
        raise HTTPException(
            status_code=400,
            detail=f"{len(contract_ids) - len(valid_ids)} contracts not found"
        )

    # Queue background tasks
    allocation_engine = AllocationEngine(db, tenant_id)
    for cid in valid_ids:
        background_tasks.add_task(allocation_engine.reallocate_contract, cid)

    return {
        "queued_count": len(valid_ids),
        "contract_ids": valid_ids,
        "message": f"Reallocation started for {len(valid_ids)} contracts",
    }


@router.post("/mass/recalculate-schedules")
async def mass_recalculate_schedules(
    contract_ids: List[str],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """Recalculate revenue schedules for multiple contracts."""
    from ..services.scheduling import ScheduleGenerator

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Validate contracts exist
    result = await db.execute(
        select(RevenueContract.id)
        .where(RevenueContract.id.in_([UUID(cid) for cid in contract_ids]))
        .where(RevenueContract.tenant_id == tenant_id)
    )
    valid_ids = [str(row.id) for row in result.scalars().all()]

    # Queue background tasks
    schedule_gen = ScheduleGenerator(db, tenant_id)
    for cid in valid_ids:
        background_tasks.add_task(schedule_gen.regenerate_contract_schedules, cid)

    return {
        "queued_count": len(valid_ids),
        "message": f"Schedule recalculation started for {len(valid_ids)} contracts",
    }


@router.post("/mass/apply-vc")
async def mass_apply_variable_consideration(
    contract_ids: List[str],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """Apply variable consideration adjustments to multiple contracts."""
    from ..services.variable_consideration import VCEngine

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Validate contracts exist
    result = await db.execute(
        select(RevenueContract.id)
        .where(RevenueContract.id.in_([UUID(cid) for cid in contract_ids]))
        .where(RevenueContract.tenant_id == tenant_id)
    )
    valid_ids = [str(row.id) for row in result.scalars().all()]

    # Queue background tasks
    vc_engine = VCEngine(db, tenant_id)
    for cid in valid_ids:
        background_tasks.add_task(vc_engine.apply_vc_adjustment, cid)

    return {
        "queued_count": len(valid_ids),
        "message": f"VC adjustment started for {len(valid_ids)} contracts",
    }


# ============================================================================
# JOURNAL ENTRIES
# ============================================================================

@router.get("/journal-entries", response_model=List[dict])
async def list_journal_entries(
    period_name: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    journal_type: Optional[str] = Query(default=None),
    limit: int = Query(default=100, le=500),
    db: AsyncSession = Depends(get_session),
):
    """List journal entries with filters."""
    query = select(JournalEntry).where(JournalEntry.is_deleted == False)

    if period_name:
        query = query.where(JournalEntry.period_name == period_name)
    if status:
        query = query.where(JournalEntry.status == status)
    if journal_type:
        query = query.where(JournalEntry.journal_type == journal_type)

    query = query.order_by(JournalEntry.created_at.desc()).limit(limit)

    result = await db.execute(query)
    entries = list(result.scalars().all())

    return [
        {
            "id": str(e.id),
            "journal_number": e.journal_number,
            "period_name": e.period_name,
            "journal_type": e.journal_type,
            "status": e.status,
            "total_debits": float(e.total_debits),
            "total_credits": float(e.total_credits),
            "functional_currency": e.functional_currency,
            "created_at": e.created_at.isoformat(),
        }
        for e in entries
    ]


@router.get("/journal-entries/{je_id}", response_model=dict)
async def get_journal_entry(
    je_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Get a journal entry with all lines."""
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.id == je_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Journal entry not found")

    # Get journal lines
    lines_result = await db.execute(
        select(JournalEntryLine)
        .where(JournalEntryLine.journal_entry_id == je_id)
        .order_by(JournalEntryLine.line_number)
    )
    lines = list(lines_result.scalars().all())

    return {
        "id": str(entry.id),
        "journal_number": entry.journal_number,
        "period_name": entry.period_name,
        "journal_type": entry.journal_type,
        "status": entry.status,
        "total_debits": float(entry.total_debits),
        "total_credits": float(entry.total_credits),
        "functional_currency": entry.functional_currency,
        "description": entry.description,
        "created_at": entry.created_at.isoformat(),
        "lines": [
            {
                "id": str(l.id),
                "line_number": l.line_number,
                "account_code": l.account_code,
                "account_name": l.account_name,
                "debit_amount": float(l.debit_amount) if l.debit_amount else None,
                "credit_amount": float(l.credit_amount) if l.credit_amount else None,
                "currency_code": l.currency_code,
                "rc_id": str(l.rc_id) if l.rc_id else None,
                "pob_id": str(l.pob_id) if l.pob_id else None,
                "description": l.description,
            }
            for l in lines
        ],
    }


@router.post("/journal-entries/{je_id}/submit")
async def submit_journal_entry(
    je_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Submit a journal entry for approval."""
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.id == je_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Journal entry not found")

    if entry.status != "DRAFT":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot submit journal entry in {entry.status} status"
        )

    entry.status = "PENDING_APPROVAL"
    await db.commit()

    return {
        "journal_id": str(je_id),
        "status": "PENDING_APPROVAL",
        "message": "Journal entry submitted for approval",
    }


@router.post("/journal-entries/{je_id}/approve")
async def approve_journal_entry(
    je_id: UUID,
    approval_data: dict,
    db: AsyncSession = Depends(get_session),
):
    """Approve a journal entry."""
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.id == je_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Journal entry not found")

    if entry.status != "PENDING_APPROVAL":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot approve journal entry in {entry.status} status"
        )

    entry.status = "APPROVED"
    await db.commit()

    return {
        "journal_id": str(je_id),
        "status": "APPROVED",
        "message": "Journal entry approved",
    }


@router.post("/journal-entries/{je_id}/post")
async def post_journal_entry(
    je_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Post a journal entry to GL."""
    result = await db.execute(
        select(JournalEntry).where(JournalEntry.id == je_id)
    )
    entry = result.scalar_one_or_none()

    if not entry:
        raise HTTPException(status_code=404, detail="Journal entry not found")

    if entry.status != "APPROVED":
        raise HTTPException(
            status_code=400,
            detail=f"Cannot post journal entry in {entry.status} status"
        )

    # In production, this would call the GL adapter
    entry.status = "POSTED"
    await db.commit()

    return {
        "journal_id": str(je_id),
        "status": "POSTED",
        "message": "Journal entry posted to GL",
    }


# ============================================================================
# WATERFALL REPORT
# ============================================================================

@router.get("/waterfall", response_model=List[dict])
async def get_revenue_waterfall(
    start_period: str,
    end_period: str,
    org_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """
    Get revenue waterfall data for a period range.

    Shows beginning balance, new revenue, released revenue, adjustments, ending balance.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Query schedules grouped by period
    result = await db.execute(
        select(
            RevenueSchedule.period_name,
            func.sum(RevenueSchedule.beginning_balance).label("beginning_balance"),
            func.sum(RevenueSchedule.new_revenue).label("new_revenue"),
            func.sum(RevenueSchedule.recognized_revenue).label("recognized_revenue"),
            func.sum(RevenueSchedule.deferred_balance).label("deferred_balance"),
        )
        .where(RevenueSchedule.tenant_id == tenant_id)
        .where(RevenueSchedule.period_name >= start_period)
        .where(RevenueSchedule.period_name <= end_period)
        .group_by(RevenueSchedule.period_name)
        .order_by(RevenueSchedule.period_name)
    )

    waterfall_data = []
    for row in result:
        waterfall_data.append({
            "period_name": row.period_name,
            "beginning_balance": float(row.beginning_balance or 0),
            "new_revenue": float(row.new_revenue or 0),
            "recognized_revenue": float(row.recognized_revenue or 0),
            "deferred_balance": float(row.deferred_balance or 0),
        })

    return waterfall_data