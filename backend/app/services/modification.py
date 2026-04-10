"""
Contract Modification Service.

Handles contract modifications following ASC 606 guidelines:
- Prospective approach
- Cumulative catch-up approach
- Retrospective approach
"""

from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID, uuid4
from datetime import date
from enum import Enum

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import (
    RevenueContract,
    RevenueContractLine,
    PerformanceObligation,
    RevenueSchedule,
    ContractModificationType,
)
from ..services.allocation import AllocationEngine
from ..services.scheduling import ScheduleGenerator
from ..services.journal_entry import JournalEntryGenerator


class ModificationMethod(str, Enum):
    """Contract modification methods under ASC 606."""
    PROSPECTIVE = "PROSPECTIVE"
    CUMULATIVE_CATCH_UP = "CUMULATIVE_CATCH_UP"
    RETROSPECTIVE = "RETROSPECTIVE"


class ModificationProcessor:
    """Processes contract modifications."""

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id
        self.allocation_engine = AllocationEngine(db, tenant_id)
        self.schedule_generator = ScheduleGenerator(db, tenant_id)
        self.je_generator = JournalEntryGenerator(db, tenant_id)

    async def process_modification(
        self,
        contract_id: str,
        modification_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Process a contract modification.

        Steps:
        1. Determine modification type
        2. Apply appropriate accounting treatment
        3. Reallocate transaction price if needed
        4. Adjust schedules
        5. Create journal entries
        """
        result = {
            "contract_id": contract_id,
            "modification_type": None,
            "status": "PROCESSING",
            "changes": {},
        }

        try:
            # Get contract
            contract_result = await self.db.execute(
                select(RevenueContract).where(RevenueContract.id == UUID(contract_id))
            )
            contract = contract_result.scalar_one_or_none()

            if not contract:
                raise ValueError(f"Contract {contract_id} not found")

            # Determine modification type
            modification_type = await self._determine_modification_type(
                contract,
                modification_data,
            )
            result["modification_type"] = modification_type

            # Process based on type
            if modification_type == ModificationMethod.PROSPECTIVE.value:
                changes = await self._process_prospective(contract, modification_data)

            elif modification_type == ModificationMethod.CUMULATIVE_CATCH_UP.value:
                changes = await self._process_cumulative_catchup(contract, modification_data)

            elif modification_type == ModificationMethod.RETROSPECTIVE.value:
                changes = await self._process_retrospective(contract, modification_data)

            else:
                raise ValueError(f"Unknown modification type: {modification_type}")

            result["changes"] = changes
            result["status"] = "COMPLETED"

        except Exception as e:
            result["status"] = "FAILED"
            result["error"] = str(e)

        return result

    async def _determine_modification_type(
        self,
        contract: RevenueContract,
        modification_data: Dict[str, Any],
    ) -> str:
        """
        Determine the modification type based on ASC 606 criteria.

        - Prospective: New distinct goods/services added, or price change is
          for goods/services not yet transferred
        - Cumulative catch-up: Modification relates to goods/services already
          transferred, and amounts can be reliably measured
        - Retrospective: Modification is a separate contract (rare)
        """
        # Check if modification type is explicitly specified
        explicit_type = modification_data.get("modification_type")
        if explicit_type:
            return explicit_type

        # Auto-determine based on modification characteristics
        modification_date = modification_data.get("modification_date", date.today())
        new_lines = modification_data.get("new_lines", [])
        price_change = modification_data.get("price_change", Decimal("0"))

        # Check if new distinct POBs are added
        if new_lines:
            # New goods/services added - prospective
            return ModificationMethod.PROSPECTIVE.value

        # Check if modification relates to already transferred goods
        pobs_result = await self.db.execute(
            select(PerformanceObligation)
            .where(PerformanceObligation.rc_id == contract.id)
            .where(PerformanceObligation.recognition_status == "COMPLETED")
        )
        completed_pobs = list(pobs_result.scalars().all())

        if completed_pobs and price_change != 0:
            # Modification affects already transferred goods
            return ModificationMethod.CUMULATIVE_CATCH_UP.value

        # Default to prospective
        return ModificationMethod.PROSPECTIVE.value

    async def _process_prospective(
        self,
        contract: RevenueContract,
        modification_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Process prospective modification.

        For prospective modifications:
        1. Create a new contract (or modify existing)
        2. Reallocate only future periods
        3. No adjustment to previously recognized revenue
        """
        changes = {
            "method": "prospective",
            "contract_adjusted": False,
            "schedules_updated": [],
        }

        # Get modification details
        new_lines = modification_data.get("new_lines", [])
        price_adjustment = Decimal(str(modification_data.get("price_adjustment", 0)))

        # Add new contract lines if any
        for line_data in new_lines:
            line = RevenueContractLine(
                id=uuid4(),
                tenant_id=self.tenant_id,
                rc_id=contract.id,
                product_code=line_data["product_code"],
                description=line_data.get("description"),
                quantity=Decimal(str(line_data.get("quantity", 1))),
                unit_price=Decimal(str(line_data["unit_price"])),
                total_amount=Decimal(str(line_data["total_amount"])),
                start_date=date.fromisoformat(line_data["start_date"]) if line_data.get("start_date") else None,
                end_date=date.fromisoformat(line_data["end_date"]) if line_data.get("end_date") else None,
                is_added_by_modification=True,
            )
            self.db.add(line)

        # Update contract total
        if price_adjustment != 0:
            old_total = contract.total_transaction_price
            contract.total_transaction_price += price_adjustment
            changes["contract_adjusted"] = True
            changes["old_total"] = str(old_total)
            changes["new_total"] = str(contract.total_transaction_price)

        # Reallocate transaction price (only future periods)
        allocation_result = await self.allocation_engine.allocate_transaction_price(contract)

        # Regenerate future schedules
        schedule_result = await self.schedule_generator.regenerate_contract_schedules(str(contract.id))
        changes["schedules_updated"] = schedule_result.get("schedules_created", 0)

        await self.db.commit()

        return changes

    async def _process_cumulative_catchup(
        self,
        contract: RevenueContract,
        modification_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Process cumulative catch-up modification.

        For cumulative catch-up:
        1. Calculate cumulative difference
        2. Recognize the difference in current period
        3. Adjust cumulative recognized revenue
        """
        changes = {
            "method": "cumulative_catch_up",
            "adjustment_amount": Decimal("0"),
            "journal_entry_id": None,
        }

        # Calculate adjustment amount
        price_change = Decimal(str(modification_data.get("price_change", 0)))

        # Get total recognized revenue to date
        schedules_result = await self.db.execute(
            select(RevenueSchedule)
            .where(RevenueSchedule.rc_id == contract.id)
        )
        schedules = list(schedules_result.scalars().all())

        total_recognized = sum(s.recognized_revenue for s in schedules)
        total_authorized = sum(s.new_revenue for s in schedules)

        # Calculate what should have been recognized
        # This is a simplified calculation - production would be more complex
        if total_authorized > 0:
            cumulative_adjustment = price_change
        else:
            cumulative_adjustment = Decimal("0")

        changes["adjustment_amount"] = cumulative_adjustment

        # Update contract
        contract.total_transaction_price += price_change

        # Create adjustment journal entry
        if cumulative_adjustment != 0:
            period_name = modification_data.get("period_name", self._get_current_period_name())
            je = await self.je_generator.create_modification_entry(
                contract,
                "CUMULATIVE_CATCH_UP",
                cumulative_adjustment,
                period_name,
            )
            changes["journal_entry_id"] = str(je.id) if je else None

        # Reallocate going forward
        await self.allocation_engine.allocate_transaction_price(contract)
        await self.schedule_generator.regenerate_contract_schedules(str(contract.id))

        await self.db.commit()

        return changes

    async def _process_retrospective(
        self,
        contract: RevenueContract,
        modification_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Process retrospective modification.

        For retrospective modifications:
        1. Treat as if new terms existed from contract inception
        2. Restate all prior periods
        3. Create cumulative adjustment for difference
        """
        changes = {
            "method": "retrospective",
            "periods_restated": [],
            "adjustment_amount": Decimal("0"),
        }

        # This is rarely used - mainly for errors correction
        # Recalculate everything from contract start

        # Store original state
        original_total = contract.total_transaction_price

        # Apply new terms
        price_change = Decimal(str(modification_data.get("price_change", 0)))
        contract.total_transaction_price += price_change

        # Reallocate all periods
        allocation_result = await self.allocation_engine.allocate_transaction_price(contract)

        # Regenerate all schedules
        schedule_result = await self.schedule_generator.regenerate_contract_schedules(str(contract.id))

        changes["adjustment_amount"] = price_change
        changes["periods_restated"] = schedule_result.get("schedules_created", 0)

        # Create cumulative adjustment entry
        # In a real implementation, we'd compare old vs new recognized amounts
        # and create a cumulative adjustment

        await self.db.commit()

        return changes

    def _get_current_period_name(self) -> str:
        """Get current period name (simplified)."""
        today = date.today()
        return f"{today.year}-{today.month:02d}"

    async def evaluate_modification_impact(
        self,
        contract_id: str,
        modification_data: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Evaluate the impact of a modification before processing.

        This is a preview/simulation of the modification.
        """
        result = {
            "contract_id": contract_id,
            "modification_type": None,
            "impact_summary": {},
        }

        try:
            # Get contract
            contract_result = await self.db.execute(
                select(RevenueContract).where(RevenueContract.id == UUID(contract_id))
            )
            contract = contract_result.scalar_one_or_none()

            if not contract:
                raise ValueError(f"Contract {contract_id} not found")

            # Determine modification type
            modification_type = await self._determine_modification_type(contract, modification_data)
            result["modification_type"] = modification_type

            # Calculate impact
            price_change = Decimal(str(modification_data.get("price_change", 0)))

            impact = {
                "price_change": str(price_change),
                "new_total_price": str(contract.total_transaction_price + price_change),
                "method": modification_type,
            }

            if modification_type == ModificationMethod.CUMULATIVE_CATCH_UP.value:
                # Calculate cumulative adjustment
                impact["cumulative_adjustment"] = str(price_change)

            result["impact_summary"] = impact

        except Exception as e:
            result["error"] = str(e)

        return result