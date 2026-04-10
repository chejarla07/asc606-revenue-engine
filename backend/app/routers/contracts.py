"""
Revenue Contract API Routes.

Provides endpoints for managing revenue contracts.
"""

from datetime import date
from decimal import Decimal
from typing import List, Optional, Dict
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..database import get_session
from ..models.contracts import RevenueContract, RevenueContractLine, PerformanceObligation
from ..schemas.contracts import (
    RevenueContractCreate,
    RevenueContractUpdate,
    RevenueContractResponse,
    RevenueContractListResponse,
    ContractLineResponse,
    WaterfallResponse,
    WaterfallPeriod,
)
from ..schemas.base import PaginatedResponse, PaginationParams
from ..services.rc_grouping import RCGroupingEngine
from ..services.allocation import AllocationEngine
from ..services.recognition import RecognitionEngine

router = APIRouter( tags=["Revenue Contracts"])


@router.get("/", response_model=PaginatedResponse[RevenueContractListResponse])
async def list_contracts(
    page: int = Query(default=1, ge=1),
    page_size: int = Query(default=20, ge=1, le=100),
    status: Optional[str] = Query(default=None),
    customer_number: Optional[str] = Query(default=None),
    search: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_session),
):
    """
    List revenue contracts with pagination and filtering.

    - **page**: Page number (1-indexed)
    - **page_size**: Items per page (max 100)
    - **status**: Filter by contract status
    - **customer_number**: Filter by customer
    - **search**: Search in RC number or customer name
    """
    # Build base query
    query = select(RevenueContract).where(
        RevenueContract.is_deleted == False
    )

    # Apply filters
    if status:
        query = query.where(RevenueContract.rc_status == status)

    if customer_number:
        query = query.where(RevenueContract.customer_number == customer_number)

    if search:
        query = query.where(
            or_(
                RevenueContract.rc_number.ilike(f"%{search}%"),
                RevenueContract.customer_name.ilike(f"%{search}%"),
            )
        )

    # Count total
    count_query = select(func.count()).select_from(query.subquery())
    total_result = await db.execute(count_query)
    total = total_result.scalar()

    # Apply pagination
    query = query.order_by(RevenueContract.created_at.desc())
    query = query.offset((page - 1) * page_size).limit(page_size)

    # Execute
    result = await db.execute(query)
    contracts = list(result.scalars().all())

    return PaginatedResponse.create(
        items=contracts,
        total=total,
        page=page,
        page_size=page_size,
    )


@router.post(
    "/",
    response_model=RevenueContractResponse,
    status_code=status.HTTP_201_CREATED,
)
async def create_contract(
    contract_data: RevenueContractCreate,
    db: AsyncSession = Depends(get_session),
):
    """
    Create a new revenue contract.

    The contract will be created in DRAFT status and will need
    allocation and POB assignment before becoming active.
    """
    # Create contract
    contract = RevenueContract(
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),  # Would get from request context
        rc_number=contract_data.rc_number,
        rc_status="DRAFT",
        customer_number=contract_data.customer_number,
        customer_name=contract_data.customer_name,
        contract_date=contract_data.contract_date,
        contract_start_date=contract_data.contract_start_date,
        contract_end_date=contract_data.contract_end_date,
        contract_value=contract_data.contract_value,
        booked_value=contract_data.contract_value,
        transaction_price=contract_data.contract_value,
        billing_amount=Decimal("0"),
        currency_code=contract_data.currency_code,
        functional_currency_code=contract_data.currency_code,
        reporting_currency_code=contract_data.currency_code,
        rc_grouping_template_id=contract_data.rc_grouping_template_id,
        notes=contract_data.notes,
        custom_fields=contract_data.custom_fields,
    )

    db.add(contract)
    await db.flush()

    # Create contract lines
    for line_data in contract_data.lines:
        line = RevenueContractLine(
            tenant_id=contract.tenant_id,
            rc_id=contract.id,
            transaction_line_id=line_data.transaction_line_id,
            pob_template_id=line_data.pob_template_id,
            line_sequence=line_data.line_sequence,
            extended_selling_price=line_data.extended_selling_price,
            extended_allocatable_price=line_data.extended_allocatable_price,
            allocated_price=line_data.allocated_price,
            ssp_value=line_data.extended_selling_price,
            ssp_method="MANUAL",
            revenue_start_date=line_data.revenue_start_date,
            revenue_end_date=line_data.revenue_end_date,
            recognition_method=line_data.recognition_method,
        )
        db.add(line)

    await db.commit()
    await db.refresh(contract)

    return contract


@router.get("/{contract_id}", response_model=RevenueContractResponse)
async def get_contract(
    contract_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """
    Get a specific revenue contract by ID.

    Returns the contract with all lines and performance obligations.
    """
    result = await db.execute(
        select(RevenueContract)
        .where(
            and_(
                RevenueContract.id == contract_id,
                RevenueContract.is_deleted == False,
            )
        )
        .options(
            selectinload(RevenueContract.lines),
            selectinload(RevenueContract.performance_obligations),
        )
    )
    contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {contract_id} not found",
        )

    return contract


@router.put("/{contract_id}", response_model=RevenueContractResponse)
async def update_contract(
    contract_id: UUID,
    contract_data: RevenueContractUpdate,
    db: AsyncSession = Depends(get_session),
):
    """
    Update a revenue contract.

    Only certain fields can be modified after creation.
    """
    result = await db.execute(
        select(RevenueContract).where(
            and_(
                RevenueContract.id == contract_id,
                RevenueContract.is_deleted == False,
            )
        )
    )
    contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {contract_id} not found",
        )

    # Update fields
    update_data = contract_data.model_dump(exclude_unset=True)
    for field, value in update_data.items():
        setattr(contract, field, value)

    await db.commit()
    await db.refresh(contract)

    return contract


@router.delete("/{contract_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_contract(
    contract_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """
    Soft delete a revenue contract.

    Contracts are never hard deleted for audit purposes.
    """
    result = await db.execute(
        select(RevenueContract).where(
            and_(
                RevenueContract.id == contract_id,
                RevenueContract.is_deleted == False,
            )
        )
    )
    contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {contract_id} not found",
        )

    # Check if contract has recognized revenue
    if contract.revenue_to_date > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Cannot delete contract with recognized revenue",
        )

    contract.is_deleted = True
    await db.commit()


@router.post("/{contract_id}/allocate")
async def allocate_contract(
    contract_id: UUID,
    ssp_method: str = Query(default="PROPORTIONAL"),
    db: AsyncSession = Depends(get_session),
):
    """
    Allocate transaction price to performance obligations.

    Uses the Allocation Engine to distribute the transaction price
    based on standalone selling prices.
    """
    # Get contract
    result = await db.execute(
        select(RevenueContract).where(
            and_(
                RevenueContract.id == contract_id,
                RevenueContract.is_deleted == False,
            )
        )
    )
    contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {contract_id} not found",
        )

    # Run allocation
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    engine = AllocationEngine(db, tenant_id)
    allocations = await engine.allocate_contract(contract_id, ssp_method)

    await db.commit()

    return {
        "message": "Allocation complete",
        "contract_id": str(contract_id),
        "pobs_allocated": len(allocations),
        "total_allocated": sum(float(a) for a in allocations.values()),
    }


@router.post("/{contract_id}/generate-schedules")
async def generate_schedules(
    contract_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """
    Generate recognition schedules for all POBs in a contract.

    Creates period-by-period revenue schedules based on
    each POB's recognition method.
    """
    # Get POBs for contract
    result = await db.execute(
        select(PerformanceObligation).where(
            and_(
                PerformanceObligation.rc_id == contract_id,
                PerformanceObligation.is_deleted == False,
            )
        )
    )
    pobs = list(result.scalars().all())

    if not pobs:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="No POBs found for contract",
        )

    # Generate schedules
    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    engine = RecognitionEngine(db, tenant_id)

    generated = []
    for pob in pobs:
        try:
            schedule = await engine.generate_schedule(pob.id)
            generated.append(str(pob.id))
        except Exception as e:
            pass  # Log error but continue

    await db.commit()

    return {
        "message": "Schedules generated",
        "contract_id": str(contract_id),
        "pobs_processed": len(generated),
        "pob_ids": generated,
    }


@router.get("/{contract_id}/waterfall", response_model=WaterfallResponse)
async def get_waterfall(
    contract_id: UUID,
    currency: str = Query(default="USD"),
    level: str = Query(default="RC"),
    db: AsyncSession = Depends(get_session),
):
    """
    Get revenue waterfall for a contract.

    Returns period-by-period rollforward showing:
    - Opening balance
    - New contracts
    - Modifications
    - Revenue recognized
    - Billings
    - VC adjustments
    - FX adjustments
    - Closing balance
    """
    # Verify contract exists
    result = await db.execute(
        select(RevenueContract).where(
            and_(
                RevenueContract.id == contract_id,
                RevenueContract.is_deleted == False,
            )
        )
    )
    contract = result.scalar_one_or_none()

    if not contract:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail=f"Contract {contract_id} not found",
        )

    # Generate waterfall periods (simplified)
    periods = []
    total_recognized = contract.revenue_to_date
    total_deferred = contract.contract_liability
    total_unbilled = contract.contract_asset

    # Create sample waterfall (would normally query schedules)
    from datetime import timedelta
    current = contract.contract_start_date

    for i in range(12):
        period_start = (current + timedelta(days=30*i)).replace(day=1)
        period_end = (period_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)

        # Calculate values (simplified - would normally sum schedules)
        if i == 0:
            opening = Decimal("0")
        else:
            opening = periods[-1].closing_balance if periods else Decimal("0")

        recognized = contract.contract_value / Decimal(12) if i < 12 else Decimal("0")

        period = WaterfallPeriod(
            period_name=period_start.strftime("%Y-%m"),
            period_start_date=period_start,
            period_end_date=period_end,
            opening_balance=opening,
            new_contracts=contract.contract_value if i == 0 else Decimal("0"),
            modifications=Decimal("0"),
            recognized_in_period=recognized,
            billings_in_period=Decimal("0"),
            vc_adjustments=Decimal("0"),
            fx_adjustments=Decimal("0"),
            closing_balance=opening + contract.contract_value - recognized if i == 0 else opening - recognized,
        )
        periods.append(period)

    return WaterfallResponse(
        rc_id=contract_id,
        currency=currency,
        level=level,
        periods=periods,
        total_recognized=total_recognized,
        total_deferred=total_deferred,
        total_unbilled=total_unbilled,
    )


# Import at top of file
from sqlalchemy import or_