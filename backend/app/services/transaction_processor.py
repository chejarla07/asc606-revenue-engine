"""
Transaction Processor Service.

Handles validation and processing of staging transactions.
"""

from datetime import date
from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.transactions import StagingTransaction, TransactionLine
from ..services.rc_grouping import RCGroupingEngine
from ..services.pob_assignment import POBAssignmentEngine
from ..services.ssp_catalog import SSPCatalogService
from ..services.allocation import AllocationEngine


class TransactionProcessor:
    """Processes staging transactions through ASC 606 workflow."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id
        self.rc_engine = RCGroupingEngine(db, tenant_id)
        self.pob_engine = POBAssignmentEngine(db, tenant_id)
        self.ssp_service = SSPCatalogService(db, tenant_id)
        self.allocation_engine = AllocationEngine(db, tenant_id)

    async def validate_batch(self, transaction_ids: List[str]) -> Dict[str, Any]:
        """Validate a batch of transactions."""
        results = {
            "validated": [],
            "errors": [],
        }

        for txn_id in transaction_ids:
            try:
                result = await db.execute(
                    select(StagingTransaction)
                    .where(StagingTransaction.id == UUID(txn_id))
                )
                transaction = result.scalar_one_or_none()

                if transaction:
                    errors = await self.validate_transaction(transaction)
                    if errors:
                        results["errors"].append({
                            "transaction_id": txn_id,
                            "errors": errors,
                        })
                    else:
                        results["validated"].append(txn_id)

            except Exception as e:
                results["errors"].append({
                    "transaction_id": txn_id,
                    "errors": [str(e)],
                })

        return results

    async def validate_transaction(self, transaction: StagingTransaction) -> List[str]:
        """
        Validate a staging transaction.

        Checks:
        1. Required fields present
        2. Customer information
        3. Line items validity
        4. Amount calculations
        5. Date logic
        """
        errors = []

        # Check required fields
        if not transaction.source_id:
            errors.append("source_id is required")

        if not transaction.source_date:
            errors.append("source_date is required")

        if not transaction.customer_id and not transaction.customer_name:
            errors.append("customer_id or customer_name is required")

        if not transaction.total_amount or transaction.total_amount <= 0:
            errors.append("total_amount must be positive")

        # Get transaction lines
        lines_result = await self.db.execute(
            select(TransactionLine)
            .where(TransactionLine.staging_transaction_id == transaction.id)
            .order_by(TransactionLine.line_number)
        )
        lines = list(lines_result.scalars().all())

        if not lines:
            errors.append("Transaction must have at least one line")
        else:
            # Validate lines
            calculated_total = Decimal("0")
            for line in lines:
                line_errors = self._validate_line(line)
                errors.extend(line_errors)
                calculated_total += line.total_amount

            # Check total matches
            if lines and abs(calculated_total - transaction.total_amount) > Decimal("0.01"):
                errors.append(
                    f"Line totals ({calculated_total}) don't match transaction total ({transaction.total_amount})"
                )

        # Update transaction status
        if errors:
            transaction.status = "ERROR"
            transaction.validation_errors = errors
            transaction.error_count = len(errors)
        else:
            transaction.status = "VALIDATED"
            transaction.validation_errors = []
            transaction.error_count = 0

        await self.db.commit()

        return errors

    def _validate_line(self, line: TransactionLine) -> List[str]:
        """Validate a transaction line."""
        errors = []

        if not line.product_code:
            errors.append(f"Line {line.line_number}: product_code is required")

        if not line.unit_price or line.unit_price < 0:
            errors.append(f"Line {line.line_number}: unit_price must be non-negative")

        if line.quantity and line.quantity < 0:
            errors.append(f"Line {line.line_number}: quantity must be non-negative")

        if line.start_date and line.end_date:
            if line.start_date > line.end_date:
                errors.append(
                    f"Line {line.line_number}: start_date cannot be after end_date"
                )

        if not line.total_amount or line.total_amount < 0:
            errors.append(f"Line {line.line_number}: total_amount must be non-negative")

        return errors

    async def process_transaction(self, transaction_id: str) -> Dict[str, Any]:
        """
        Process a validated transaction through ASC 606 workflow.

        Steps:
        1. RC Grouping (Step 1)
        2. POB Assignment (Step 2)
        3. SSP Determination (Step 3)
        4. Allocation (Step 4)
        5. Schedule Generation (Step 5)
        """
        result = {
            "transaction_id": transaction_id,
            "status": "PROCESSING",
            "steps_completed": [],
            "errors": [],
        }

        try:
            # Get transaction
            txn_result = await self.db.execute(
                select(StagingTransaction)
                .where(StagingTransaction.id == UUID(transaction_id))
            )
            transaction = txn_result.scalar_one_or_none()

            if not transaction:
                raise ValueError(f"Transaction {transaction_id} not found")

            if transaction.status != "VALIDATED":
                raise ValueError(f"Transaction must be VALIDATED, current status: {transaction.status}")

            # Step 1: RC Grouping
            rc = await self.rc_engine.group_transaction(transaction)
            result["rc_id"] = str(rc.id)
            result["steps_completed"].append("RC_GROUPING")

            # Step 2: POB Assignment
            pobs = await self.pob_engine.assign_pobs(rc)
            result["pob_count"] = len(pobs)
            result["steps_completed"].append("POB_ASSIGNMENT")

            # Step 3: SSP Determination & Step 4: Allocation
            allocations = await self.allocation_engine.allocate_transaction_price(rc)
            result["allocation_count"] = len(allocations)
            result["steps_completed"].append("ALLOCATION")

            # Update transaction status
            transaction.status = "PROCESSED"
            await self.db.commit()

            result["status"] = "COMPLETED"

        except Exception as e:
            result["status"] = "FAILED"
            result["errors"].append(str(e))

            # Update transaction status
            try:
                txn_result = await self.db.execute(
                    select(StagingTransaction)
                    .where(StagingTransaction.id == UUID(transaction_id))
                )
                transaction = txn_result.scalar_one_or_none()
                if transaction:
                    transaction.status = "ERROR"
                    transaction.error_count = (transaction.error_count or 0) + 1
                    transaction.validation_errors = (transaction.validation_errors or []) + [str(e)]
                    await self.db.commit()
            except Exception:
                pass

        return result

    async def validate_and_process(self, transaction_id: str) -> Dict[str, Any]:
        """Validate and then process a transaction."""
        txn_result = await self.db.execute(
            select(StagingTransaction)
            .where(StagingTransaction.id == UUID(transaction_id))
        )
        transaction = txn_result.scalar_one_or_none()

        if not transaction:
            return {
                "transaction_id": transaction_id,
                "status": "FAILED",
                "errors": ["Transaction not found"],
            }

        # Validate first
        errors = await self.validate_transaction(transaction)

        if errors:
            return {
                "transaction_id": transaction_id,
                "status": "VALIDATION_FAILED",
                "errors": errors,
            }

        # Then process
        return await self.process_transaction(transaction_id)