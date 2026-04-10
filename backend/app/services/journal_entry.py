"""
Journal Entry Generator Service.

Handles automatic generation of journal entries for revenue recognition.
"""

from datetime import date, datetime
from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID, uuid4

from sqlalchemy import select, and_, func
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import RevenueContract, RevenueSchedule, PerformanceObligation
from ..models.accounting import (
    JournalEntry,
    JournalEntryLine,
    AccountingType,
    AccountingSegment,
)
from ..models.system import Organization, AccountingCalendar


class JournalEntryGenerator:
    """Generates journal entries for revenue recognition."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id

    async def generate_period_entries(
        self,
        period_name: str,
        org_id: UUID,
    ) -> Dict[str, Any]:
        """
        Generate journal entries for a period.

        This creates JEs for:
        1. Revenue recognized in the period
        2. Deferred revenue movements
        3. Contract liability adjustments
        """
        result = {
            "period_name": period_name,
            "entries_created": 0,
            "total_debits": Decimal("0"),
            "total_credits": Decimal("0"),
            "errors": [],
        }

        try:
            # Get period
            period_result = await self.db.execute(
                select(AccountingCalendar)
                .where(AccountingCalendar.org_id == org_id)
                .where(AccountingCalendar.period_name == period_name)
            )
            period = period_result.scalar_one_or_none()

            if not period:
                raise ValueError(f"Period {period_name} not found")

            # Get organization
            org_result = await self.db.execute(
                select(Organization).where(Organization.id == org_id)
            )
            org = org_result.scalar_one_or_none()

            # Get accounting types configuration
            accounting_types = await self._get_accounting_types()

            # Get all schedules for the period
            schedules_result = await self.db.execute(
                select(RevenueSchedule)
                .where(RevenueSchedule.tenant_id == self.tenant_id)
                .where(RevenueSchedule.period_name == period_name)
                .where(RevenueSchedule.recognized_revenue > 0)
            )
            schedules = list(schedules_result.scalars().all())

            if not schedules:
                return result

            # Group schedules by contract
            contract_schedules: Dict[UUID, List[RevenueSchedule]] = {}
            for schedule in schedules:
                if schedule.rc_id not in contract_schedules:
                    contract_schedules[schedule.rc_id] = []
                contract_schedules[schedule.rc_id].append(schedule)

            # Generate JEs per contract
            for rc_id, rc_schedules in contract_schedules.items():
                try:
                    je = await self._create_contract_journal_entry(
                        rc_id,
                        rc_schedules,
                        period_name,
                        org,
                        accounting_types,
                    )
                    if je:
                        result["entries_created"] += 1
                        result["total_debits"] += je.total_debits
                        result["total_credits"] += je.total_credits
                except Exception as e:
                    result["errors"].append(f"Contract {rc_id}: {str(e)}")

            await self.db.commit()

        except Exception as e:
            result["errors"].append(str(e))

        return result

    async def _create_contract_journal_entry(
        self,
        rc_id: UUID,
        schedules: List[RevenueSchedule],
        period_name: str,
        org: Optional[Organization],
        accounting_types: Dict[str, AccountingType],
    ) -> Optional[JournalEntry]:
        """Create a journal entry for a contract's revenue in a period."""

        # Calculate total revenue for the period
        total_revenue = sum(s.recognized_revenue for s in schedules)

        if total_revenue <= 0:
            return None

        # Get contract
        contract_result = await self.db.execute(
            select(RevenueContract).where(RevenueContract.id == rc_id)
        )
        contract = contract_result.scalar_one_or_none()

        if not contract:
            return None

        # Get functional currency
        functional_currency = org.functional_currency if org else "USD"

        # Create journal entry header
        je_number = await self._generate_je_number(period_name)

        journal_entry = JournalEntry(
            id=uuid4(),
            tenant_id=self.tenant_id,
            org_id=contract.org_id,
            journal_number=je_number,
            period_name=period_name,
            journal_type="REVENUE_RECOGNITION",
            status="DRAFT",
            functional_currency=functional_currency,
            total_debits=Decimal("0"),
            total_credits=Decimal("0"),
            description=f"Revenue recognition for contract {contract.contract_number} - {period_name}",
        )

        self.db.add(journal_entry)
        await self.db.flush()  # Get the ID

        # Create journal lines
        line_number = 1

        # Debit: Deferred Revenue (Asset)
        dr_account_type = accounting_types.get("DEFERRED_REVENUE")
        if dr_account_type:
            await self._create_journal_line(
                journal_entry,
                line_number,
                dr_account_type,
                debit_amount=total_revenue,
                credit_amount=None,
                rc_id=rc_id,
                description=f"Revenue recognized - {contract.contract_number}",
            )
            line_number += 1

        # Credit: Revenue
        cr_account_type = accounting_types.get("REVENUE")
        if cr_account_type:
            await self._create_journal_line(
                journal_entry,
                line_number,
                cr_account_type,
                debit_amount=None,
                credit_amount=total_revenue,
                rc_id=rc_id,
                description=f"Revenue earned - {contract.contract_number}",
            )

        # Update totals
        journal_entry.total_debits = total_revenue
        journal_entry.total_credits = total_revenue

        return journal_entry

    async def _create_journal_line(
        self,
        journal_entry: JournalEntry,
        line_number: int,
        account_type: AccountingType,
        debit_amount: Optional[Decimal],
        credit_amount: Optional[Decimal],
        rc_id: Optional[UUID] = None,
        pob_id: Optional[UUID] = None,
        description: str = None,
    ):
        """Create a journal entry line."""
        line = JournalEntryLine(
            id=uuid4(),
            tenant_id=self.tenant_id,
            journal_entry_id=journal_entry.id,
            line_number=line_number,
            accounting_type_id=account_type.id,
            account_code=account_type.type_code,
            account_name=account_type.type_name,
            debit_amount=debit_amount,
            credit_amount=credit_amount,
            currency_code=journal_entry.functional_currency,
            rc_id=rc_id,
            pob_id=pob_id,
            description=description,
        )

        self.db.add(line)

    async def _get_accounting_types(self) -> Dict[str, AccountingType]:
        """Get accounting types configuration."""
        result = await self.db.execute(
            select(AccountingType).where(AccountingType.is_active == True)
        )
        types = list(result.scalars().all())

        return {t.type_code: t for t in types}

    async def _generate_je_number(self, period_name: str) -> str:
        """Generate a unique journal entry number."""
        # Get count of existing JEs for period
        result = await self.db.execute(
            select(func.count(JournalEntry.id))
            .where(JournalEntry.tenant_id == self.tenant_id)
            .where(JournalEntry.period_name == period_name)
        )
        count = result.scalar() or 0

        return f"JE-{period_name}-{count + 1:06d}"

    async def create_modification_entry(
        self,
        contract: RevenueContract,
        modification_type: str,
        adjustment_amount: Decimal,
        period_name: str,
    ) -> JournalEntry:
        """
        Create journal entry for contract modification.

        Handles cumulative catch-up, prospective, and retrospective adjustments.
        """
        # Get accounting types
        accounting_types = await self._get_accounting_types()

        # Get organization
        org_result = await self.db.execute(
            select(Organization).where(Organization.id == contract.org_id)
        )
        org = org_result.scalar_one_or_none()
        functional_currency = org.functional_currency if org else "USD"

        je_number = await self._generate_je_number(period_name)

        journal_entry = JournalEntry(
            id=uuid4(),
            tenant_id=self.tenant_id,
            org_id=contract.org_id,
            journal_number=je_number,
            period_name=period_name,
            journal_type=f"MODIFICATION_{modification_type}",
            status="DRAFT",
            functional_currency=functional_currency,
            total_debits=abs(adjustment_amount),
            total_credits=abs(adjustment_amount),
            description=f"Contract modification - {contract.contract_number}",
        )

        self.db.add(journal_entry)
        await self.db.flush()

        # Create lines based on modification type
        if modification_type == "CUMULATIVE_CATCH_UP":
            # Cumulative catch-up adjustment
            await self._create_cumulative_catchup_lines(
                journal_entry,
                contract,
                adjustment_amount,
                accounting_types,
            )
        elif modification_type == "PROSPECTIVE":
            # Prospective - future periods only, no immediate entry needed
            pass

        return journal_entry

    async def _create_cumulative_catchup_lines(
        self,
        journal_entry: JournalEntry,
        contract: RevenueContract,
        adjustment_amount: Decimal,
        accounting_types: Dict[str, AccountingType],
    ):
        """Create lines for cumulative catch-up adjustment."""
        line_number = 1

        if adjustment_amount > 0:
            # Additional revenue to recognize
            # Debit Deferred Revenue
            dr_type = accounting_types.get("DEFERRED_REVENUE")
            if dr_type:
                await self._create_journal_line(
                    journal_entry,
                    line_number,
                    dr_type,
                    debit_amount=adjustment_amount,
                    description=f"Cumulative catch-up - {contract.contract_number}",
                )
                line_number += 1

            # Credit Revenue
            cr_type = accounting_types.get("REVENUE")
            if cr_type:
                await self._create_journal_line(
                    journal_entry,
                    line_number,
                    cr_type,
                    credit_amount=adjustment_amount,
                    description=f"Cumulative catch-up - {contract.contract_number}",
                )
        else:
            # Revenue reduction
            abs_amount = abs(adjustment_amount)

            # Debit Revenue
            dr_type = accounting_types.get("REVENUE")
            if dr_type:
                await self._create_journal_line(
                    journal_entry,
                    line_number,
                    dr_type,
                    debit_amount=abs_amount,
                    description=f"Cumulative catch-up reversal - {contract.contract_number}",
                )
                line_number += 1

            # Credit Deferred Revenue
            cr_type = accounting_types.get("DEFERRED_REVENUE")
            if cr_type:
                await self._create_journal_line(
                    journal_entry,
                    line_number,
                    cr_type,
                    credit_amount=abs_amount,
                    description=f"Cumulative catch-up reversal - {contract.contract_number}",
                )

    async def create_vc_adjustment_entry(
        self,
        contract: RevenueContract,
        vc_amount: Decimal,
        period_name: str,
    ) -> JournalEntry:
        """Create journal entry for variable consideration adjustment."""
        accounting_types = await self._get_accounting_types()

        org_result = await self.db.execute(
            select(Organization).where(Organization.id == contract.org_id)
        )
        org = org_result.scalar_one_or_none()
        functional_currency = org.functional_currency if org else "USD"

        je_number = await self._generate_je_number(period_name)

        journal_entry = JournalEntry(
            id=uuid4(),
            tenant_id=self.tenant_id,
            org_id=contract.org_id,
            journal_number=je_number,
            period_name=period_name,
            journal_type="VC_ADJUSTMENT",
            status="DRAFT",
            functional_currency=functional_currency,
            total_debits=abs(vc_amount),
            total_credits=abs(vc_amount),
            description=f"Variable consideration adjustment - {contract.contract_number}",
        )

        self.db.add(journal_entry)

        return journal_entry