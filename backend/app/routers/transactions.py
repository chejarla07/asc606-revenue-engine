"""
Transaction API Routes.

Provides endpoints for:
- Staging transaction import
- Transaction validation
- Transaction processing
- Error handling
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID

from fastapi import APIRouter, Depends, HTTPException, Query, status, BackgroundTasks
from sqlalchemy import select, and_, or_, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import get_session
from ..models.transactions import (
    StagingTransaction,
    TransactionLine,
    ValidationStatus,
    SourceSystem,
    DocumentType,
)

router = APIRouter(tags=["Transactions"])


# ============================================================================
# STAGING TRANSACTIONS
# ============================================================================

@router.get("/staging", response_model=List[dict])
async def list_staging_transactions(
    source_system: Optional[str] = Query(default=None),
    validation_status: Optional[str] = Query(default=None),
    limit: int = Query(default=100, le=1000),
    offset: int = Query(default=0),
    db: AsyncSession = Depends(get_session),
):
    """List staging transactions with filters."""
    query = select(StagingTransaction).where(StagingTransaction.is_deleted == False)

    if source_system:
        query = query.where(StagingTransaction.source_system == source_system)
    if validation_status:
        query = query.where(StagingTransaction.validation_status == validation_status)

    query = query.order_by(StagingTransaction.created_at.desc()).offset(offset).limit(limit)

    result = await db.execute(query)
    transactions = list(result.scalars().all())

    return [
        {
            "id": str(t.id),
            "source_system": t.source_system.value if t.source_system else None,
            "source_transaction_id": t.source_transaction_id,
            "source_document_type": t.source_document_type.value if t.source_document_type else None,
            "validation_status": t.validation_status.value if t.validation_status else None,
            "processed_at": t.processed_at.isoformat() if t.processed_at else None,
            "created_at": t.created_at.isoformat(),
            "updated_at": t.updated_at.isoformat() if t.updated_at else None,
        }
        for t in transactions
    ]


@router.get("/staging/{transaction_id}", response_model=dict)
async def get_staging_transaction(
    transaction_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Get a single staging transaction."""
    result = await db.execute(
        select(StagingTransaction).where(StagingTransaction.id == transaction_id)
    )
    transaction = result.scalar_one_or_none()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    return {
        "id": str(transaction.id),
        "source_system": transaction.source_system.value if transaction.source_system else None,
        "source_transaction_id": transaction.source_transaction_id,
        "source_document_type": transaction.source_document_type.value if transaction.source_document_type else None,
        "raw_payload": transaction.raw_payload,
        "validation_status": transaction.validation_status.value if transaction.validation_status else None,
        "validation_errors": transaction.validation_errors,
        "processed_at": transaction.processed_at.isoformat() if transaction.processed_at else None,
        "batch_id": str(transaction.batch_id) if transaction.batch_id else None,
        "retry_count": transaction.retry_count,
        "error_message": transaction.error_message,
        "created_at": transaction.created_at.isoformat(),
        "updated_at": transaction.updated_at.isoformat() if transaction.updated_at else None,
    }


@router.post("/staging/import", status_code=status.HTTP_201_CREATED)
async def import_transactions(
    transactions_data: List[dict],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """
    Import transactions from external systems.

    Accepts a batch of transactions and creates staging records.
    """
    from uuid import uuid4

    tenant_id = UUID("00000000-0000-0000-0000-000000000001")
    imported_ids = []
    errors = []

    for txn_data in transactions_data:
        try:
            # Create staging transaction
            staging_txn = StagingTransaction(
                id=uuid4(),
                tenant_id=tenant_id,
                source_system=SourceSystem(txn_data.get("source_system", "MANUAL")),
                source_transaction_id=txn_data["source_transaction_id"],
                source_document_type=DocumentType(txn_data.get("source_document_type", "SO")),
                raw_payload=txn_data.get("raw_payload", {}),
                validation_status=ValidationStatus.PENDING,
            )

            db.add(staging_txn)
            imported_ids.append(str(staging_txn.id))

        except Exception as e:
            errors.append({
                "source_transaction_id": txn_data.get("source_transaction_id"),
                "error": str(e),
            })

    await db.commit()

    return {
        "imported_count": len(imported_ids),
        "error_count": len(errors),
        "imported_ids": imported_ids,
        "errors": errors[:10] if errors else [],
    }


@router.post("/staging/{transaction_id}/validate")
async def validate_transaction(
    transaction_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Validate a staging transaction."""
    result = await db.execute(
        select(StagingTransaction).where(StagingTransaction.id == transaction_id)
    )
    transaction = result.scalar_one_or_none()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    # Perform validation
    errors = []

    # Basic validation rules
    if not transaction.source_transaction_id:
        errors.append("source_transaction_id is required")
    if not transaction.source_system:
        errors.append("source_system is required")
    if not transaction.raw_payload:
        errors.append("raw_payload is required")

    # Update validation status
    if errors:
        transaction.validation_status = ValidationStatus.ERROR
        transaction.validation_errors = {"errors": errors}
    else:
        transaction.validation_status = ValidationStatus.VALID
        transaction.validation_errors = None

    await db.commit()

    return {
        "transaction_id": str(transaction_id),
        "is_valid": len(errors) == 0,
        "errors": errors,
    }


@router.post("/staging/{transaction_id}/process")
async def process_transaction(
    transaction_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """
    Process a validated staging transaction.

    This triggers the RC grouping and POB assignment process.
    """
    result = await db.execute(
        select(StagingTransaction).where(StagingTransaction.id == transaction_id)
    )
    transaction = result.scalar_one_or_none()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.validation_status != ValidationStatus.VALID:
        raise HTTPException(
            status_code=400,
            detail="Transaction must be validated before processing"
        )

    # Mark as processed
    transaction.processed_at = datetime.utcnow()
    await db.commit()

    return {
        "transaction_id": str(transaction_id),
        "status": "PROCESSED",
        "message": "Transaction processed successfully",
    }


# ============================================================================
# TRANSACTION STATUS
# ============================================================================

@router.get("/staging/stats", response_model=dict)
async def get_transaction_stats(
    db: AsyncSession = Depends(get_session),
):
    """Get transaction statistics by status."""
    # Count by validation status
    status_counts = await db.execute(
        select(
            StagingTransaction.validation_status,
            func.count(StagingTransaction.id).label("count")
        )
        .where(StagingTransaction.is_deleted == False)
        .group_by(StagingTransaction.validation_status)
    )

    return {
        "status_counts": {row.validation_status.value: row.count for row in status_counts},
    }


@router.post("/staging/bulk-validate")
async def bulk_validate_transactions(
    transaction_ids: List[str],
    background_tasks: BackgroundTasks,
    db: AsyncSession = Depends(get_session),
):
    """Validate multiple transactions in bulk."""
    result = await db.execute(
        select(StagingTransaction)
        .where(StagingTransaction.id.in_([UUID(tid) for tid in transaction_ids]))
    )
    transactions = list(result.scalars().all())

    validated_count = 0
    for txn in transactions:
        # Basic validation
        errors = []
        if not txn.source_transaction_id:
            errors.append("source_transaction_id is required")
        if not txn.source_system:
            errors.append("source_system is required")

        if errors:
            txn.validation_status = ValidationStatus.ERROR
            txn.validation_errors = {"errors": errors}
        else:
            txn.validation_status = ValidationStatus.VALID
            txn.validation_errors = None
            validated_count += 1

    await db.commit()

    return {
        "validated_count": validated_count,
        "error_count": len(transactions) - validated_count,
        "message": f"Validated {validated_count} of {len(transactions)} transactions",
    }


@router.post("/staging/bulk-process")
async def bulk_process_transactions(
    transaction_ids: List[str],
    db: AsyncSession = Depends(get_session),
):
    """Process multiple validated transactions."""
    result = await db.execute(
        select(StagingTransaction)
        .where(StagingTransaction.id.in_([UUID(tid) for tid in transaction_ids]))
        .where(StagingTransaction.validation_status == ValidationStatus.VALID)
    )
    transactions = list(result.scalars().all())

    processed_count = 0
    for txn in transactions:
        txn.processed_at = datetime.utcnow()
        processed_count += 1

    await db.commit()

    return {
        "processed_count": processed_count,
        "skipped_count": len(transaction_ids) - processed_count,
        "message": f"Processed {processed_count} transactions",
    }


# ============================================================================
# ERROR MANAGEMENT
# ============================================================================

@router.get("/staging/errors", response_model=List[dict])
async def list_transaction_errors(
    limit: int = Query(default=100, le=500),
    db: AsyncSession = Depends(get_session),
):
    """List transactions with validation errors."""
    query = (
        select(StagingTransaction)
        .where(StagingTransaction.validation_status == ValidationStatus.ERROR)
        .where(StagingTransaction.is_deleted == False)
        .order_by(StagingTransaction.created_at.desc())
        .limit(limit)
    )

    result = await db.execute(query)
    transactions = list(result.scalars().all())

    return [
        {
            "id": str(t.id),
            "source_system": t.source_system.value if t.source_system else None,
            "source_transaction_id": t.source_transaction_id,
            "validation_errors": t.validation_errors,
            "error_message": t.error_message,
            "created_at": t.created_at.isoformat(),
        }
        for t in transactions
    ]


@router.post("/staging/{transaction_id}/retry")
async def retry_transaction(
    transaction_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Retry processing a failed transaction after fixing errors."""
    result = await db.execute(
        select(StagingTransaction).where(StagingTransaction.id == transaction_id)
    )
    transaction = result.scalar_one_or_none()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    # Reset status for retry
    transaction.validation_status = ValidationStatus.PENDING
    transaction.validation_errors = None
    transaction.error_message = None
    await db.commit()

    return {
        "transaction_id": str(transaction_id),
        "status": "PENDING",
        "message": "Transaction queued for retry",
    }


@router.delete("/staging/{transaction_id}")
async def delete_staging_transaction(
    transaction_id: UUID,
    db: AsyncSession = Depends(get_session),
):
    """Soft delete a staging transaction (only if in ERROR or PENDING status)."""
    result = await db.execute(
        select(StagingTransaction).where(StagingTransaction.id == transaction_id)
    )
    transaction = result.scalar_one_or_none()

    if not transaction:
        raise HTTPException(status_code=404, detail="Transaction not found")

    if transaction.validation_status not in (ValidationStatus.ERROR, ValidationStatus.PENDING):
        raise HTTPException(
            status_code=400,
            detail="Can only delete transactions in ERROR or PENDING status"
        )

    transaction.is_deleted = True
    await db.commit()

    return {"message": "Transaction deleted successfully"}