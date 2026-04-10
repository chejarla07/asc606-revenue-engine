"""
Revenue Contract Grouping Engine.

Implements ASC 606 Step 1: Identify the Contract with a Customer.

Groups transaction lines into Revenue Contracts based on:
1. Same customer
2. Contracts entered into at or near the same time
3. Related performance obligations

The grouping key is computed as SHA256 of configured grouping fields
(e.g., customer_id, contract_date, product_family).
"""

import hashlib
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Dict, List, Optional
from uuid import UUID, uuid4

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from ..models.transactions import TransactionLine, LineStatus
from ..models.contracts import RevenueContract, RevenueContractLine, RCStatus
from ..models.policy import RCGroupingTemplate, GroupingLogic, ContractType


class RCGroupingEngine:
    """
    Revenue Contract Grouping Engine.

    Implements ASC 606-10-25 criteria for contract grouping:
    - Contracts with the same customer
    - Contracts entered into at or near the same time
    - Contracts with related performance obligations
    """

    # Default grouping configuration
    DEFAULT_TIME_WINDOW_DAYS = 30
    DEFAULT_MIN_OVERLAP_RATIO = 0.5

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        """
        Initialize the RC Grouping Engine.

        Args:
            db: Database session
            tenant_id: Current tenant ID for RLS
        """
        self.db = db
        self.tenant_id = tenant_id

    async def process_batch(
        self,
        transaction_line_ids: List[UUID],
        template_id: Optional[UUID] = None,
    ) -> List[RevenueContract]:
        """
        Process a batch of transaction lines and group them into Revenue Contracts.

        Args:
            transaction_line_ids: List of transaction line IDs to process
            template_id: Optional grouping template to use

        Returns:
            List of created Revenue Contracts
        """
        # Load grouping template if provided
        template = None
        if template_id:
            template = await self._load_template(template_id)

        # Fetch transaction lines
        transaction_lines = await self._fetch_transaction_lines(transaction_line_ids)

        if not transaction_lines:
            return []

        # Mark lines as processing
        for line in transaction_lines:
            line.line_status = LineStatus.ACTIVE

        # Group by customer first
        customer_groups = self._group_by_customer(transaction_lines)

        created_contracts = []

        for customer_id, customer_lines in customer_groups.items():
            # Further group by time proximity
            time_groups = self._group_by_time(
                customer_lines,
                template.time_window_days if template else self.DEFAULT_TIME_WINDOW_DAYS,
            )

            for time_group in time_groups:
                # Check for related performance obligations
                if await self._has_related_pobs(time_group, template):
                    # Create single contract for grouped lines
                    contract = await self._create_contract(
                        time_group,
                        customer_id,
                        template,
                    )
                    created_contracts.append(contract)
                else:
                    # Create separate contracts for each line
                    for line in time_group:
                        contract = await self._create_contract(
                            [line],
                            customer_id,
                            template,
                        )
                        created_contracts.append(contract)

        await self.db.flush()
        return created_contracts

    def compute_grouping_key(
        self,
        line: TransactionLine,
        grouping_fields: List[str],
    ) -> str:
        """
        Compute a grouping key for a transaction line.

        The grouping key is a SHA256 hash of the configured grouping fields.

        Args:
            line: Transaction line
            grouping_fields: Fields to include in grouping key

        Returns:
            SHA256 hash string
        """
        key_parts = []

        for field in grouping_fields:
            value = getattr(line, field, None)
            if value is not None:
                if isinstance(value, date):
                    key_parts.append(value.isoformat())
                elif isinstance(value, UUID):
                    key_parts.append(str(value))
                else:
                    key_parts.append(str(value))

        key_string = "|".join(key_parts)
        return hashlib.sha256(key_string.encode()).hexdigest()

    async def _load_template(self, template_id: UUID) -> Optional[RCGroupingTemplate]:
        """Load grouping template from database."""
        result = await self.db.execute(
            select(RCGroupingTemplate).where(
                and_(
                    RCGroupingTemplate.id == template_id,
                    RCGroupingTemplate.tenant_id == self.tenant_id,
                    RCGroupingTemplate.is_active == True,
                    RCGroupingTemplate.is_deleted == False,
                )
            )
        )
        return result.scalar_one_or_none()

    async def _fetch_transaction_lines(
        self,
        transaction_line_ids: List[UUID],
    ) -> List[TransactionLine]:
        """Fetch transaction lines from database."""
        result = await self.db.execute(
            select(TransactionLine).where(
                and_(
                    TransactionLine.id.in_(transaction_line_ids),
                    TransactionLine.tenant_id == self.tenant_id,
                    TransactionLine.line_status == LineStatus.PENDING,
                    TransactionLine.is_deleted == False,
                )
            )
        )
        return list(result.scalars().all())

    def _group_by_customer(
        self,
        transaction_lines: List[TransactionLine],
    ) -> Dict[str, List[TransactionLine]]:
        """Group transaction lines by customer."""
        groups: Dict[str, List[TransactionLine]] = {}

        for line in transaction_lines:
            if line.customer_number not in groups:
                groups[line.customer_number] = []
            groups[line.customer_number].append(line)

        return groups

    def _group_by_time(
        self,
        transaction_lines: List[TransactionLine],
        time_window_days: int,
    ) -> List[List[TransactionLine]]:
        """
        Group transaction lines by time proximity.

        Lines are grouped if they fall within the time window of each other.
        """
        if not transaction_lines:
            return []

        # Sort by transaction date
        sorted_lines = sorted(transaction_lines, key=lambda t: t.transaction_date)

        groups: List[List[TransactionLine]] = []
        current_group = [sorted_lines[0]]

        for line in sorted_lines[1:]:
            last_line = current_group[-1]
            time_diff = (line.transaction_date - last_line.transaction_date).days

            if time_diff <= time_window_days:
                current_group.append(line)
            else:
                groups.append(current_group)
                current_group = [line]

        groups.append(current_group)
        return groups

    async def _has_related_pobs(
        self,
        transaction_lines: List[TransactionLine],
        template: Optional[RCGroupingTemplate],
    ) -> bool:
        """
        Check if transaction lines have related performance obligations.

        Related POBs are determined by:
        1. Products that are typically sold together
        2. Products that depend on each other
        3. Products that form a bundle

        Args:
            transaction_lines: Transaction lines to check
            template: Optional grouping template with relationship rules

        Returns:
            True if lines have related POBs
        """
        if len(transaction_lines) <= 1:
            return False

        # Get all products from transactions
        product_ids = set()
        for line in transaction_lines:
            if line.product_category:
                product_ids.add(line.product_category)
            if line.product_family:
                product_ids.add(line.product_family)

        # Check product relationships if template has rules
        if template and template.grouping_keys:
            # Apply relationship rules from template
            grouping_config = template.grouping_keys
            if isinstance(grouping_config, dict):
                bundled_products = grouping_config.get("bundled_products", [])
                if bundled_products:
                    for bundle in bundled_products:
                        if set(bundle).issubset(product_ids):
                            return True

        return False

    async def _create_contract(
        self,
        transaction_lines: List[TransactionLine],
        customer_id: str,
        template: Optional[RCGroupingTemplate],
    ) -> RevenueContract:
        """
        Create a Revenue Contract from grouped transaction lines.

        Args:
            transaction_lines: Transaction lines to include
            customer_id: Customer ID (from lines, validated to be same)
            template: Optional grouping template

        Returns:
            Created Revenue Contract
        """
        # Calculate total value
        total_value = sum(line.extended_selling_price for line in transaction_lines)

        # Determine contract dates
        contract_date = min(line.transaction_date for line in transaction_lines)
        start_date = min(line.revenue_start_date for line in transaction_lines)
        end_dates = [line.revenue_end_date for line in transaction_lines if line.revenue_end_date]
        end_date = max(end_dates) if end_dates else None

        # Generate contract number
        contract_number = await self._generate_contract_number()

        # Determine currency
        currency = transaction_lines[0].currency_code

        # Create contract
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=self.tenant_id,
            rc_number=contract_number,
            rc_status=RCStatus.DRAFT,
            rc_grouping_template_id=template.id if template else None,
            customer_number=customer_id,
            customer_name=transaction_lines[0].customer_name,
            contract_date=contract_date,
            contract_start_date=start_date,
            contract_end_date=end_date,
            contract_value=total_value,
            booked_value=total_value,
            transaction_price=total_value,  # Will be adjusted for VC
            billing_amount=Decimal("0"),
            currency_code=currency,
            functional_currency_code=transaction_lines[0].functional_currency_code,
            reporting_currency_code=transaction_lines[0].functional_currency_code,
            approval_status="NOT_REQUIRED",
        )

        self.db.add(contract)
        await self.db.flush()

        # Create contract lines
        for idx, line in enumerate(transaction_lines, start=1):
            contract_line = RevenueContractLine(
                id=uuid4(),
                tenant_id=self.tenant_id,
                rc_id=contract.id,
                transaction_line_id=line.id,
                line_sequence=idx,
                extended_selling_price=line.extended_selling_price,
                extended_allocatable_price=line.extended_selling_price,  # Will be adjusted
                allocated_price=line.extended_selling_price,  # Will be adjusted
                ssp_value=line.extended_selling_price,  # Will be set by SSP engine
                ssp_method="MANUAL",  # Will be updated by SSP engine
                revenue_start_date=line.revenue_start_date,
                revenue_end_date=line.revenue_end_date,
                recognition_method="STRAIGHT_LINE",  # Will be set by POB engine
                line_status="ACTIVE",
            )
            self.db.add(contract_line)

            # Update transaction line
            line.line_status = LineStatus.ACTIVE
            line.rc_grouping_key = self.compute_grouping_key(
                line,
                template.grouping_keys.get("keys", ["customer_number"]) if template and template.grouping_keys else ["customer_number"]
            )

        return contract

    async def _generate_contract_number(self) -> str:
        """
        Generate a unique contract number.

        Format: RC-YYYY-NNNNNN

        Returns:
            Generated contract number
        """
        year = date.today().year

        # Get count of contracts this year
        result = await self.db.execute(
            select(RevenueContract.id)
            .where(
                and_(
                    RevenueContract.tenant_id == self.tenant_id,
                    RevenueContract.rc_number.like(f"RC-{year}-%"),
                )
            )
        )
        count = len(list(result.scalars().all()))

        return f"RC-{year}-{count + 1:06d}"

    async def delink_line(
        self,
        line_id: UUID,
        target_contract_id: UUID,
    ) -> RevenueContractLine:
        """
        Delink a contract line from its current contract and link to another.

        This is only allowed for lines with no recognized revenue.

        Args:
            line_id: Contract line ID to delink
            target_contract_id: Target contract ID

        Returns:
            Updated contract line

        Raises:
            ValueError: If line has recognized revenue or validation fails
        """
        # Fetch line
        result = await self.db.execute(
            select(RevenueContractLine)
            .where(
                and_(
                    RevenueContractLine.id == line_id,
                    RevenueContractLine.tenant_id == self.tenant_id,
                )
            )
        )
        line = result.scalar_one_or_none()

        if not line:
            raise ValueError(f"Contract line {line_id} not found")

        # Check if line has recognized revenue
        if line.released_revenue > 0:
            raise ValueError(
                f"Cannot delink line {line_id}: has recognized revenue"
            )

        # Fetch target contract
        result = await self.db.execute(
            select(RevenueContract)
            .where(
                and_(
                    RevenueContract.id == target_contract_id,
                    RevenueContract.tenant_id == self.tenant_id,
                )
            )
        )
        target_contract = result.scalar_one_or_none()

        if not target_contract:
            raise ValueError(f"Target contract {target_contract_id} not found")

        # Store old contract ID for audit
        old_contract_id = line.rc_id

        # Update line
        line.rc_id = target_contract_id

        # Update contract values (would typically be in a separate service)
        # This is a simplified version

        await self.db.flush()
        return line