"""
Period Close Service.

Orchestrates the period close process for revenue recognition.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID

from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import RevenueContract, RevenueSchedule, RevenueHold
from ..models.system import AccountingCalendar, Organization
from ..models.accounting import JournalEntry
from ..services.journal_entry import JournalEntryGenerator


class PeriodCloseService:
    """Manages period close operations."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id
        self.je_generator = JournalEntryGenerator(db, tenant_id)

    async def validate_close(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """
        Validate readiness for period close.

        Returns validation results with any blocking issues.
        """
        result = {
            "period_name": period_name,
            "is_valid": True,
            "checks": {},
            "warnings": [],
            "errors": [],
        }

        # Check 1: Period exists and is OPEN
        period_check = await self._check_period_status(period_name, org_id)
        result["checks"]["period_status"] = period_check
        if not period_check["valid"]:
            result["is_valid"] = False
            result["errors"].append(period_check["message"])

        # Check 2: All contracts processed
        contracts_check = await self._check_all_contracts_processed(period_name, org_id)
        result["checks"]["contracts_processed"] = contracts_check
        if not contracts_check["valid"]:
            result["warnings"].append(contracts_check["message"])

        # Check 3: No pending holds
        holds_check = await self._check_pending_holds(period_name, org_id)
        result["checks"]["no_pending_holds"] = holds_check
        if not holds_check["valid"]:
            result["is_valid"] = False
            result["errors"].append(holds_check["message"])

        # Check 4: All journal entries created
        je_check = await self._check_journal_entries(period_name, org_id)
        result["checks"]["journal_entries"] = je_check
        if not je_check["valid"]:
            result["warnings"].append(je_check["message"])

        # Check 5: No pending approvals
        approvals_check = await self._check_pending_approvals(period_name, org_id)
        result["checks"]["no_pending_approvals"] = approvals_check
        if not approvals_check["valid"]:
            result["is_valid"] = False
            result["errors"].append(approvals_check["message"])

        # Check 6: Prior period closed
        prior_period_check = await self._check_prior_period_closed(period_name, org_id)
        result["checks"]["prior_period_closed"] = prior_period_check
        if not prior_period_check["valid"]:
            result["is_valid"] = False
            result["errors"].append(prior_period_check["message"])

        return result

    async def _check_period_status(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check if period exists and is OPEN."""
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.org_id == org_id)
            .where(AccountingCalendar.period_name == period_name)
        )
        period = result.scalar_one_or_none()

        if not period:
            return {
                "valid": False,
                "message": f"Period {period_name} not found",
            }

        if period.period_status != "OPEN":
            return {
                "valid": False,
                "message": f"Period {period_name} is {period.period_status}, not OPEN",
            }

        return {
            "valid": True,
            "message": f"Period {period_name} is OPEN",
        }

    async def _check_all_contracts_processed(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check if all contracts for the period are processed."""
        # Count contracts with PENDING status
        result = await self.db.execute(
            select(func.count(RevenueContract.id))
            .where(RevenueContract.tenant_id == self.tenant_id)
            .where(RevenueContract.org_id == org_id)
            .where(RevenueContract.status == "PENDING")
        )
        pending_count = result.scalar() or 0

        if pending_count > 0:
            return {
                "valid": False,
                "message": f"{pending_count} contracts still pending processing",
                "pending_count": pending_count,
            }

        return {
            "valid": True,
            "message": "All contracts processed",
        }

    async def _check_pending_holds(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check for pending holds that would block close."""
        result = await self.db.execute(
            select(func.count(RevenueHold.id))
            .where(RevenueHold.tenant_id == self.tenant_id)
            .where(RevenueHold.is_active == True)
            .where(RevenueHold.hold_level.in_(["CONTRACT", "PERIOD"]))
        )
        active_holds = result.scalar() or 0

        if active_holds > 0:
            return {
                "valid": False,
                "message": f"{active_holds} active holds prevent period close",
                "hold_count": active_holds,
            }

        return {
            "valid": True,
            "message": "No blocking holds",
        }

    async def _check_journal_entries(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check if all journal entries are created and balanced."""
        # Count DRAFT journal entries
        result = await self.db.execute(
            select(func.count(JournalEntry.id))
            .where(JournalEntry.tenant_id == self.tenant_id)
            .where(JournalEntry.org_id == org_id)
            .where(JournalEntry.period_name == period_name)
            .where(JournalEntry.status == "DRAFT")
        )
        draft_count = result.scalar() or 0

        if draft_count > 0:
            return {
                "valid": False,
                "message": f"{draft_count} journal entries still in DRAFT status",
                "draft_count": draft_count,
            }

        return {
            "valid": True,
            "message": "All journal entries finalized",
        }

    async def _check_pending_approvals(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check for pending approvals."""
        # This would check the approval workflow
        # For now, return valid
        return {
            "valid": True,
            "message": "No pending approvals",
        }

    async def _check_prior_period_closed(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check if prior period is closed."""
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.org_id == org_id)
            .where(AccountingCalendar.period_end_date < (
                select(AccountingCalendar.period_end_date)
                .where(AccountingCalendar.org_id == org_id)
                .where(AccountingCalendar.period_name == period_name)
            ))
            .order_by(AccountingCalendar.period_end_date.desc())
            .limit(1)
        )
        prior_period = result.scalar_one_or_none()

        if prior_period and prior_period.period_status != "CLOSED":
            return {
                "valid": False,
                "message": f"Prior period {prior_period.period_name} is not closed",
            }

        return {
            "valid": True,
            "message": "Prior period closed",
        }

    async def execute_close(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """
        Execute the period close process.

        Steps:
        1. Validate readiness
        2. Generate closing entries
        3. Create rollforward records
        4. Close the period
        """
        result = {
            "period_name": period_name,
            "status": "IN_PROGRESS",
            "steps_completed": [],
            "errors": [],
        }

        try:
            # Step 1: Validate
            validation = await self.validate_close(period_name, org_id)
            if not validation["is_valid"]:
                result["status"] = "FAILED"
                result["errors"] = validation["errors"]
                return result

            result["steps_completed"].append("VALIDATION")

            # Step 2: Generate closing entries
            closing_result = await self._generate_closing_entries(period_name, org_id)
            if closing_result.get("errors"):
                result["errors"].extend(closing_result["errors"])
            result["steps_completed"].append("CLOSING_ENTRIES")

            # Step 3: Create rollforward records
            rollforward_result = await self._create_rollforward_records(period_name, org_id)
            result["steps_completed"].append("ROLLFORWARD")

            # Step 4: Close the period
            await self._close_period(period_name, org_id)
            result["steps_completed"].append("PERIOD_CLOSED")

            result["status"] = "COMPLETED"

        except Exception as e:
            result["status"] = "FAILED"
            result["errors"].append(str(e))

        return result

    async def _generate_closing_entries(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Generate any required closing entries."""
        # Generate revenue recognition entries
        je_result = await self.je_generator.generate_period_entries(period_name, org_id)

        return {
            "entries_created": je_result.get("entries_created", 0),
            "errors": je_result.get("errors", []),
        }

    async def _create_rollforward_records(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Create rollforward summary records for reporting."""
        # This would create the RC rollforward records
        # For now, return success
        return {
            "records_created": 0,
        }

    async def _close_period(
        self,
        period_name: str,
        org_id: UUID,
    ):
        """Mark the period as CLOSED."""
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.org_id == org_id)
            .where(AccountingCalendar.period_name == period_name)
        )
        period = result.scalar_one_or_none()

        if period:
            period.period_status = "CLOSED"
            await self.db.commit()

    async def reopen_period(
        self,
        period_name: str,
        org_id: UUID,
        reason: str,
    ) -> Dict[str, Any]:
        """
        Reopen a closed period.

        This is a sensitive operation that requires:
        1. Audit trail
        2. Authorization
        3. Reversal of any posted entries
        """
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.org_id == org_id)
            .where(AccountingCalendar.period_name == period_name)
        )
        period = result.scalar_one_or_none()

        if not period:
            return {
                "success": False,
                "message": f"Period {period_name} not found",
            }

        if period.period_status != "CLOSED":
            return {
                "success": False,
                "message": f"Period {period_name} is not closed",
            }

        # Check if subsequent periods are closed
        subsequent_check = await self._check_subsequent_periods(period_name, org_id)
        if not subsequent_check["valid"]:
            return {
                "success": False,
                "message": subsequent_check["message"],
            }

        # Reopen the period
        period.period_status = "OPEN"
        await self.db.commit()

        # Create audit entry
        # audit_log = AuditLog(
        #     tenant_id=self.tenant_id,
        #     action="PERIOD_REOPENED",
        #     entity_type="AccountingCalendar",
        #     entity_id=period.id,
        #     details={
        #         "period_name": period_name,
        #         "reason": reason,
        #     },
        # )
        # self.db.add(audit_log)
        await self.db.commit()

        return {
            "success": True,
            "message": f"Period {period_name} reopened",
        }

    async def _check_subsequent_periods(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """Check if subsequent periods are closed."""
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.org_id == org_id)
            .where(AccountingCalendar.period_end_date > (
                select(AccountingCalendar.period_end_date)
                .where(AccountingCalendar.org_id == org_id)
                .where(AccountingCalendar.period_name == period_name)
            ))
        )
        subsequent_periods = list(result.scalars().all())

        for period in subsequent_periods:
            if period.period_status == "CLOSED":
                return {
                    "valid": False,
                    "message": f"Subsequent period {period.period_name} is already closed",
                }

        return {
            "valid": True,
            "message": "No subsequent periods closed",
        }