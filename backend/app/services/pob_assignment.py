"""
POB Assignment Engine.

Implements ASC 606 Step 2: Identify Separate Performance Obligations.

Assigns POB templates to transaction lines based on:
- Product category matching
- Product family matching
- Item number matching
- Custom rules
"""

from decimal import Decimal
from typing import List, Optional, Dict
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.transactions import TransactionLine
from ..models.contracts import RevenueContract, RevenueContractLine, PerformanceObligation
from ..models.policy import POBTemplate, POBAssignmentRule, POBType


class POBAssignmentEngine:
    """
    POB Assignment Engine.

    Identifies distinct performance obligations from contract lines
    based on ASC 606-10-25 criteria:
    1. Capable of being distinct (separately identifiable)
    2. Distinct within the context of the contract
    """

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        """
        Initialize the POB Assignment Engine.

        Args:
            db: Database session
            tenant_id: Current tenant ID for RLS
        """
        self.db = db
        self.tenant_id = tenant_id

    async def assign_to_contract(
        self,
        contract_id: UUID,
    ) -> List[PerformanceObligation]:
        """
        Assign POB templates to all lines in a contract.

        Creates Performance Obligation records for grouped lines.

        Args:
            contract_id: Revenue Contract ID

        Returns:
            List of created Performance Obligations
        """
        # Fetch contract with lines
        result = await self.db.execute(
            select(RevenueContract)
            .where(
                and_(
                    RevenueContract.id == contract_id,
                    RevenueContract.tenant_id == self.tenant_id,
                )
            )
            .options(selectinload(RevenueContract.lines))
        )
        contract = result.scalar_one_or_none()

        if not contract:
            raise ValueError(f"Contract {contract_id} not found")

        # Load assignment rules (ordered by priority)
        rules = await self._load_assignment_rules()

        # Group lines by POB template
        pob_groups: Dict[UUID, List[RevenueContractLine]] = {}

        for line in contract.lines:
            template_id = await self._find_matching_template(line, rules)
            if template_id:
                if template_id not in pob_groups:
                    pob_groups[template_id] = []
                pob_groups[template_id].append(line)

        # Create Performance Obligations
        created_pobs = []

        for template_id, lines in pob_groups.items():
            pob = await self._create_pob(contract, template_id, lines)
            created_pobs.append(pob)

            # Update contract lines with POB reference
            for line in lines:
                line.pob_id = pob.id
                line.pob_template_id = template_id

        # Update contract with total allocated amount
        contract.transaction_price = sum(
            pob.total_allocated_amount for pob in created_pobs
        )

        await self.db.flush()
        return created_pobs

    async def _load_assignment_rules(self) -> List[POBAssignmentRule]:
        """Load POB assignment rules ordered by priority."""
        result = await self.db.execute(
            select(POBAssignmentRule)
            .where(
                and_(
                    POBAssignmentRule.tenant_id == self.tenant_id,
                    POBAssignmentRule.is_active == True,
                    POBAssignmentRule.is_deleted == False,
                )
            )
            .order_by(POBAssignmentRule.priority_order)
        )
        return list(result.scalars().all())

    async def _find_matching_template(
        self,
        line: RevenueContractLine,
        rules: List[POBAssignmentRule],
    ) -> Optional[UUID]:
        """
        Find matching POB template for a contract line.

        Evaluates rules in priority order until a match is found.

        Args:
            line: Contract line to match
            rules: Assignment rules (ordered by priority)

        Returns:
            POB Template ID if matched, None otherwise
        """
        for rule in rules:
            if self._evaluate_rule(line, rule):
                return rule.pob_template_id

        # No rule matched - try default mapping
        return await self._get_default_template(line)

    def _evaluate_rule(
        self,
        line: RevenueContractLine,
        rule: POBAssignmentRule,
    ) -> bool:
        """
        Evaluate if a rule matches a contract line.

        Args:
            line: Contract line to evaluate
            rule: Assignment rule

        Returns:
            True if rule matches
        """
        # Get the value to compare
        field_value = self._get_field_value(line, rule.condition_field)
        if field_value is None:
            return False

        condition_value = rule.condition_value

        # Evaluate based on operator
        if rule.condition_operator == "EQUALS":
            return str(field_value) == condition_value
        elif rule.condition_operator == "CONTAINS":
            return condition_value in str(field_value)
        elif rule.condition_operator == "STARTS_WITH":
            return str(field_value).startswith(condition_value)
        elif rule.condition_operator == "REGEX":
            import re
            return bool(re.match(condition_value, str(field_value)))
        elif rule.condition_operator == "IN_LIST":
            values = [v.strip() for v in condition_value.split(",")]
            return str(field_value) in values

        return False

    def _get_field_value(
        self,
        line: RevenueContractLine,
        field: str,
    ) -> Optional[str]:
        """Get field value from line for rule evaluation."""
        # Map rule fields to line attributes
        field_mapping = {
            "product_category": "product_category",
            "item_number": "item_number",
            "product_family": "product_family",
            "recognition_method": "recognition_method",
            "customer_number": "customer_number",
            "contract_value": "contract_value",
        }

        # Get from transaction line
        # In production, would fetch from related transaction_line
        attr_name = field_mapping.get(field.lower())
        if attr_name and hasattr(line, attr_name):
            return getattr(line, attr_name)

        return None

    async def _get_default_template(
        self,
        line: RevenueContractLine,
    ) -> Optional[UUID]:
        """Get default POB template based on line characteristics."""
        # Load default template for the line type
        result = await self.db.execute(
            select(POBTemplate)
            .where(
                and_(
                    POBTemplate.tenant_id == self.tenant_id,
                    POBTemplate.is_active == True,
                    POBTemplate.is_deleted == False,
                )
            )
            .limit(1)
        )
        template = result.scalar_one_or_none()
        return template.id if template else None

    async def _create_pob(
        self,
        contract: RevenueContract,
        template_id: UUID,
        lines: List[RevenueContractLine],
    ) -> PerformanceObligation:
        """
        Create a Performance Obligation from grouped lines.

        Args:
            contract: Parent contract
            template_id: POB Template ID
            lines: Contract lines to group

        Returns:
            Created Performance Obligation
        """
        # Load template
        result = await self.db.execute(
            select(POBTemplate).where(POBTemplate.id == template_id)
        )
        template = result.scalar_one_or_none()

        if not template:
            raise ValueError(f"Template {template_id} not found")

        # Calculate total allocated amount
        total_allocated = sum(line.allocated_price for line in lines)

        # Determine dates
        start_date = min(line.revenue_start_date for line in lines)
        end_dates = [line.revenue_end_date for line in lines if line.revenue_end_date]
        end_date = max(end_dates) if end_dates else None

        # Generate POB number
        pob_number = f"{contract.rc_number}-POB-{len(contract.performance_obligations) + 1:02d}"

        # Create POB
        pob = PerformanceObligation(
            id=UUID.uuid4() if hasattr(UUID, 'uuid4') else uuid4(),
            tenant_id=self.tenant_id,
            rc_id=contract.id,
            pob_number=pob_number,
            pob_template_id=template_id,
            pob_name=template.template_name,
            pob_type=template.pob_type,
            pob_status="PENDING",
            recognition_method=template.recognition_method,
            recognition_basis=template.recognition_basis,
            start_date=start_date,
            end_date=end_date,
            total_allocated_amount=total_allocated,
            released_amount=Decimal("0"),
            unreleased_amount=total_allocated,
            contract_asset=Decimal("0"),
            contract_liability=total_allocated,  # Initially deferred
            approval_status="NOT_REQUIRED",
            second_level_allocation_enabled=template.second_level_allocation_enabled,
        )

        self.db.add(pob)
        return pob

    async def is_capable_of_being_distinct(
        self,
        line: RevenueContractLine,
    ) -> bool:
        """
        Determine if a good/service is capable of being distinct.

        ASC 606-10-25-16: A good or service is capable of being distinct
        if a customer can benefit from it either on its own or together
        with other readily available resources.

        Args:
            line: Contract line to evaluate

        Returns:
            True if capable of being distinct
        """
        # Load template for recognition method
        if not line.pob_template_id:
            return True  # Default to distinct

        result = await self.db.execute(
            select(POBTemplate).where(POBTemplate.id == line.pob_template_id)
        )
        template = result.scalar_one_or_none()

        if not template:
            return True

        # Subscription and services typically distinct
        distinct_types = {
            POBType.SUBSCRIPTION,
            POBType.LICENSE_PERPETUAL,
            POBType.PROFESSIONAL_SERVICES,
            POBType.HARDWARE,
            POBType.SUPPORT,
        }

        return template.pob_type in distinct_types

    async def is_distinct_in_context(
        self,
        lines: List[RevenueContractLine],
    ) -> bool:
        """
        Determine if goods/services are distinct within the context of the contract.

        ASC 606-10-25-19: A good or service is distinct within the context of
        the contract if it is not highly interrelated with other promises.

        Args:
            lines: Contract lines to evaluate

        Returns:
            True if distinct in contract context
        """
        if len(lines) <= 1:
            return True

        # Check for bundling indicators
        # In production, this would use AI/ML for classification
        # For now, use simple heuristics

        pob_types = set()
        for line in lines:
            if line.pob_template_id:
                result = await self.db.execute(
                    select(POBTemplate.pob_type).where(
                        POBTemplate.id == line.pob_template_id
                    )
                )
                pob_type = result.scalar_one_or_none()
                if pob_type:
                    pob_types.add(pob_type)

        # Hardware + Services typically distinct
        # Software license + support often bundled
        if POBType.HARDWARE in pob_types and POBType.PROFESSIONAL_SERVICES in pob_types:
            return True

        if len(pob_types) == 1:
            return False  # Single POB type, likely bundled

        return True

    async def disaggregate_bundle(
        self,
        lines: List[RevenueContractLine],
    ) -> List[List[RevenueContractLine]]:
        """
        Disaggregate bundled lines into separate POBs.

        Uses AI classification to identify distinct POBs within a bundle.

        Args:
            lines: Contract lines that may form a bundle

        Returns:
            List of line groups, each representing a distinct POB
        """
        # Simple heuristic-based disaggregation
        # In production, would use AI/ML classification

        groups: Dict[str, List[RevenueContractLine]] = {}

        for line in lines:
            # Get POB type from template
            pob_type = "OTHER"

            if line.pob_template_id:
                result = await self.db.execute(
                    select(POBTemplate.pob_type).where(
                        POBTemplate.id == line.pob_template_id
                    )
                )
                pob_type = result.scalar_one_or_none() or "OTHER"

            if pob_type not in groups:
                groups[pob_type] = []
            groups[pob_type].append(line)

        return list(groups.values())


# Import selectinload
from sqlalchemy.orm import selectinload
from uuid import uuid4