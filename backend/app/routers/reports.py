"""
Reports API Routes.

Provides endpoints for 60+ reports including:
- Revenue reports (waterfall, rollforward, summary)
- Transaction reports
- Accounting reports (JE, deferred revenue)
- VC reports
- Disclosure reports (ASU 2014-09)
"""

from datetime import date
from typing import List, Optional
from uuid import UUID
from enum import Enum

from fastapi import APIRouter, Depends, HTTPException, Query, BackgroundTasks
from sqlalchemy import select, and_, func, case
from sqlalchemy.ext.asyncio import AsyncSession
from decimal import Decimal

from ..database import get_session
from ..models.contracts import RevenueContract, RevenueSchedule, PerformanceObligation
from ..models.accounting import JournalEntry, JournalEntryLine

router = APIRouter(tags=["Reports"])


class ReportFormat(str, Enum):
    """Report output formats."""
    JSON = "json"
    CSV = "csv"
    XLSX = "xlsx"
    PDF = "pdf"


# ============================================================================
# REVENUE REPORTS
# ============================================================================

@router.get("/revenue/waterfall")
async def get_revenue_waterfall_report(
    start_period: str,
    end_period: str,
    org_id: Optional[str] = Query(default=None),
    currency: Optional[str] = Query(default="USD"),
    db: AsyncSession = Depends(get_session),
):
    """
    Revenue Waterfall Report (RC-01).

    Shows revenue movement from period to period:
    - Beginning Deferred Revenue Balance
    - New Revenue (Contract Value)
    - Revenue Recognized
    - Adjustments
    - Ending Deferred Revenue Balance
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Query schedules grouped by period
    result = await db.execute(
        select(
            RevenueSchedule.period_name,
            func.sum(RevenueSchedule.beginning_balance).label("beginning_balance"),
            func.sum(RevenueSchedule.new_revenue).label("new_revenue"),
            func.sum(RevenueSchedule.recognized_revenue).label("recognized_revenue"),
            func.sum(RevenueSchedule.adjustments).label("adjustments"),
            func.sum(RevenueSchedule.ending_balance).label("ending_balance"),
        )
        .where(RevenueSchedule.tenant_id == tenant_id)
        .where(RevenueSchedule.period_name >= start_period)
        .where(RevenueSchedule.period_name <= end_period)
        .group_by(RevenueSchedule.period_name)
        .order_by(RevenueSchedule.period_name)
    )

    rows = result.all()

    return {
        "report_code": "RC-01",
        "report_name": "Revenue Waterfall",
        "parameters": {
            "start_period": start_period,
            "end_period": end_period,
            "org_id": org_id,
            "currency": currency,
        },
        "data": [
            {
                "period": row.period_name,
                "beginning_deferred": float(row.beginning_balance or 0),
                "new_revenue": float(row.new_revenue or 0),
                "recognized_revenue": float(row.recognized_revenue or 0),
                "adjustments": float(row.adjustments or 0),
                "ending_deferred": float(row.ending_balance or 0),
            }
            for row in rows
        ],
        "summary": {
            "total_new_revenue": float(sum(r.new_revenue or 0 for r in rows)),
            "total_recognized": float(sum(r.recognized_revenue or 0 for r in rows)),
            "total_adjustments": float(sum(r.adjustments or 0 for r in rows)),
        },
    }


@router.get("/revenue/rollforward")
async def get_revenue_rollforward_report(
    period_name: str,
    org_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """
    Revenue Rollforward Report (RC-02).

    Detailed rollforward by contract showing:
    - Opening Balance
    - New Additions
    - Revenue Recognized
    - Modifications
    - FX Impact
    - Ending Balance
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Get contracts with their schedules for the period
    result = await db.execute(
        select(
            RevenueContract.contract_number,
            RevenueContract.customer_name,
            RevenueSchedule.beginning_balance,
            RevenueSchedule.new_revenue,
            RevenueSchedule.recognized_revenue,
            RevenueSchedule.adjustments,
            RevenueSchedule.ending_balance,
        )
        .select_from(RevenueSchedule)
        .join(RevenueContract, RevenueSchedule.rc_id == RevenueContract.id)
        .where(RevenueSchedule.tenant_id == tenant_id)
        .where(RevenueSchedule.period_name == period_name)
        .order_by(RevenueContract.contract_number)
    )

    rows = result.all()

    return {
        "report_code": "RC-02",
        "report_name": "Revenue Rollforward",
        "parameters": {
            "period_name": period_name,
            "org_id": org_id,
        },
        "data": [
            {
                "contract_number": row.contract_number,
                "customer_name": row.customer_name,
                "beginning_balance": float(row.beginning_balance or 0),
                "new_revenue": float(row.new_revenue or 0),
                "recognized_revenue": float(row.recognized_revenue or 0),
                "adjustments": float(row.adjustments or 0),
                "ending_balance": float(row.ending_balance or 0),
            }
            for row in rows
        ],
        "summary": {
            "total_beginning": float(sum(r.beginning_balance or 0 for r in rows)),
            "total_new": float(sum(r.new_revenue or 0 for r in rows)),
            "total_recognized": float(sum(r.recognized_revenue or 0 for r in rows)),
            "total_ending": float(sum(r.ending_balance or 0 for r in rows)),
        },
    }


@router.get("/revenue/summary")
async def get_revenue_summary_report(
    period_name: str,
    org_id: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """
    Revenue Summary Report (RC-03).

    High-level summary by:
    - Contract Type
    - POB Type
    - Recognition Method
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Summary by contract type
    by_type_result = await db.execute(
        select(
            RevenueContract.contract_type,
            func.sum(RevenueContract.total_transaction_price).label("total_value"),
            func.sum(RevenueSchedule.recognized_revenue).label("recognized"),
            func.sum(RevenueSchedule.deferred_balance).label("deferred"),
        )
        .select_from(RevenueContract)
        .join(RevenueSchedule, RevenueContract.id == RevenueSchedule.rc_id)
        .where(RevenueContract.tenant_id == tenant_id)
        .where(RevenueSchedule.period_name == period_name)
        .group_by(RevenueContract.contract_type)
    )

    by_type = by_type_result.all()

    return {
        "report_code": "RC-03",
        "report_name": "Revenue Summary",
        "parameters": {
            "period_name": period_name,
            "org_id": org_id,
        },
        "data": {
            "by_contract_type": [
                {
                    "contract_type": row.contract_type,
                    "total_value": float(row.total_value or 0),
                    "recognized": float(row.recognized or 0),
                    "deferred": float(row.deferred or 0),
                }
                for row in by_type
            ],
        },
        "summary": {
            "total_contracts": sum(row.total_value or 0 for row in by_type),
            "total_recognized": sum(row.recognized or 0 for row in by_type),
            "total_deferred": sum(row.deferred or 0 for row in by_type),
        },
    }


@router.get("/revenue/deferred")
async def get_deferred_revenue_report(
    as_of_date: str,
    org_id: Optional[str] = Query(default=None),
    aging_buckets: Optional[bool] = Query(default=False),
    db: AsyncSession = Depends(get_session),
):
    """
    Deferred Revenue Analysis Report (RC-04).

    Shows deferred revenue aging and composition.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    as_of = date.fromisoformat(as_of_date)

    # Get deferred balances
    result = await db.execute(
        select(
            RevenueContract.contract_number,
            RevenueContract.customer_name,
            RevenueSchedule.deferred_balance,
            RevenueSchedule.period_name,
        )
        .select_from(RevenueSchedule)
        .join(RevenueContract, RevenueSchedule.rc_id == RevenueContract.id)
        .where(RevenueSchedule.tenant_id == tenant_id)
        .where(RevenueSchedule.deferred_balance > 0)
        .order_by(RevenueContract.contract_number)
    )

    rows = result.all()

    return {
        "report_code": "RC-04",
        "report_name": "Deferred Revenue Analysis",
        "parameters": {
            "as_of_date": as_of_date,
            "org_id": org_id,
            "aging_buckets": aging_buckets,
        },
        "data": [
            {
                "contract_number": row.contract_number,
                "customer_name": row.customer_name,
                "deferred_balance": float(row.deferred_balance or 0),
                "period": row.period_name,
            }
            for row in rows
        ],
        "summary": {
            "total_deferred": float(sum(r.deferred_balance or 0 for r in rows)),
            "contract_count": len(rows),
        },
    }


# ============================================================================
# CONTRACT REPORTS
# ============================================================================

@router.get("/contracts/list")
async def get_contracts_report(
    status: Optional[str] = Query(default=None),
    contract_type: Optional[str] = Query(default=None),
    from_date: Optional[str] = Query(default=None),
    to_date: Optional[str] = Query(default=None),
    limit: int = Query(default=100, le=1000),
    db: AsyncSession = Depends(get_session),
):
    """
    Contract Listing Report (RC-05).

    Lists all contracts with key metrics.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    query = select(RevenueContract).where(RevenueContract.tenant_id == tenant_id)

    if status:
        query = query.where(RevenueContract.status == status)
    if contract_type:
        query = query.where(RevenueContract.contract_type == contract_type)
    if from_date:
        query = query.where(RevenueContract.contract_start_date >= date.fromisoformat(from_date))
    if to_date:
        query = query.where(RevenueContract.contract_end_date <= date.fromisoformat(to_date))

    query = query.limit(limit)

    result = await db.execute(query)
    contracts = list(result.scalars().all())

    return {
        "report_code": "RC-05",
        "report_name": "Contract Listing",
        "data": [
            {
                "contract_id": str(c.id),
                "contract_number": c.contract_number,
                "customer_name": c.customer_name,
                "contract_type": c.contract_type,
                "status": c.status,
                "start_date": c.contract_start_date.isoformat() if c.contract_start_date else None,
                "end_date": c.contract_end_date.isoformat() if c.contract_end_date else None,
                "total_value": float(c.total_transaction_price),
                "currency": c.currency_code,
            }
            for c in contracts
        ],
        "summary": {
            "total_contracts": len(contracts),
            "total_value": float(sum(c.total_transaction_price for c in contracts)),
        },
    }


@router.get("/contracts/{contract_id}/detail")
async def get_contract_detail_report(
    contract_id: str,
    db: AsyncSession = Depends(get_session),
):
    """
    Contract Detail Report (RC-06).

    Full contract details including lines, POBs, and schedules.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    result = await db.execute(
        select(RevenueContract)
        .where(RevenueContract.id == UUID(contract_id))
        .where(RevenueContract.tenant_id == tenant_id)
    )
    contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(status_code=404, detail="Contract not found")

    # Get POBs
    pobs_result = await db.execute(
        select(PerformanceObligation)
        .where(PerformanceObligation.rc_id == UUID(contract_id))
    )
    pobs = list(pobs_result.scalars().all())

    # Get schedules
    schedules_result = await db.execute(
        select(RevenueSchedule)
        .where(RevenueSchedule.rc_id == UUID(contract_id))
        .order_by(RevenueSchedule.period_name)
    )
    schedules = list(schedules_result.scalars().all())

    return {
        "report_code": "RC-06",
        "report_name": "Contract Detail",
        "contract": {
            "id": str(contract.id),
            "contract_number": contract.contract_number,
            "customer_name": contract.customer_name,
            "contract_type": contract.contract_type,
            "status": contract.status,
            "start_date": contract.contract_start_date.isoformat() if contract.contract_start_date else None,
            "end_date": contract.contract_end_date.isoformat() if contract.contract_end_date else None,
            "total_transaction_price": float(contract.total_transaction_price),
            "currency": contract.currency_code,
        },
        "performance_obligations": [
            {
                "pob_id": str(p.id),
                "pob_name": p.pob_name,
                "pob_type": p.pob_type,
                "recognition_method": p.recognition_method,
                "allocated_ssp": float(p.allocated_ssp),
                "status": p.recognition_status,
            }
            for p in pobs
        ],
        "revenue_schedule": [
            {
                "period": s.period_name,
                "beginning_balance": float(s.beginning_balance or 0),
                "new_revenue": float(s.new_revenue or 0),
                "recognized_revenue": float(s.recognized_revenue or 0),
                "ending_balance": float(s.ending_balance or 0),
            }
            for s in schedules
        ],
    }


# ============================================================================
# JOURNAL ENTRY REPORTS
# ============================================================================

@router.get("/journal-entries/summary")
async def get_je_summary_report(
    period_name: str,
    journal_type: Optional[str] = Query(default=None),
    status: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """
    Journal Entry Summary Report (ACCT-01).

    Summary of all journal entries for a period.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    query = (
        select(JournalEntry)
        .where(JournalEntry.tenant_id == tenant_id)
        .where(JournalEntry.period_name == period_name)
    )

    if journal_type:
        query = query.where(JournalEntry.journal_type == journal_type)
    if status:
        query = query.where(JournalEntry.status == status)

    result = await db.execute(query.order_by(JournalEntry.journal_number))
    entries = list(result.scalars().all())

    return {
        "report_code": "ACCT-01",
        "report_name": "Journal Entry Summary",
        "parameters": {
            "period_name": period_name,
            "journal_type": journal_type,
            "status": status,
        },
        "data": [
            {
                "je_id": str(e.id),
                "journal_number": e.journal_number,
                "journal_type": e.journal_type,
                "status": e.status,
                "total_debits": float(e.total_debits),
                "total_credits": float(e.total_credits),
                "currency": e.functional_currency,
                "description": e.description,
                "created_at": e.created_at.isoformat(),
            }
            for e in entries
        ],
        "summary": {
            "total_entries": len(entries),
            "total_debits": float(sum(e.total_debits for e in entries)),
            "total_credits": float(sum(e.total_credits for e in entries)),
            "by_status": {
                "DRAFT": len([e for e in entries if e.status == "DRAFT"]),
                "PENDING_APPROVAL": len([e for e in entries if e.status == "PENDING_APPROVAL"]),
                "APPROVED": len([e for e in entries if e.status == "APPROVED"]),
                "POSTED": len([e for e in entries if e.status == "POSTED"]),
            },
        },
    }


@router.get("/journal-entries/detail")
async def get_je_detail_report(
    period_name: str,
    db: AsyncSession = Depends(get_session),
):
    """
    Journal Entry Detail Report (ACCT-02).

    Detailed journal entry lines for a period.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    result = await db.execute(
        select(JournalEntry, JournalEntryLine)
        .join(JournalEntryLine, JournalEntry.id == JournalEntryLine.journal_entry_id)
        .where(JournalEntry.tenant_id == tenant_id)
        .where(JournalEntry.period_name == period_name)
        .order_by(JournalEntry.journal_number, JournalEntryLine.line_number)
    )

    rows = result.all()

    return {
        "report_code": "ACCT-02",
        "report_name": "Journal Entry Detail",
        "parameters": {
            "period_name": period_name,
        },
        "data": [
            {
                "journal_number": row.JournalEntry.journal_number,
                "line_number": row.JournalEntryLine.line_number,
                "account_code": row.JournalEntryLine.account_code,
                "account_name": row.JournalEntryLine.account_name,
                "debit": float(row.JournalEntryLine.debit_amount or 0),
                "credit": float(row.JournalEntryLine.credit_amount or 0),
                "currency": row.JournalEntryLine.currency_code,
                "description": row.JournalEntryLine.description,
            }
            for row in rows
        ],
    }


# ============================================================================
# DISCLOSURE REPORTS (ASU 2014-09)
# ============================================================================

@router.get("/disclosures/contract-balances")
async def get_contract_balances_disclosure(
    as_of_date: str,
    db: AsyncSession = Depends(get_session),
):
    """
    Contract Balances Disclosure (DISC-01).

    ASU 2014-09 disclosure requirement:
    Contract assets vs contract liabilities breakdown.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # This would aggregate contract assets and liabilities
    # Placeholder implementation
    return {
        "report_code": "DISC-01",
        "report_name": "Contract Balances",
        "period": as_of_date,
        "data": {
            "contract_assets": {
                "unbilled_revenue": 0.0,
                "total": 0.0,
            },
            "contract_liabilities": {
                "deferred_revenue": 0.0,
                "total": 0.0,
            },
            "net_contract_position": 0.0,
        },
    }


@router.get("/disclosures/revenue-breakdown")
async def get_revenue_breakdown_disclosure(
    period_name: str,
    db: AsyncSession = Depends(get_session),
):
    """
    Revenue Breakdown Disclosure (DISC-02).

    Revenue disaggregated by:
    - Type of good or service
    - Geographic region
    - Customer type
    - Contract duration
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Aggregate by POB type
    by_pob_type_result = await db.execute(
        select(
            PerformanceObligation.pob_type,
            func.sum(RevenueSchedule.recognized_revenue).label("revenue"),
        )
        .select_from(PerformanceObligation)
        .join(RevenueSchedule, PerformanceObligation.id == RevenueSchedule.pob_id)
        .where(RevenueSchedule.tenant_id == tenant_id)
        .where(RevenueSchedule.period_name == period_name)
        .group_by(PerformanceObligation.pob_type)
    )

    by_pob_type = by_pob_type_result.all()

    return {
        "report_code": "DISC-02",
        "report_name": "Revenue Breakdown",
        "period": period_name,
        "data": {
            "by_pob_type": [
                {
                    "pob_type": row.pob_type,
                    "revenue": float(row.revenue or 0),
                }
                for row in by_pob_type
            ],
            "by_geography": [],  # Placeholder
            "by_customer_type": [],  # Placeholder
        },
        "total_revenue": float(sum(row.revenue or 0 for row in by_pob_type)),
    }


@router.get("/disclosures/remaining-performance")
async def get_remaining_performance_disclosure(
    as_of_date: str,
    db: AsyncSession = Depends(get_session),
):
    """
    Remaining Performance Obligations Disclosure (DISC-03).

    Shows unsatisfied performance obligations and when revenue is expected.
    """
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")

    # Get total remaining obligation
    result = await db.execute(
        select(
            PerformanceObligation.pob_type,
            func.sum(PerformanceObligation.remaining_obligation).label("remaining"),
        )
        .where(PerformanceObligation.tenant_id == tenant_id)
        .group_by(PerformanceObligation.pob_type)
    )

    by_type = result.all()

    return {
        "report_code": "DISC-03",
        "report_name": "Remaining Performance Obligations",
        "as_of_date": as_of_date,
        "data": {
            "by_pob_type": [
                {
                    "pob_type": row.pob_type,
                    "remaining_obligation": float(row.remaining or 0),
                }
                for row in by_type
            ],
            "expected_timing": {
                "less_than_1_year": 0.0,
                "1_to_2_years": 0.0,
                "2_to_3_years": 0.0,
                "3_to_4_years": 0.0,
                "4_to_5_years": 0.0,
                "over_5_years": 0.0,
            },
        },
        "total_remaining_obligation": float(sum(row.remaining or 0 for row in by_type)),
    }


# ============================================================================
# EXPORT
# ============================================================================

@router.post("/export")
async def export_report(
    report_code: str,
    format: ReportFormat,
    parameters: dict,
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """
    Export a report in specified format.

    Supported formats: JSON, CSV, XLSX, PDF
    """
    # In production, this would:
    # 1. Queue a background task to generate the report
    # 2. Store the generated file
    # 3. Return a download link

    return {
        "report_code": report_code,
        "format": format.value,
        "status": "QUEUED",
        "message": f"Report {report_code} export queued for {format.value} format",
        "download_url": None,  # Would be populated once generated
    }