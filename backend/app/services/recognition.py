"""
Revenue Recognition Engine.

Implements ASC 606 Step 5: Recognize Revenue When (or As) the Entity
Satisfies a Performance Obligation.

Supports 6 recognition methods:
1. Straight-line (over time)
2. Point in time
3. Milestone-based
4. Usage-based (immediate)
5. Ratable with VC
6. Immediate (open period)
"""

from datetime import date, timedelta
from decimal import Decimal
from typing import List, Optional, Tuple
from uuid import UUID, uuid4

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import (
    RevenueContract,
    RevenueContractLine,
    PerformanceObligation,
    RevenueSchedule,
    RevenueScheduleLine,
    ScheduleType,
)
from ..models.policy import POBTemplate, RecognitionMethod, RecognitionBasis


class RecognitionEngine:
    """
    Revenue Recognition Engine.

    Generates period-by-period recognition schedules for performance obligations.
    """

    # Number of days per month for straight-line calculation
    DAYS_PER_MONTH_AVG = 30.44
    DAYS_PER_YEAR = 365.25

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        """
        Initialize the Recognition Engine.

        Args:
            db: Database session
            tenant_id: Current tenant ID for RLS
        """
        self.db = db
        self.tenant_id = tenant_id

    async def generate_schedule(
        self,
        pob_id: UUID,
        schedule_type: ScheduleType = ScheduleType.ACTUAL,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> RevenueSchedule:
        """
        Generate recognition schedule for a Performance Obligation.

        Args:
            pob_id: Performance Obligation ID
            schedule_type: ACTUAL or FORECAST schedule
            periods: Optional list of (start_date, end_date) tuples for periods

        Returns:
            Generated Revenue Schedule
        """
        # Fetch POB
        result = await self.db.execute(
            select(PerformanceObligation)
            .where(
                and_(
                    PerformanceObligation.id == pob_id,
                    PerformanceObligation.tenant_id == self.tenant_id,
                )
            )
        )
        pob = result.scalar_one_or_none()

        if not pob:
            raise ValueError(f"POB {pob_id} not found")

        # Get recognition method from template
        recognition_method = await self._get_recognition_method(pob.pob_template_id)

        # Generate schedule based on method
        if recognition_method == RecognitionMethod.STRAIGHT_LINE:
            schedule_lines = await self._straight_line_schedule(pob, periods)
        elif recognition_method == RecognitionMethod.POINT_IN_TIME:
            schedule_lines = await self._point_in_time_schedule(pob, periods)
        elif recognition_method == RecognitionMethod.MILESTONE:
            schedule_lines = await self._milestone_schedule(pob, periods)
        elif recognition_method == RecognitionMethod.USAGE_BASED:
            schedule_lines = await self._usage_based_schedule(pob, periods)
        elif recognition_method == RecognitionMethod.RATABLE_WITH_VC:
            schedule_lines = await self._ratable_with_vc_schedule(pob, periods)
        elif recognition_method == RecognitionMethod.IMMEDIATE:
            schedule_lines = await self._immediate_schedule(pob, periods)
        else:
            raise ValueError(f"Unknown recognition method: {recognition_method}")

        # Calculate totals
        total_scheduled = sum(line.scheduled_amount for line in schedule_lines)

        # Create schedule header
        schedule = RevenueSchedule(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_id=pob.rc_id,
            pob_id=pob.id,
            schedule_type=schedule_type,
            scheduled_amount=total_scheduled,
            released_amount=Decimal("0"),
            deferred_amount=total_scheduled,
            currency_code="USD",  # Would get from contract
            functional_currency_code="USD",
            reporting_currency_code="USD",
            is_released=False,
        )

        self.db.add(schedule)
        await self.db.flush()

        # Link schedule lines
        for line in schedule_lines:
            line.schedule_id = schedule.id

        return schedule

    async def _straight_line_schedule(
        self,
        pob: PerformanceObligation,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> List[RevenueScheduleLine]:
        """
        Generate straight-line recognition schedule.

        Revenue is recognized evenly over the POB term.
        Daily rate = Total Amount / Total Days
        Per period = Daily rate × Days in period within term

        Args:
            pob: Performance Obligation
            periods: Optional custom periods

        Returns:
            List of schedule lines
        """
        total_amount = pob.total_allocated_amount
        start_date = pob.start_date
        end_date = pob.end_date or start_date + timedelta(days=365)  # Default 1 year

        # Calculate total days
        total_days = (end_date - start_date).days + 1
        daily_rate = total_amount / Decimal(total_days)

        # Get periods (use provided or generate monthly)
        if not periods:
            periods = self._generate_monthly_periods(start_date, end_date)

        schedule_lines = []
        line_number = 1

        for period_start, period_end in periods:
            # Calculate days within POB term for this period
            effective_start = max(period_start, start_date)
            effective_end = min(period_end, end_date)

            if effective_start > effective_end:
                continue  # Period outside POB term

            days_in_period = (effective_end - effective_start).days + 1
            period_amount = daily_rate * Decimal(days_in_period)

            # Get period name
            period_name = period_start.strftime("%Y-%m")

            line = RevenueScheduleLine(
                id=uuid4(),
                tenant_id=self.tenant_id,
                line_number=line_number,
                recognition_date=effective_start,
                scheduled_amount=period_amount,
                recognized_amount=Decimal("0"),
                status="PENDING",
            )
            schedule_lines.append(line)
            line_number += 1

        return schedule_lines

    async def _point_in_time_schedule(
        self,
        pob: PerformanceObligation,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> List[RevenueScheduleLine]:
        """
        Generate point-in-time recognition schedule.

        Revenue is recognized when control transfers (delivery/acceptance).
        Full amount recognized in a single period.

        Args:
            pob: Performance Obligation
            periods: Optional custom periods

        Returns:
            List with single schedule line
        """
        # For point-in-time, create single line at satisfaction date
        # The satisfaction date would be set by delivery event
        recognition_date = pob.satisfaction_date or pob.start_date

        line = RevenueScheduleLine(
            id=uuid4(),
            tenant_id=self.tenant_id,
            line_number=1,
            recognition_date=recognition_date,
            scheduled_amount=pob.total_allocated_amount,
            recognized_amount=Decimal("0"),
            status="PENDING",
        )

        return [line]

    async def _milestone_schedule(
        self,
        pob: PerformanceObligation,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> List[RevenueScheduleLine]:
        """
        Generate milestone-based recognition schedule.

        Revenue recognized when milestones are completed.
        Each milestone has a completion percentage.

        Args:
            pob: Performance Obligation
            periods: Optional custom periods

        Returns:
            List of schedule lines per milestone
        """
        # Milestones would be stored separately
        # For now, return empty - would be populated by milestone events
        return []

    async def _usage_based_schedule(
        self,
        pob: PerformanceObligation,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> List[RevenueScheduleLine]:
        """
        Generate usage-based recognition schedule.

        Revenue recognized as usage events occur.
        Schedule lines created dynamically from usage events.

        Args:
            pob: Performance Obligation
            periods: Optional custom periods

        Returns:
            Empty list (populated by usage events)
        """
        # Usage-based schedules are created dynamically from events
        # This would be populated by the consumption module
        return []

    async def _ratable_with_vc_schedule(
        self,
        pob: PerformanceObligation,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> List[RevenueScheduleLine]:
        """
        Generate ratable schedule with variable consideration.

        Base schedule is straight-line, but amount per period
        adjusts based on VC estimates.

        Args:
            pob: Performance Obligation
            periods: Optional custom periods

        Returns:
            List of schedule lines with VC adjustment
        """
        # Generate base straight-line schedule
        base_lines = await self._straight_line_schedule(pob, periods)

        # Apply VC adjustment (would come from VC module)
        # For now, return base lines
        return base_lines

    async def _immediate_schedule(
        self,
        pob: PerformanceObligation,
        periods: Optional[List[Tuple[date, date]]] = None,
    ) -> List[RevenueScheduleLine]:
        """
        Generate immediate recognition schedule.

        Full amount recognized in current open period.

        Args:
            pob: Performance Obligation
            periods: Optional custom periods

        Returns:
            List with single schedule line for current period
        """
        # Get current open period (would query accounting_calendar)
        current_period_start = date.today().replace(day=1)
        current_period_end = (current_period_start + timedelta(days=32)).replace(day=1) - timedelta(days=1)

        line = RevenueScheduleLine(
            id=uuid4(),
            tenant_id=self.tenant_id,
            line_number=1,
            recognition_date=current_period_start,
            scheduled_amount=pob.total_allocated_amount,
            recognized_amount=Decimal("0"),
            status="PENDING",
        )

        return [line]

    def _generate_monthly_periods(
        self,
        start_date: date,
        end_date: date,
    ) -> List[Tuple[date, date]]:
        """
        Generate monthly periods between start and end dates.

        Args:
            start_date: Start date
            end_date: End date

        Returns:
            List of (period_start, period_end) tuples
        """
        periods = []
        current = start_date.replace(day=1)

        while current <= end_date:
            # Get last day of month
            if current.month == 12:
                next_month = current.replace(year=current.year + 1, month=1)
            else:
                next_month = current.replace(month=current.month + 1)
            period_end = next_month - timedelta(days=1)

            # Adjust for actual term boundaries
            actual_start = max(current, start_date)
            actual_end = min(period_end, end_date)

            if actual_start <= actual_end:
                periods.append((actual_start, actual_end))

            current = next_month

        return periods

    async def _get_recognition_method(
        self,
        pob_template_id: Optional[UUID],
    ) -> RecognitionMethod:
        """Get recognition method from POB template."""
        if not pob_template_id:
            return RecognitionMethod.STRAIGHT_LINE

        result = await self.db.execute(
            select(POBTemplate.recognition_method).where(
                POBTemplate.id == pob_template_id
            )
        )
        method = result.scalar_one_or_none()
        return RecognitionMethod(method) if method else RecognitionMethod.STRAIGHT_LINE

    async def release_period(
        self,
        period_name: str,
        contract_ids: Optional[List[UUID]] = None,
    ) -> int:
        """
        Release revenue for a specific period.

        Creates journal entries for all unreleased schedules in the period.

        Args:
            period_name: Period to release (e.g., "2024-01")
            contract_ids: Optional list of contract IDs to release (None = all)

        Returns:
            Number of schedules released
        """
        # Build query for unreleased schedules in period
        query = select(RevenueSchedule).where(
            and_(
                RevenueSchedule.tenant_id == self.tenant_id,
                RevenueSchedule.period_name == period_name,
                RevenueSchedule.is_released == False,
            )
        )

        if contract_ids:
            query = query.where(RevenueSchedule.rc_id.in_(contract_ids))

        result = await self.db.execute(query)
        schedules = list(result.scalars().all())

        released_count = 0

        for schedule in schedules:
            # Update schedule status
            schedule.is_released = True
            schedule.released_at = date.today()
            schedule.released_amount = schedule.scheduled_amount
            schedule.deferred_amount = Decimal("0")

            # Update POB
            await self._update_pob_amounts(schedule.pob_id, schedule.scheduled_amount)

            released_count += 1

        await self.db.flush()
        return released_count

    async def _update_pob_amounts(
        self,
        pob_id: UUID,
        released_amount: Decimal,
    ) -> None:
        """Update POB released and unreleased amounts."""
        result = await self.db.execute(
            select(PerformanceObligation).where(
                PerformanceObligation.id == pob_id
            )
        )
        pob = result.scalar_one_or_none()

        if pob:
            pob.released_amount += released_amount
            pob.unreleased_amount -= released_amount

            # Check if fully satisfied
            if pob.unreleased_amount <= Decimal("0"):
                pob.is_satisfied = True
                pob.satisfaction_date = date.today()
                pob.pob_status = "SATISFIED"

    async def generate_forecast(
        self,
        pob_id: UUID,
        periods_ahead: int = 12,
    ) -> List[RevenueScheduleLine]:
        """
        Generate forecast schedule for future periods.

        Forecasts extend beyond actual schedules for planning purposes.

        Args:
            pob_id: Performance Obligation ID
            periods_ahead: Number of future periods to forecast

        Returns:
            List of forecast schedule lines
        """
        # Fetch POB
        result = await self.db.execute(
            select(PerformanceObligation).where(
                and_(
                    PerformanceObligation.id == pob_id,
                    PerformanceObligation.tenant_id == self.tenant_id,
                )
            )
        )
        pob = result.scalar_one_or_none()

        if not pob:
            raise ValueError(f"POB {pob_id} not found")

        # Get existing actual schedules
        result = await self.db.execute(
            select(RevenueSchedule).where(
                and_(
                    RevenueSchedule.pob_id == pob_id,
                    RevenueSchedule.schedule_type == ScheduleType.ACTUAL,
                )
            )
        )
        actual_schedules = list(result.scalars().all())

        # Calculate remaining unrecognized amount
        total_recognized = sum(s.released_amount for s in actual_schedules)
        remaining = pob.total_allocated_amount - total_recognized

        if remaining <= Decimal("0"):
            return []  # Fully recognized

        # Generate forecast periods
        end_date = pob.end_date or (date.today() + timedelta(days=365 * 2))
        periods = self._generate_monthly_periods(date.today(), end_date)[:periods_ahead]

        # Distribute remaining amount
        lines = []
        if len(periods) > 0:
            amount_per_period = remaining / Decimal(len(periods))
            for i, (period_start, period_end) in enumerate(periods):
                line = RevenueScheduleLine(
                    id=uuid4(),
                    tenant_id=self.tenant_id,
                    line_number=i + 1,
                    recognition_date=period_start,
                    scheduled_amount=amount_per_period,
                    recognized_amount=Decimal("0"),
                    status="PENDING",
                )
                lines.append(line)

        return lines