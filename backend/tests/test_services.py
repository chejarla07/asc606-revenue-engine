"""
Tests for ASC 606 Core Services.
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4, UUID

from app.services.rc_grouping import RCGroupingEngine
from app.services.pob_assignment import POBAssignmentEngine
from app.services.allocation import AllocationEngine
from app.services.recognition import RecognitionEngine
from app.services.scheduling import ScheduleGenerator
from app.services.variable_consideration import VCEngine


class TestRCGroupingEngine:
    """Tests for RC Grouping Engine."""

    @pytest.mark.asyncio
    async def test_generate_grouping_key(self, db_session, sample_contract_data):
        """Test grouping key generation."""
        engine = RCGroupingEngine(db_session, UUID("00000000-0000-0000-0000-000000000001"))

        key = engine._generate_grouping_key(
            customer_id=sample_contract_data["customer_id"],
            contract_type=sample_contract_data["contract_type"],
            additional_keys=[]
        )

        assert key is not None
        assert len(key) == 64  # SHA256 hex length

    @pytest.mark.asyncio
    async def test_group_transaction_creates_contract(self, db_session, sample_contract_data):
        """Test that grouping creates a revenue contract."""
        engine = RCGroupingEngine(db_session, UUID("00000000-0000-0000-0000-000000000001"))

        # Create staging transaction
        from app.models.transactions import StagingTransaction, TransactionLine

        txn = StagingTransaction(
            id=uuid4(),
            tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
            source_system="TEST",
            source_id="TXN-001",
            source_date=date.today(),
            contract_type="SUBSCRIPTION",
            customer_id=sample_contract_data["customer_id"],
            customer_name=sample_contract_data["customer_name"],
            total_amount=sample_contract_data["total_transaction_price"],
            currency_code="USD",
            status="VALIDATED",
        )

        db_session.add(txn)
        await db_session.commit()

        # Group transaction
        contract = await engine.group_transaction(txn)

        assert contract is not None
        assert contract.customer_id == sample_contract_data["customer_id"]


class TestPOBAssignmentEngine:
    """Tests for POB Assignment Engine."""

    @pytest.mark.asyncio
    async def test_assign_pobs_with_template(self, db_session):
        """Test POB assignment using template rules."""
        from app.models.contracts import RevenueContract, PerformanceObligation
        from app.models.policy import POBTemplate, POBAssignmentRule

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Create POB template
        template = POBTemplate(
            id=uuid4(),
            tenant_id=tenant_id,
            template_code="SAAS-MONTHLY",
            template_name="SaaS Monthly",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            is_active=True,
        )
        db_session.add(template)
        await db_session.flush()

        # Create assignment rule
        rule = POBAssignmentRule(
            id=uuid4(),
            tenant_id=tenant_id,
            rule_name="SaaS Products Rule",
            priority_order=1,
            condition_field="product_code",
            condition_operator="STARTS_WITH",
            condition_value="SAAS",
            pob_template_id=template.id,
            is_active=True,
        )
        db_session.add(rule)
        await db_session.flush()

        # Create contract
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-TEST-001",
            customer_id="CUST-001",
            customer_name="Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("10000.00"),
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=365),
            status="GROUPED",
        )
        db_session.add(contract)
        await db_session.commit()

        # Assign POBs
        engine = POBAssignmentEngine(db_session, tenant_id)
        pobs = await engine.assign_pobs(contract)

        assert pobs is not None


class TestAllocationEngine:
    """Tests for Transaction Price Allocation."""

    @pytest.mark.asyncio
    async def test_allocate_proportional(self, db_session):
        """Test proportional allocation."""
        from app.models.contracts import RevenueContract, PerformanceObligation

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Create contract
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-TEST-001",
            customer_id="CUST-001",
            customer_name="Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("1000.00"),
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=365),
            status="POB_ASSIGNED",
        )
        db_session.add(contract)
        await db_session.flush()

        # Create POBs with SSP
        pob1 = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Product A",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            standalone_ssp=Decimal("600.00"),
            is_distinct=True,
        )
        pob2 = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Product B",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            standalone_ssp=Decimal("400.00"),
            is_distinct=True,
        )
        db_session.add_all([pob1, pob2])
        await db_session.commit()

        # Allocate
        engine = AllocationEngine(db_session, tenant_id)
        allocations = await engine.allocate_transaction_price(contract)

        assert allocations is not None
        assert len(allocations) == 2

    @pytest.mark.asyncio
    async def test_allocate_with_ssp_variance(self, db_session):
        """Test allocation with SSP variance."""
        from app.models.contracts import RevenueContract, PerformanceObligation

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Contract price exceeds SSP
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-TEST-002",
            customer_id="CUST-002",
            customer_name="Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("1200.00"),  # 20% above SSP
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=365),
            status="POB_ASSIGNED",
        )
        db_session.add(contract)
        await db_session.flush()

        # Create POBs with total SSP of 1000
        pob1 = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Product A",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            standalone_ssp=Decimal("600.00"),
            is_distinct=True,
        )
        pob2 = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Product B",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            standalone_ssp=Decimal("400.00"),
            is_distinct=True,
        )
        db_session.add_all([pob1, pob2])
        await db_session.commit()

        # Allocate
        engine = AllocationEngine(db_session, tenant_id)
        allocations = await engine.allocate_transaction_price(contract)

        # Verify proportional allocation
        total_allocated = sum(a.allocated_amount for a in allocations)
        assert total_allocated == Decimal("1200.00")


class TestRecognitionEngine:
    """Tests for Revenue Recognition Engine."""

    @pytest.mark.asyncio
    async def test_straight_line_recognition(self, db_session):
        """Test straight-line recognition method."""
        from app.models.contracts import RevenueContract, PerformanceObligation

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Create contract and POB
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-TEST-003",
            customer_id="CUST-003",
            customer_name="Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("12000.00"),
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=365),
            status="ALLOCATED",
        )
        db_session.add(contract)
        await db_session.flush()

        pob = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Annual Subscription",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            standalone_ssp=Decimal("12000.00"),
            allocated_ssp=Decimal("12000.00"),
            start_date=date.today(),
            end_date=date.today() + timedelta(days=365),
            is_distinct=True,
        )
        db_session.add(pob)
        await db_session.commit()

        # Recognize
        engine = RecognitionEngine(db_session, tenant_id)
        schedules = await engine.recognize_pob(pob, contract)

        assert schedules is not None
        assert len(schedules) == 13  # 12 months + 1 for any partial

    @pytest.mark.asyncio
    async def test_point_in_time_recognition(self, db_session):
        """Test point-in-time recognition method."""
        from app.models.contracts import RevenueContract, PerformanceObligation

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Create contract and POB
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-TEST-004",
            customer_id="CUST-004",
            customer_name="Test Customer",
            contract_type="ONE_TIME",
            total_transaction_price=Decimal("5000.00"),
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=30),
            status="ALLOCATED",
        )
        db_session.add(contract)
        await db_session.flush()

        pob = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Implementation",
            pob_type="SERVICE",
            recognition_method="POINT_IN_TIME",
            standalone_ssp=Decimal("5000.00"),
            allocated_ssp=Decimal("5000.00"),
            delivery_date=date.today() + timedelta(days=30),
            is_distinct=True,
        )
        db_session.add(pob)
        await db_session.commit()

        # Recognize
        engine = RecognitionEngine(db_session, tenant_id)
        schedules = await engine.recognize_pob(pob, contract)

        assert schedules is not None
        assert len(schedules) == 1  # Single period recognition
        assert schedules[0].recognized_revenue == Decimal("5000.00")


class TestVCEngine:
    """Tests for Variable Consideration Engine."""

    @pytest.mark.asyncio
    async def test_most_likely_amount_estimation(self, db_session):
        """Test most likely amount estimation."""
        from app.models.contracts import RevenueContract

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-VC-001",
            customer_id="CUST-VC",
            customer_name="VC Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("10000.00"),
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=365),
            status="ALLOCATED",
            vc_type="PERFORMANCE_BONUS",
            vc_scenarios=[
                {"amount": 12000, "probability": 0.6},
                {"amount": 10000, "probability": 0.4},
            ],
        )

        engine = VCEngine(db_session, tenant_id)
        estimate = await engine.estimate_vc(contract)

        assert estimate["estimated_vc"] == Decimal("12000.00")  # Most likely

    @pytest.mark.asyncio
    async def test_expected_value_estimation(self, db_session):
        """Test expected value estimation."""
        from app.models.contracts import RevenueContract
        from app.models.policy import VCRule

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Create VC rule with expected value method
        vc_rule = VCRule(
            id=uuid4(),
            tenant_id=tenant_id,
            rule_name="Performance Bonus",
            vc_type="PERFORMANCE_BONUS",
            estimation_method="EXPECTED_VALUE",
            constraint_method="PROBABILITY_THRESHOLD",
            is_active=True,
        )
        db_session.add(vc_rule)
        await db_session.commit()

        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-VC-002",
            customer_id="CUST-VC2",
            customer_name="VC Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("10000.00"),
            currency_code="USD",
            contract_start_date=date.today(),
            contract_end_date=date.today() + timedelta(days=365),
            status="ALLOCATED",
            vc_type="PERFORMANCE_BONUS",
            vc_scenarios=[
                {"amount": 12000, "probability": 0.6},
                {"amount": 8000, "probability": 0.4},
            ],
        )

        engine = VCEngine(db_session, tenant_id)
        estimate = await engine.estimate_vc(contract, vc_rule)

        # Expected value = 12000 * 0.6 + 8000 * 0.4 = 7200 + 3200 = 10400
        expected_value = Decimal("10400.00")
        assert estimate["estimated_vc"] == expected_value


class TestScheduleGenerator:
    """Tests for Revenue Schedule Generator."""

    @pytest.mark.asyncio
    async def test_generate_monthly_schedules(self, db_session):
        """Test monthly schedule generation."""
        from app.models.contracts import RevenueContract, PerformanceObligation
        from app.models.system import AccountingCalendar

        tenant_id = UUID("00000000-0000-0000-0000-000000000001")

        # Create accounting periods
        for i in range(12):
            period = AccountingCalendar(
                id=uuid4(),
                period_name=f"2024-{i+1:02d}",
                org_id=tenant_id,
                period_start_date=date(2024, i+1, 1),
                period_end_date=date(2024, i+1, 28),
                period_status="OPEN",
                period_type="MONTH",
                fiscal_year=2024,
                fiscal_quarter=(i // 3) + 1,
            )
            db_session.add(period)
        await db_session.commit()

        # Create contract and POB
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=tenant_id,
            contract_number="RC-SKED-001",
            customer_id="CUST-SKED",
            customer_name="Schedule Test Customer",
            contract_type="SUBSCRIPTION",
            total_transaction_price=Decimal("12000.00"),
            currency_code="USD",
            contract_start_date=date(2024, 1, 1),
            contract_end_date=date(2024, 12, 31),
            status="ALLOCATED",
        )
        db_session.add(contract)
        await db_session.flush()

        pob = PerformanceObligation(
            id=uuid4(),
            tenant_id=tenant_id,
            rc_id=contract.id,
            pob_name="Annual Subscription",
            pob_type="SERVICE",
            recognition_method="STRAIGHT_LINE",
            standalone_ssp=Decimal("12000.00"),
            allocated_ssp=Decimal("12000.00"),
            start_date=date(2024, 1, 1),
            end_date=date(2024, 12, 31),
            is_distinct=True,
        )
        db_session.add(pob)
        await db_session.commit()

        # Generate schedules
        generator = ScheduleGenerator(db_session, tenant_id)
        schedules = await generator.generate_pob_schedules(pob, contract)

        assert len(schedules) == 12  # 12 monthly schedules

        # Verify monthly amount
        monthly_amount = Decimal("12000.00") / Decimal("12")
        for schedule in schedules:
            assert schedule.recognized_revenue == monthly_amount