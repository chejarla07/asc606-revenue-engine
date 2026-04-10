"""
Revenue Allocation Engine.

Implements ASC 606 Step 4: Allocate the Transaction Price.

Allocates transaction price to performance obligations based on:
- Standalone Selling Price (SSP)
- Relative SSP proportions
- Residual allocation for bundled items
"""

from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import RevenueContract, RevenueContractLine, PerformanceObligation
from ..models.policy import POBTemplate, SSPCatalog


class AllocationEngine:
    """
    Revenue Allocation Engine.

    Allocates transaction price based on SSP hierarchy and relative proportions.
    """

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        """
        Initialize the Allocation Engine.

        Args:
            db: Database session
            tenant_id: Current tenant ID for RLS
        """
        self.db = db
        self.tenant_id = tenant_id

    async def allocate_contract(
        self,
        contract_id: UUID,
        ssp_method: str = "PROPORTIONAL",
    ) -> Dict[UUID, Decimal]:
        """
        Allocate transaction price to all POBs in a contract.

        Args:
            contract_id: Revenue Contract ID
            ssp_method: Allocation method (PROPORTIONAL, RESIDUAL)

        Returns:
            Dictionary mapping POB ID to allocated amount
        """
        # Fetch contract with POBs
        result = await self.db.execute(
            select(RevenueContract)
            .where(
                and_(
                    RevenueContract.id == contract_id,
                    RevenueContract.tenant_id == self.tenant_id,
                )
            )
        )
        contract = result.scalar_one_or_none()

        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        # Get all POBs for contract
        result = await self.db.execute(
            select(PerformanceObligation)
            .where(
                and_(
                    PerformanceObligation.rc_id == contract_id,
                    PerformanceObligation.tenant_id == self.tenant_id,
                )
            )
        )
        pobs = list(result.scalars().all())

        if not pobs:
            return {}

        # Get SSP values for each POB
        ssp_values = await self._get_ssp_values(pobs)

        # Calculate transaction price (after VC)
        transaction_price = contract.transaction_price

        # Perform allocation
        if ssp_method == "RESIDUAL":
            allocations = await self._residual_allocation(pobs, ssp_values, transaction_price)
        else:
            allocations = await self._proportional_allocation(pobs, ssp_values, transaction_price)

        # Update POBs with allocated amounts
        for pob_id, allocated_amount in allocations.items():
            result = await self.db.execute(
                select(PerformanceObligation).where(
                    PerformanceObligation.id == pob_id
                )
            )
            pob = result.scalar_one_or_none()
            if pob:
                pob.total_allocated_amount = allocated_amount
                pob.unreleased_amount = allocated_amount

        # Update contract lines with allocated amounts
        await self._update_contract_lines(contract_id, allocations)

        await self.db.flush()
        return allocations

    async def _proportional_allocation(
        self,
        pobs: List[PerformanceObligation],
        ssp_values: Dict[UUID, Decimal],
        transaction_price: Decimal,
    ) -> Dict[UUID, Decimal]:
        """
        Allocate transaction price proportionally based on SSP.

        Formula: allocated_i = (ssp_i / sum_ssp) × transaction_price

        Args:
            pobs: List of Performance Obligations
            ssp_values: Dictionary mapping POB ID to SSP
            transaction_price: Total transaction price

        Returns:
            Dictionary mapping POB ID to allocated amount
        """
        # Get SSP for each POB
        total_ssp = sum(ssp_values.get(pob.id, Decimal("0")) for pob in pobs)

        if total_ssp <= Decimal("0"):
            # Equal allocation if no SSP
            amount_per_pob = transaction_price / Decimal(len(pobs))
            return {pob.id: amount_per_pob for pob in pobs}

        allocations = {}
        allocated_total = Decimal("0")

        for i, pob in enumerate(pobs):
            ssp = ssp_values.get(pob.id, Decimal("0"))

            if i == len(pobs) - 1:
                # Last POB gets remainder to avoid rounding issues
                allocated = transaction_price - allocated_total
            else:
                # Proportional allocation
                allocation_ratio = ssp / total_ssp
                allocated = (transaction_price * allocation_ratio).quantize(Decimal("0.01"))
                allocated_total += allocated

            allocations[pob.id] = allocated

        return allocations

    async def _residual_allocation(
        self,
        pobs: List[PerformanceObligation],
        ssp_values: Dict[UUID, Decimal],
        transaction_price: Decimal,
    ) -> Dict[UUID, Decimal]:
        """
        Allocate transaction price using residual method.

        Used when one or more POBs are highly variable or uncertain.
        Residual POBs get the remainder after allocating to fixed-SSP POBs.

        Args:
            pobs: List of Performance Obligations
            ssp_values: Dictionary mapping POB ID to SSP
            transaction_price: Total transaction price

        Returns:
            Dictionary mapping POB ID to allocated amount
        """
        # Identify residual POBs (those with is_seed_pob=True or uncertain SSP)
        result = await self.db.execute(
            select(PerformanceObligation.id, POBTemplate.is_seed_pob)
            .join(POBTemplate, PerformanceObligation.pob_template_id == POBTemplate.id)
            .where(
                PerformanceObligation.id.in_([pob.id for pob in pobs])
            )
        )
        seed_pobs = {row[0]: row[1] for row in result.fetchall()}

        # Separate fixed-SSP and residual POBs
        fixed_pobs = [pob for pob in pobs if not seed_pobs.get(pob.id, False)]
        residual_pobs = [pob for pob in pobs if seed_pobs.get(pob.id, False)]

        # Allocate to fixed-SSP POBs first
        allocations = {}
        fixed_total = Decimal("0")

        for pob in fixed_pobs:
            ssp = ssp_values.get(pob.id, Decimal("0"))
            allocations[pob.id] = ssp
            fixed_total += ssp

        # Allocate residual to variable POBs
        residual_amount = transaction_price - fixed_total

        if residual_pobs:
            # Distribute residual proportionally among residual POBs
            residual_ssp_total = sum(
                ssp_values.get(pob.id, Decimal("0")) for pob in residual_pobs
            )

            if residual_ssp_total > Decimal("0"):
                for pob in residual_pobs:
                    ssp = ssp_values.get(pob.id, Decimal("0"))
                    residual_ratio = ssp / residual_ssp_total
                    allocations[pob.id] = (residual_amount * residual_ratio).quantize(Decimal("0.01"))
            else:
                # Equal distribution
                amount_per_pob = residual_amount / Decimal(len(residual_pobs))
                for pob in residual_pobs:
                    allocations[pob.id] = amount_per_pob

        return allocations

    async def _get_ssp_values(
        self,
        pobs: List[PerformanceObligation],
    ) -> Dict[UUID, Decimal]:
        """
        Get SSP values for each POB.

        Priority order:
        1. Direct SSP from catalog (item-specific)
        2. Category-level SSP
        3. Estimated SSP from analyzer

        Args:
            pobs: List of Performance Obligations

        Returns:
            Dictionary mapping POB ID to SSP midpoint
        """
        ssp_values = {}

        for pob in pobs:
            # Try to get SSP from catalog
            ssp = await self._lookup_ssp(pob)

            if ssp is None:
                # Use POB's total allocated amount as fallback
                ssp = pob.total_allocated_amount

            ssp_values[pob.id] = ssp

        return ssp_values

    async def _lookup_ssp(
        self,
        pob: PerformanceObligation,
    ) -> Optional[Decimal]:
        """
        Look up SSP from catalog.

        Args:
            pob: Performance Obligation

        Returns:
            SSP midpoint if found, None otherwise
        """
        # Get POB template for item lookup
        if not pob.pob_template_id:
            return None

        result = await self.db.execute(
            select(POBTemplate).where(POBTemplate.id == pob.pob_template_id)
        )
        template = result.scalar_one_or_none()

        if not template:
            return None

        # Look up SSP by obligation type
        result = await self.db.execute(
            select(SSPCatalog).where(
                and_(
                    SSPCatalog.tenant_id == self.tenant_id,
                    SSPCatalog.obligation_type == template.pob_type,
                    SSPCatalog.is_active == True,
                    SSPCatalog.effective_start_date <= pob.start_date,
                    or_(
                        SSPCatalog.effective_end_date >= pob.start_date,
                        SSPCatalog.effective_end_date.is_(None),
                    ),
                )
            )
            .order_by(SSPCatalog.version.desc())
            .limit(1)
        )
        catalog = result.scalar_one_or_none()

        if catalog:
            return catalog.ssp_midpoint

        return None

    async def _update_contract_lines(
        self,
        contract_id: UUID,
        allocations: Dict[UUID, Decimal],
    ) -> None:
        """Update contract lines with allocated amounts."""
        # Get all lines for contract
        result = await self.db.execute(
            select(RevenueContractLine)
            .where(
                and_(
                    RevenueContractLine.rc_id == contract_id,
                    RevenueContractLine.tenant_id == self.tenant_id,
                )
            )
        )
        lines = list(result.scalars().all())

        # Group lines by POB
        pob_lines: Dict[UUID, List[RevenueContractLine]] = {}
        for line in lines:
            if line.pob_id:
                if line.pob_id not in pob_lines:
                    pob_lines[line.pob_id] = []
                pob_lines[line.pob_id].append(line)

        # Allocate POB amount to lines proportionally
        for pob_id, pob_lines_list in pob_lines.items():
            if pob_id not in allocations:
                continue

            pob_allocated = allocations[pob_id]
            total_line_value = sum(line.extended_selling_price for line in pob_lines_list)

            if total_line_value <= Decimal("0"):
                continue

            for line in pob_lines_list:
                # Proportional allocation
                line_ratio = line.extended_selling_price / total_line_value
                line.allocated_price = (pob_allocated * line_ratio).quantize(Decimal("0.01"))

                # Calculate carve adjustment
                line.carve_adjustment = line.allocated_price - line.extended_selling_price

    async def reallocate_on_modification(
        self,
        contract_id: UUID,
        modification_type: str,
    ) -> Dict[UUID, Decimal]:
        """
        Reallocate transaction price after contract modification.

        Args:
            contract_id: Revenue Contract ID
            modification_type: Type of modification (UPGRADE, DOWNGRADE, etc.)

        Returns:
            Dictionary mapping POB ID to new allocated amount
        """
        # Re-run allocation with updated transaction price
        return await self.allocate_contract(contract_id)

    async def calculate_carve_adjustments(
        self,
        contract_id: UUID,
    ) -> Dict[UUID, Decimal]:
        """
        Calculate carve-in/carve-out adjustments for a contract.

        Carve adjustment = Allocated Price - Extended Selling Price

        Positive carve = carve-in (more allocated than sold)
        Negative carve = carve-out (less allocated than sold)

        Args:
            contract_id: Revenue Contract ID

        Returns:
            Dictionary mapping POB ID to carve adjustment
        """
        result = await self.db.execute(
            select(RevenueContractLine).where(
                and_(
                    RevenueContractLine.rc_id == contract_id,
                    RevenueContractLine.tenant_id == self.tenant_id,
                )
            )
        )
        lines = list(result.scalars().all())

        carve_adjustments = {}
        for line in lines:
            if line.pob_id:
                carve = line.allocated_price - line.extended_selling_price
                if line.pob_id not in carve_adjustments:
                    carve_adjustments[line.pob_id] = Decimal("0")
                carve_adjustments[line.pob_id] += carve

        return carve_adjustments


# Import or_ for SQLAlchemy
from sqlalchemy import or_