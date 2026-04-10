"""
Schedule Generator Service.

Generates and manages revenue schedules for performance obligations.
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID, uuid4
from calendar import monthrange

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import (
    RevenueContract,
    RevenueContractLine,
    PerformanceObligation,
    RevenueSchedule,
    RecognitionMethod,
)
from ..models.system import AccountingCalendar


class ScheduleGenerator:
    """Generates revenue schedules based on recognition method."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id

    async def generate_pob_schedules(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate revenue schedules for a performance obligation.

        Dispatches to the appropriate method based on recognition_method.
        """
        recognition_method = pob.recognition_method

        if recognition_method == RecognitionMethod.STRAIGHT_LINE:
            return await self._generate_straight_line(pob, contract)
        elif recognition_method == RecognitionMethod.POINT_IN_TIME:
            return await self._generate_point_in_time(pob, contract)
        elif recognition_method == RecognitionMethod.MILESTONE:
            return await self._generate_milestone(pob, contract)
        elif recognition_method == RecognitionMethod.USAGE_BASED:
            return await self._generate_usage_based(pob, contract)
        elif recognition_method == RecognitionMethod.RATABLE_WITH_VC:
            return await self._generate_ratable_with_vc(pob, contract)
        elif recognition_method == RecognitionMethod.IMMEDIATE:
            return await self._generate_immediate(pob, contract)
        else:
            raise ValueError(f"Unknown recognition method: {recognition_method}")

    async def _generate_straight_line(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate straight-line schedules.

        Revenue recognized evenly over the contract term.
        """
        schedules = []

        # Get term information
        start_date = pob.start_date or contract.contract_start_date
        end_date = pob.end_date or contract.contract_end_date

        if not start_date or not end_date:
            raise ValueError("Start date and end date required for straight-line recognition")

        # Calculate total months
        total_months = self._months_between(start_date, end_date)
        if total_months == 0:
            total_months = 1  # Minimum 1 month

        # Get periods in range
        periods = await self._get_periods_in_range(start_date, end_date)

        # Calculate monthly revenue
        total_amount = pob.allocated_ssp
        monthly_amount = total_amount / Decimal(total_months)

        remaining_amount = total_amount
        beginning_balance = total_amount

        for i, period in enumerate(periods):
            # Determine days in period
            period_days = (period.period_end_date - period.period_start_date).days + 1
            days_in_month = monthrange(period.period_end_date.year, period.period_end_date.month)[1]

            # Calculate proportional amount for partial periods
            if i == 0 and period.period_start_date < start_date:
                # First period - prorate from start_date
                days_active = (min(period.period_end_date, end_date) - start_date).days + 1
                period_amount = monthly_amount * Decimal(days_active) / Decimal(days_in_month)
            elif i == len(periods) - 1 and period.period_end_date > end_date:
                # Last period - prorate to end_date
                days_active = (end_date - period.period_start_date).days + 1
                period_amount = monthly_amount * Decimal(days_active) / Decimal(days_in_month)
            else:
                period_amount = monthly_amount

            # Adjust last period for rounding
            if i == len(periods) - 1:
                period_amount = remaining_amount

            schedule = RevenueSchedule(
                id=uuid4(),
                tenant_id=self.tenant_id,
                rc_id=contract.id,
                rc_line_id=pob.rc_line_id,
                pob_id=pob.id,
                period_name=period.period_name,
                period_start_date=period.period_start_date,
                period_end_date=period.period_end_date,
                beginning_balance=beginning_balance,
                new_revenue=Decimal("0"),  # Only for new contracts
                recognized_revenue=period_amount,
                adjustments=Decimal("0"),
                ending_balance=beginning_balance - period_amount,
                deferred_balance=beginning_balance - period_amount,
                recognition_method=RecognitionMethod.STRAIGHT_LINE,
                currency_code=contract.currency_code,
            )

            schedules.append(schedule)
            beginning_balance = schedule.ending_balance
            remaining_amount -= period_amount

        return schedules

    async def _generate_point_in_time(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate point-in-time schedule.

        Revenue recognized when control transfers (delivery date).
        """
        # Get delivery/completion date
        delivery_date = pob.delivery_date or contract.contract_end_date

        if not delivery_date:
            raise ValueError("Delivery date required for point-in-time recognition")

        # Get period for delivery date
        period = await self._get_period_for_date(delivery_date)

        if not period:
            raise ValueError(f"No accounting period found for date {delivery_date}")

        # Single schedule for full amount
        schedule = RevenueSchedule(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=contract.id,
            rc_line_id=pob.rc_line_id,
            pob_id=pob.id,
            period_name=period.period_name,
            period_start_date=period.period_start_date,
            period_end_date=period.period_end_date,
            beginning_balance=Decimal("0"),
            new_revenue=pob.allocated_ssp,
            recognized_revenue=pob.allocated_ssp,
            adjustments=Decimal("0"),
            ending_balance=Decimal("0"),
            deferred_balance=Decimal("0"),
            recognition_method=RecognitionMethod.POINT_IN_TIME,
            currency_code=contract.currency_code,
        )

        return [schedule]

    async def _generate_milestone(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate milestone-based schedules.

        Revenue recognized when milestones are achieved.
        """
        # Milestone amounts come from POB milestones
        milestones = pob.milestones if hasattr(pob, 'milestones') and pob.milestones else []

        if not milestones:
            # If no milestones defined, fall back to point-in-time
            return await self._generate_point_in_time(pob, contract)

        schedules = []
        total_amount = pob.allocated_ssp

        for milestone in milestones:
            milestone_date = milestone.get("expected_date")
            milestone_amount = Decimal(str(milestone.get("amount", "0")))
            milestone_status = milestone.get("status", "PENDING")

            if not milestone_date:
                continue

            period = await self._get_period_for_date(milestone_date)
            if not period:
                continue

            recognized_amount = milestone_amount if milestone_status == "COMPLETED" else Decimal("0")

            schedule = RevenueSchedule(
                id=uuid4(),
                tenant_id=self.tenant_id,
                rc_id=contract.id,
                rc_line_id=pob.rc_line_id,
                pob_id=pob.id,
                period_name=period.period_name,
                period_start_date=period.period_start_date,
                period_end_date=period.period_end_date,
                beginning_balance=Decimal("0"),
                new_revenue=milestone_amount,
                recognized_revenue=recognized_amount,
                adjustments=Decimal("0"),
                ending_balance=milestone_amount - recognized_amount,
                deferred_balance=milestone_amount - recognized_amount,
                recognition_method=RecognitionMethod.MILESTONE,
                currency_code=contract.currency_code,
            )

            schedules.append(schedule)

        return schedules

    async def _generate_usage_based(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate usage-based schedules.

        Revenue recognized based on actual usage vs. expected usage.
        """
        # For usage-based, we create a single schedule per period based on usage
        # This would be updated as usage data comes in

        start_date = pob.start_date or contract.contract_start_date
        end_date = pob.end_date or contract.contract_end_date

        if not start_date or not end_date:
            raise ValueError("Start date and end date required for usage-based recognition")

        periods = await self._get_periods_in_range(start_date, end_date)

        schedules = []
        total_amount = pob.allocated_ssp

        # Create placeholder schedules - actual amounts updated as usage is recorded
        for period in periods:
            schedule = RevenueSchedule(
                id=uuid4(),
                tenant_id=self.tenant_id,
                rc_id=contract.id,
                rc_line_id=pob.rc_line_id,
                pob_id=pob.id,
                period_name=period.period_name,
                period_start_date=period.period_start_date,
                period_end_date=period.period_end_date,
                beginning_balance=total_amount,
                new_revenue=Decimal("0"),
                recognized_revenue=Decimal("0"),  # Updated when usage recorded
                adjustments=Decimal("0"),
                ending_balance=total_amount,
                deferred_balance=total_amount,
                recognition_method=RecognitionMethod.USAGE_BASED,
                currency_code=contract.currency_code,
            )

            schedules.append(schedule)

        return schedules

    async def _generate_ratable_with_vc(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate ratable schedule with variable consideration.

        Revenue recognized ratably, with VC adjustments applied as estimated.
        """
        # Base straight-line schedule
        base_schedules = await self._generate_straight_line(pob, contract)

        # Apply VC constraint
        vc_amount = pob.vc_constrained_amount or Decimal("0")
        vc_timing = pob.vc_timing or "PER_PERIOD"

        if vc_amount > 0:
            total_periods = len(base_schedules)

            for i, schedule in enumerate(base_schedules):
                # Add VC to recognized amount
                if vc_timing == "UPFRONT":
                    # All VC recognized in first period
                    if i == 0:
                        schedule.recognized_revenue += vc_amount
                        schedule.ending_balance -= vc_amount
                        schedule.deferred_balance -= vc_amount
                elif vc_timing == "PER_PERIOD":
                    # VC spread across periods
                    vc_per_period = vc_amount / Decimal(total_periods)
                    if i == total_periods - 1:
                        # Adjust for rounding in last period
                        vc_per_period = vc_amount - (vc_per_period * (total_periods - 1))

                    schedule.recognized_revenue += vc_per_period
                    schedule.ending_balance -= vc_per_period
                    schedule.deferred_balance -= vc_per_period

        return base_schedules

    async def _generate_immediate(
        self,
        pob: PerformanceObligation,
        contract: RevenueContract,
    ) -> List[RevenueSchedule]:
        """
        Generate immediate recognition schedule.

        All revenue recognized in the current period.
        """
        current_period = await self._get_current_period()

        if not current_period:
            # Fall back to contract start date period
            if contract.contract_start_date:
                current_period = await self._get_period_for_date(contract.contract_start_date)
            else:
                raise ValueError("Cannot determine current period for immediate recognition")

        schedule = RevenueSchedule(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=contract.id,
            rc_line_id=pob.rc_line_id,
            pob_id=pob.id,
            period_name=current_period.period_name,
            period_start_date=current_period.period_start_date,
            period_end_date=current_period.period_end_date,
            beginning_balance=Decimal("0"),
            new_revenue=pob.allocated_ssp,
            recognized_revenue=pob.allocated_ssp,
            adjustments=Decimal("0"),
            ending_balance=Decimal("0"),
            deferred_balance=Decimal("0"),
            recognition_method=RecognitionMethod.IMMEDIATE,
            currency_code=contract.currency_code,
        )

        return [schedule]

    async def regenerate_contract_schedules(self, contract_id: str) -> Dict[str, Any]:
        """
        Regenerate all schedules for a contract.

        Used when allocations change or contract is modified.
        """
        result = {
            "contract_id": contract_id,
            "schedules_created": 0,
            "errors": [],
        }

        try:
            # Get contract
            contract_result = await self.db.execute(
                select(RevenueContract).where(RevenueContract.id == UUID(contract_id))
            )
            contract = contract_result.scalar_one_or_none()

            if not contract:
                raise ValueError(f"Contract {contract_id} not found")

            # Get all POBs for contract
            pobs_result = await self.db.execute(
                select(PerformanceObligation)
                .where(PerformanceObligation.rc_id == contract.id)
            )
            pobs = list(pobs_result.scalars().all())

            # Delete existing schedules
            # In production, we'd soft-delete or archive

            # Generate new schedules
            for pob in pobs:
                schedules = await self.generate_pob_schedules(pob, contract)
                for schedule in schedules:
                    self.db.add(schedule)
                result["schedules_created"] += len(schedules)

            await self.db.commit()

        except Exception as e:
            result["errors"].append(str(e))

        return result

    def _months_between(self, start_date: date, end_date: date) -> int:
        """Calculate months between two dates."""
        return (end_date.year - start_date.year) * 12 + (end_date.month - start_date.month) + 1

    async def _get_periods_in_range(
        self,
        start_date: date,
        end_date: date,
    ) -> List[AccountingCalendar]:
        """Get accounting periods within a date range."""
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.period_start_date <= end_date)
            .where(AccountingCalendar.period_end_date >= start_date)
            .where(AccountingCalendar.period_status.in_(["OPEN", "FUTURE"]))
            .order_by(AccountingCalendar.period_start_date)
        )
        return list(result.scalars().all())

    async def _get_period_for_date(self, target_date: date) -> Optional[AccountingCalendar]:
        """Get accounting period for a specific date."""
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.period_start_date <= target_date)
            .where(AccountingCalendar.period_end_date >= target_date)
        )
        return result.scalar_one_or_none()

    async def _get_current_period(self) -> Optional[AccountingCalendar]:
        """Get the current open accounting period."""
        today = date.today()
        result = await self.db.execute(
            select(AccountingCalendar)
            .where(AccountingCalendar.period_start_date <= today)
            .where(AccountingCalendar.period_end_date >= today)
            .where(AccountingCalendar.period_status == "OPEN")
        )
        return result.scalar_one_or_none()