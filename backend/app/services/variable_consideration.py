"""
Variable Consideration Engine.

Handles variable consideration estimation, constraint, and allocation
following ASC 606 guidelines.
"""

from decimal import Decimal
from typing import List, Dict, Any, Optional
from uuid import UUID
from enum import Enum

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.contracts import RevenueContract, PerformanceObligation
from ..models.policy import VCRule


class VCEstimationMethod(str, Enum):
    """Variable consideration estimation methods."""
    MOST_LIKELY_AMOUNT = "MOST_LIKELY_AMOUNT"
    EXPECTED_VALUE = "EXPECTED_VALUE"


class VCConstraintMethod(str, Enum):
    """Variable consideration constraint methods."""
    PROBABILITY_THRESHOLD = "PROBABILITY_THRESHOLD"
    QUANTITATIVE = "QUANTITATIVE"
    MANUAL = "MANUAL"


class VCEngine:
    """
    Variable Consideration Engine.

    Handles:
    - Estimation (most likely amount vs expected value)
    - Constraint application
    - Allocation to POBs
    """

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        self.db = db
        self.tenant_id = tenant_id

    async def estimate_vc(
        self,
        contract: RevenueContract,
        vc_rule: Optional[VCRule] = None,
    ) -> Dict[str, Any]:
        """
        Estimate variable consideration for a contract.

        Uses either most likely amount or expected value method.
        """
        result = {
            "contract_id": str(contract.id),
            "estimated_vc": Decimal("0"),
            "constrained_vc": Decimal("0"),
            "method": None,
            "scenarios": [],
        }

        # Get applicable VC rule if not provided
        if not vc_rule:
            vc_rule = await self._get_applicable_vc_rule(contract)

        if not vc_rule:
            result["method"] = "NONE"
            return result

        result["method"] = vc_rule.estimation_method

        # Get scenarios from rule or contract
        scenarios = await self._get_vc_scenarios(contract, vc_rule)

        if vc_rule.estimation_method == VCEstimationMethod.MOST_LIKELY_AMOUNT.value:
            # Most likely amount - single most probable outcome
            estimated = self._calculate_most_likely_amount(scenarios)
            result["estimated_vc"] = estimated

        elif vc_rule.estimation_method == VCEstimationMethod.EXPECTED_VALUE.value:
            # Expected value - probability-weighted average
            estimated = self._calculate_expected_value(scenarios)
            result["estimated_vc"] = estimated

        result["scenarios"] = [
            {"amount": str(s["amount"]), "probability": s["probability"]}
            for s in scenarios
        ]

        # Apply constraint
        constrained = await self._apply_constraint(
            result["estimated_vc"],
            scenarios,
            vc_rule,
        )
        result["constrained_vc"] = constrained
        result["constraint_method"] = vc_rule.constraint_method

        return result

    def _calculate_most_likely_amount(self, scenarios: List[Dict]) -> Decimal:
        """Calculate most likely amount from scenarios."""
        if not scenarios:
            return Decimal("0")

        # Find scenario with highest probability
        most_likely = max(scenarios, key=lambda s: s["probability"])
        return Decimal(str(most_likely["amount"]))

    def _calculate_expected_value(self, scenarios: List[Dict]) -> Decimal:
        """Calculate probability-weighted expected value."""
        if not scenarios:
            return Decimal("0")

        expected_value = Decimal("0")
        for scenario in scenarios:
            amount = Decimal(str(scenario["amount"]))
            probability = Decimal(str(scenario["probability"]))
            expected_value += amount * probability

        return expected_value

    async def _apply_constraint(
        self,
        estimated_amount: Decimal,
        scenarios: List[Dict],
        vc_rule: VCRule,
    ) -> Decimal:
        """
        Apply constraint to variable consideration.

        ASC 606 requires that variable consideration be constrained to the
        amount for which it is highly probable that a significant reversal
        will not occur.
        """
        if vc_rule.constraint_method == VCConstraintMethod.MANUAL.value:
            # Manual constraint - use provided value
            return Decimal(str(vc_rule.constraint_value or estimated_amount))

        elif vc_rule.constraint_method == VCConstraintMethod.PROBABILITY_THRESHOLD.value:
            # Probability threshold - only include scenarios above threshold
            threshold = Decimal(str(vc_rule.constraint_threshold or 0.75))
            constrained = Decimal("0")

            for scenario in scenarios:
                probability = Decimal(str(scenario["probability"]))
                if probability >= threshold:
                    amount = Decimal(str(scenario["amount"]))
                    constrained += amount * probability

            return constrained

        elif vc_rule.constraint_method == VCConstraintMethod.QUANTITATIVE.value:
            # Quantitative constraint based on historical accuracy
            # In production, this would use historical data
            confidence_factor = Decimal(str(vc_rule.confidence_factor or 0.85))
            return estimated_amount * confidence_factor

        return estimated_amount

    async def _get_applicable_vc_rule(
        self,
        contract: RevenueContract,
    ) -> Optional[VCRule]:
        """Find the VC rule applicable to a contract."""
        # Look for VC rules matching the contract's POBs
        result = await self.db.execute(
            select(VCRule)
            .where(VCRule.tenant_id == self.tenant_id)
            .where(VCRule.is_active == True)
            .where(VCRule.is_deleted == False)
        )
        rules = list(result.scalars().all())

        # Find matching rule
        for rule in rules:
            if self._rule_matches_contract(rule, contract):
                return rule

        return None

    def _rule_matches_contract(
        self,
        rule: VCRule,
        contract: RevenueContract,
    ) -> bool:
        """Check if a VC rule matches a contract."""
        # Check VC type
        vc_types_enabled = rule.vc_types_enabled or []
        if contract.vc_type and contract.vc_type not in vc_types_enabled:
            return False

        # Check POB template associations
        pob_template_ids = rule.pob_template_ids or []
        if pob_template_ids:
            # In production, check if contract POBs match templates
            pass

        return True

    async def _get_vc_scenarios(
        self,
        contract: RevenueContract,
        vc_rule: VCRule,
    ) -> List[Dict]:
        """Get VC scenarios for estimation."""
        # In production, scenarios come from:
        # 1. Contract terms (performance bonuses, penalties, etc.)
        # 2. Historical data
        # 3. Rules configuration
        # 4. AI/ML predictions

        scenarios = []

        # Check for built-in contract scenarios
        if contract.vc_scenarios:
            for scenario in contract.vc_scenarios:
                scenarios.append({
                    "amount": Decimal(str(scenario.get("amount", 0))),
                    "probability": Decimal(str(scenario.get("probability", 0))),
                    "description": scenario.get("description"),
                })

        # If no scenarios, create default based on rule
        if not scenarios:
            # Default scenarios from rule
            if vc_rule.formula_expression:
                # Parse formula to get scenarios
                # In production, would evaluate formula
                pass

            # Default: base amount with uncertainty
            base_amount = contract.total_transaction_price
            scenarios = [
                {"amount": base_amount * Decimal("1.10"), "probability": Decimal("0.30")},
                {"amount": base_amount, "probability": Decimal("0.50")},
                {"amount": base_amount * Decimal("0.90"), "probability": Decimal("0.20")},
            ]

        return scenarios

    async def apply_vc_adjustment(self, contract_id: str) -> Dict[str, Any]:
        """
        Apply VC adjustment to a contract.

        Updates POB allocations and schedules with constrained VC amount.
        """
        result = {
            "contract_id": contract_id,
            "status": "PROCESSING",
            "adjustments": [],
        }

        try:
            # Get contract
            contract_result = await self.db.execute(
                select(RevenueContract).where(RevenueContract.id == UUID(contract_id))
            )
            contract = contract_result.scalar_one_or_none()

            if not contract:
                raise ValueError(f"Contract {contract_id} not found")

            # Estimate VC
            vc_estimate = await self.estimate_vc(contract)

            # Get POBs
            pobs_result = await self.db.execute(
                select(PerformanceObligation)
                .where(PerformanceObligation.rc_id == contract.id)
            )
            pobs = list(pobs_result.scalars().all())

            # Allocate VC to POBs based on rule
            vc_rule = await self._get_applicable_vc_rule(contract)
            vc_allocation = await self._allocate_vc_to_pobs(
                vc_estimate["constrained_vc"],
                pobs,
                vc_rule,
            )

            # Update POBs with VC amounts
            for pob_id, vc_amount in vc_allocation.items():
                pob_result = await self.db.execute(
                    select(PerformanceObligation).where(PerformanceObligation.id == pob_id)
                )
                pob = pob_result.scalar_one_or_none()

                if pob:
                    pob.vc_constrained_amount = vc_amount
                    result["adjustments"].append({
                        "pob_id": str(pob_id),
                        "vc_amount": str(vc_amount),
                    })

            await self.db.commit()
            result["status"] = "COMPLETED"

        except Exception as e:
            result["status"] = "FAILED"
            result["error"] = str(e)

        return result

    async def _allocate_vc_to_pobs(
        self,
        total_vc: Decimal,
        pobs: List[PerformanceObligation],
        vc_rule: Optional[VCRule],
    ) -> Dict[UUID, Decimal]:
        """Allocate constrained VC amount to POBs."""
        allocations = {}

        if not pobs:
            return allocations

        if not vc_rule:
            # Equal allocation
            per_pob = total_vc / Decimal(len(pobs))
            for pob in pobs:
                allocations[pob.id] = per_pob
            return allocations

        # Allocation based on rule timing
        if vc_rule.timing == "UPFRONT":
            # All VC allocated to first POB
            first_pob = pobs[0]
            allocations[first_pob.id] = total_vc
            for pob in pobs[1:]:
                allocations[pob.id] = Decimal("0")

        elif vc_rule.timing == "PER_PERIOD":
            # Distributed based on POB SSP ratios
            total_ssp = sum(pob.allocated_ssp for pob in pobs)
            if total_ssp > 0:
                for pob in pobs:
                    allocations[pob.id] = (pob.allocated_ssp / total_ssp) * total_vc
            else:
                # Equal distribution if no SSP
                per_pob = total_vc / Decimal(len(pobs))
                for pob in pobs:
                    allocations[pob.id] = per_pob

        elif vc_rule.timing == "MILESTONE":
            # Allocated to milestone POBs
            for pob in pobs:
                # In production, check if POB has milestones
                allocations[pob.id] = Decimal("0")

            # Allocate to first POB as placeholder
            if pobs:
                allocations[pobs[0].id] = total_vc

        else:
            # Default: proportional to SSP
            total_ssp = sum(pob.allocated_ssp for pob in pobs)
            if total_ssp > 0:
                for pob in pobs:
                    allocations[pob.id] = (pob.allocated_ssp / total_ssp) * total_vc
            else:
                per_pob = total_vc / Decimal(len(pobs))
                for pob in pobs:
                    allocations[pob.id] = per_pob

        return allocations

    async def recalculate_vc(self, contract_id: str) -> Dict[str, Any]:
        """Recalculate VC based on updated estimates or actual results."""
        return await self.apply_vc_adjustment(contract_id)