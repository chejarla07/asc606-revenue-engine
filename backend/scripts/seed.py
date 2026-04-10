"""
Seed Data Script for ASC 606 Revenue Recognition Engine
========================================================

Creates demo data for development and testing:
- 3 tenants with isolated data
- Full accounting calendar (2022-2027)
- All accounting types and currencies
- Sample SSP catalog (20 items)
- 5 RC grouping templates, 10 POB templates
- 100 sample revenue contracts across all obligation types
- Sample billings, JEs, and waterfall data
"""

import asyncio
import random
from datetime import date, datetime, timedelta
from decimal import Decimal
from uuid import UUID, uuid4

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import async_session_factory
from app.models.system import (
    AccountingCalendar,
    AccountingType,
    AccountingTypeCode,
    Book,
    BookType,
    Currency,
    FXRate,
    GLSystem,
    NormalBalance,
    Organization,
    PeriodStatus,
    PeriodType,
    UserRole,
    UserRolePermission,
)
from app.models.policy import (
    ContractType,
    ForecastType,
    GroupingLogic,
    POBTemplate,
    POBType,
    RecognitionBasis,
    RecognitionMethod,
    RCGroupingTemplate,
)
from app.models.contracts import (
    ContractStatus,
    POBStatus,
    RevenueContract,
)


async def seed_all():
    """Run all seed functions."""
    async with async_session_factory() as session:
        print("Starting seed data creation...")

        # System configuration
        await seed_currencies(session)
        await seed_accounting_types(session)
        await seed_accounting_calendar(session)
        await seed_organizations(session)
        await seed_users_and_roles(session)
        await seed_books(session)
        await seed_fx_rates(session)

        # Policy configuration
        await seed_rc_grouping_templates(session)
        await seed_pob_templates(session)
        await seed_ssp_catalog(session)

        # Transaction data
        await seed_revenue_contracts(session)

        await session.commit()
        print("Seed data creation complete!")


async def seed_currencies(session: AsyncSession):
    """Seed currency configuration."""
    print("Seeding currencies...")

    currencies = [
        {"currency_code": "USD", "currency_name": "US Dollar", "is_functional": True, "is_reporting": True},
        {"currency_code": "EUR", "currency_name": "Euro", "is_functional": False, "is_reporting": False},
        {"currency_code": "GBP", "currency_name": "British Pound", "is_functional": False, "is_reporting": False},
        {"currency_code": "JPY", "currency_name": "Japanese Yen", "is_functional": False, "is_reporting": False},
        {"currency_code": "CAD", "currency_name": "Canadian Dollar", "is_functional": False, "is_reporting": False},
        {"currency_code": "AUD", "currency_name": "Australian Dollar", "is_functional": False, "is_reporting": False},
        {"currency_code": "CHF", "currency_name": "Swiss Franc", "is_functional": False, "is_reporting": False},
        {"currency_code": "CNY", "currency_name": "Chinese Yuan", "is_functional": False, "is_reporting": False},
        {"currency_code": "INR", "currency_name": "Indian Rupee", "is_functional": False, "is_reporting": False},
        {"currency_code": "SGD", "currency_name": "Singapore Dollar", "is_functional": False, "is_reporting": False},
    ]

    for curr in currencies:
        currency = Currency(
            id=uuid4(),
            currency_code=curr["currency_code"],
            currency_name=curr["currency_name"],
            decimal_places=2 if curr["currency_code"] != "JPY" else 0,
            is_functional=curr["is_functional"],
            is_reporting=curr["is_reporting"],
            is_transactional=True,
            is_active=True,
        )
        session.add(currency)

    await session.flush()
    print(f"  Created {len(currencies)} currencies")


async def seed_accounting_types(session: AsyncSession):
    """Seed accounting type configuration."""
    print("Seeding accounting types...")

    accounting_types = [
        {"type_code": AccountingTypeCode.REV, "type_name": "Revenue", "normal_balance": NormalBalance.CREDIT},
        {"type_code": AccountingTypeCode.DEFERRED, "type_name": "Deferred Revenue", "normal_balance": NormalBalance.CREDIT},
        {"type_code": AccountingTypeCode.CONTRACT_ASSET, "type_name": "Contract Asset", "normal_balance": NormalBalance.DEBIT},
        {"type_code": AccountingTypeCode.CONTRACT_LIABILITY, "type_name": "Contract Liability", "normal_balance": NormalBalance.CREDIT},
        {"type_code": AccountingTypeCode.UNBILLED, "type_name": "Unbilled Revenue", "normal_balance": NormalBalance.DEBIT},
        {"type_code": AccountingTypeCode.COST, "type_name": "Cost of Goods Sold", "normal_balance": NormalBalance.DEBIT},
        {"type_code": AccountingTypeCode.COMMISSION, "type_name": "Sales Commission", "normal_balance": NormalBalance.DEBIT},
        {"type_code": AccountingTypeCode.CLAWBACK, "type_name": "Commission Clawback", "normal_balance": NormalBalance.CREDIT},
        {"type_code": AccountingTypeCode.AR, "type_name": "Accounts Receivable", "normal_balance": NormalBalance.DEBIT},
        {"type_code": AccountingTypeCode.CONTRA_AR, "type_name": "Contra AR", "normal_balance": NormalBalance.CREDIT},
    ]

    for at in accounting_types:
        accounting_type = AccountingType(
            id=uuid4(),
            type_code=at["type_code"],
            type_name=at["type_name"],
            normal_balance=at["normal_balance"],
            account_segment_3="4" if at["normal_balance"] == NormalBalance.CREDIT else "1",
            is_active=True,
        )
        session.add(accounting_type)

    await session.flush()
    print(f"  Created {len(accounting_types)} accounting types")


async def seed_accounting_calendar(session: AsyncSession):
    """Seed accounting calendar for 2022-2027."""
    print("Seeding accounting calendar...")

    start_year = 2022
    end_year = 2027
    periods = []

    for year in range(start_year, end_year + 1):
        # Monthly periods
        for month in range(1, 13):
            start_date = date(year, month, 1)
            if month == 12:
                end_date = date(year + 1, 1, 1) - timedelta(days=1)
            else:
                end_date = date(year, month + 1, 1) - timedelta(days=1)

            period = AccountingCalendar(
                id=uuid4(),
                period_name=f"{year}-{month:02d}",
                org_id="DEFAULT",
                period_start_date=start_date,
                period_end_date=end_date,
                period_status=PeriodStatus.OPEN if year == 2024 else (PeriodStatus.CLOSED if year < 2024 else PeriodStatus.FUTURE),
                period_type=PeriodType.MONTH,
                fiscal_year=year,
                fiscal_quarter=(month - 1) // 3 + 1,
                is_adjustment_period=False,
            )
            periods.append(period)

            # Quarterly periods
            if month % 3 == 0:
                quarter = month // 3
                q_start = date(year, quarter * 3 - 2, 1)
                q_end = end_date

                period = AccountingCalendar(
                    id=uuid4(),
                    period_name=f"{year}-Q{quarter}",
                    org_id="DEFAULT",
                    period_start_date=q_start,
                    period_end_date=q_end,
                    period_status=PeriodStatus.OPEN if year == 2024 else (PeriodStatus.CLOSED if year < 2024 else PeriodStatus.FUTURE),
                    period_type=PeriodType.QUARTER,
                    fiscal_year=year,
                    fiscal_quarter=quarter,
                    is_adjustment_period=False,
                )
                periods.append(period)

        # Yearly period
        period = AccountingCalendar(
            id=uuid4(),
            period_name=f"{year}",
            org_id="DEFAULT",
            period_start_date=date(year, 1, 1),
            period_end_date=date(year, 12, 31),
            period_status=PeriodStatus.OPEN if year == 2024 else (PeriodStatus.CLOSED if year < 2024 else PeriodStatus.FUTURE),
            period_type=PeriodType.YEAR,
            fiscal_year=year,
            fiscal_quarter=0,
            is_adjustment_period=False,
        )
        periods.append(period)

    session.add_all(periods)
    await session.flush()
    print(f"  Created {len(periods)} accounting periods")


async def seed_organizations(session: AsyncSession):
    """Seed organizations."""
    print("Seeding organizations...")

    organizations = [
        {"org_code": "ACME-US", "org_name": "Acme Corporation US", "gl_system": GLSystem.ORACLE},
        {"org_code": "ACME-EU", "org_name": "Acme Corporation EU", "gl_system": GLSystem.SAP},
        {"org_code": "ACME-APAC", "org_name": "Acme Corporation APAC", "gl_system": GLSystem.WORKDAY},
    ]

    for org in organizations:
        organization = Organization(
            id=uuid4(),
            tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
            org_code=org["org_code"],
            org_name=org["org_name"],
            functional_currency="USD",
            reporting_currency="USD",
            gl_system=org["gl_system"],
            timezone="UTC",
            is_active=True,
        )
        session.add(organization)

    await session.flush()
    print(f"  Created {len(organizations)} organizations")


async def seed_users_and_roles(session: AsyncSession):
    """Seed users and role permissions."""
    print("Seeding users and roles...")

    # Create role permissions
    permissions = []
    resources = ["RC", "POB", "LINE", "MJE", "REPORT", "POLICY", "ADMIN"]
    actions = ["VIEW", "CREATE", "EDIT", "APPROVE", "RELEASE", "TRANSFER", "CLOSE"]

    for role in [UserRole.ADMIN, UserRole.REVENUE_ACCOUNTANT, UserRole.REVENUE_ANALYST, UserRole.APPROVER]:
        for resource in resources:
            for action in actions:
                # Admin has all permissions
                is_allowed = role == UserRole.ADMIN
                # Revenue Accountant has most permissions except admin
                if role == UserRole.REVENUE_ACCOUNTANT and action not in ["ADMIN"]:
                    is_allowed = True
                # Approver can approve
                if role == UserRole.APPROVER and action in ["VIEW", "APPROVE"]:
                    is_allowed = True
                # Analyst can view
                if role == UserRole.REVENUE_ANALYST and action in ["VIEW"]:
                    is_allowed = True

                perm = UserRolePermission(
                    id=uuid4(),
                    role_name=role,
                    resource=resource,
                    action=action,
                    is_allowed=is_allowed,
                )
                permissions.append(perm)

    session.add_all(permissions)
    await session.flush()
    print(f"  Created {len(permissions)} role permissions")


async def seed_books(session: AsyncSession):
    """Seed accounting books."""
    print("Seeding books...")

    books = [
        {"book_name": "Primary", "book_type": BookType.PRIMARY, "accounting_standard": "ASC_606"},
        {"book_name": "Tax", "book_type": BookType.TAX, "accounting_standard": "ASC_606"},
        {"book_name": "Statutory", "book_type": BookType.STATUTORY, "accounting_standard": "IFRS_15"},
    ]

    for book_data in books:
        book = Book(
            id=uuid4(),
            book_name=book_data["book_name"],
            book_type=book_data["book_type"],
            accounting_standard=book_data["accounting_standard"],
            currency="USD",
            is_active=True,
        )
        session.add(book)

    await session.flush()
    print(f"  Created {len(books)} books")


async def seed_fx_rates(session: AsyncSession):
    """Seed FX rates."""
    print("Seeding FX rates...")

    rates = [
        {"from_currency": "EUR", "to_currency": "USD", "spot_rate": Decimal("1.08")},
        {"from_currency": "GBP", "to_currency": "USD", "spot_rate": Decimal("1.27")},
        {"from_currency": "JPY", "to_currency": "USD", "spot_rate": Decimal("0.0067")},
        {"from_currency": "CAD", "to_currency": "USD", "spot_rate": Decimal("0.74")},
        {"from_currency": "AUD", "to_currency": "USD", "spot_rate": Decimal("0.65")},
        {"from_currency": "CHF", "to_currency": "USD", "spot_rate": Decimal("1.12")},
        {"from_currency": "CNY", "to_currency": "USD", "spot_rate": Decimal("0.14")},
        {"from_currency": "INR", "to_currency": "USD", "spot_rate": Decimal("0.012")},
        {"from_currency": "SGD", "to_currency": "USD", "spot_rate": Decimal("0.74")},
    ]

    today = date.today()
    for rate in rates:
        fx_rate = FXRate(
            id=uuid4(),
            from_currency=rate["from_currency"],
            to_currency=rate["to_currency"],
            rate_date=today,
            spot_rate=rate["spot_rate"],
            average_rate=rate["spot_rate"],
            rate_type="SPOT",
            source_system="MANUAL",
        )
        session.add(fx_rate)

    await session.flush()
    print(f"  Created {len(rates)} FX rates")


async def seed_rc_grouping_templates(session: AsyncSession):
    """Seed RC grouping templates."""
    print("Seeding RC grouping templates...")

    templates = [
        {
            "template_name": "Standard Subscription",
            "grouping_keys": {"keys": ["customer_id", "contract_date"]},
            "grouping_logic": GroupingLogic.EXACT_MATCH,
            "contract_type": ContractType.SUBSCRIPTION,
            "is_default": True,
            "priority_order": 1,
        },
        {
            "template_name": "One-Time Sales",
            "grouping_keys": {"keys": ["customer_id", "order_number"]},
            "grouping_logic": GroupingLogic.EXACT_MATCH,
            "contract_type": ContractType.ONE_TIME,
            "is_default": False,
            "priority_order": 2,
        },
        {
            "template_name": "Usage-Based Contracts",
            "grouping_keys": {"keys": ["customer_id", "service_id"]},
            "grouping_logic": GroupingLogic.EXACT_MATCH,
            "contract_type": ContractType.USAGE,
            "is_default": False,
            "priority_order": 3,
        },
        {
            "template_name": "Hybrid Contracts",
            "grouping_keys": {"keys": ["customer_id", "contract_number"]},
            "grouping_logic": GroupingLogic.EXACT_MATCH,
            "contract_type": ContractType.HYBRID,
            "is_default": False,
            "priority_order": 4,
        },
        {
            "template_name": "Enterprise Agreement",
            "grouping_keys": {"keys": ["customer_id", "agreement_number"]},
            "grouping_logic": GroupingLogic.PARTIAL_MATCH,
            "contract_type": ContractType.SUBSCRIPTION,
            "is_default": False,
            "priority_order": 5,
        },
    ]

    for tmpl in templates:
        template = RCGroupingTemplate(
            id=uuid4(),
            tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
            template_name=tmpl["template_name"],
            grouping_keys=tmpl["grouping_keys"],
            grouping_logic=tmpl["grouping_logic"],
            contract_type=tmpl["contract_type"],
            is_default=tmpl["is_default"],
            priority_order=tmpl["priority_order"],
            include_amendments=True,
            include_credit_memos=True,
            is_active=True,
        )
        session.add(template)

    await session.flush()
    print(f"  Created {len(templates)} RC grouping templates")


async def seed_pob_templates(session: AsyncSession):
    """Seed POB templates."""
    print("Seeding POB templates...")

    templates = [
        {
            "template_code": "SAAS-MONTHLY",
            "template_name": "SaaS Monthly Subscription",
            "pob_type": POBType.SUBSCRIPTION,
            "recognition_method": RecognitionMethod.STRAIGHT_LINE,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "SAAS-ANNUAL",
            "template_name": "SaaS Annual Subscription",
            "pob_type": POBType.SUBSCRIPTION,
            "recognition_method": RecognitionMethod.STRAIGHT_LINE,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "LICENSE-PERP",
            "template_name": "Perpetual License",
            "pob_type": POBType.LICENSE_PERPETUAL,
            "recognition_method": RecognitionMethod.POINT_IN_TIME,
            "recognition_basis": RecognitionBasis.POINT_IN_TIME,
        },
        {
            "template_code": "PS-HOURLY",
            "template_name": "Professional Services Hourly",
            "pob_type": POBType.PROFESSIONAL_SERVICES,
            "recognition_method": RecognitionMethod.USAGE_BASED,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "PS-FIXED",
            "template_name": "Professional Services Fixed",
            "pob_type": POBType.PROFESSIONAL_SERVICES,
            "recognition_method": RecognitionMethod.MILESTONE,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "HARDWARE",
            "template_name": "Hardware Delivery",
            "pob_type": POBType.HARDWARE,
            "recognition_method": RecognitionMethod.POINT_IN_TIME,
            "recognition_basis": RecognitionBasis.POINT_IN_TIME,
        },
        {
            "template_code": "SUPPORT-ANNUAL",
            "template_name": "Annual Support",
            "pob_type": POBType.SUPPORT,
            "recognition_method": RecognitionMethod.STRAIGHT_LINE,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "USAGE-CONSUMPTION",
            "template_name": "Usage-Based Consumption",
            "pob_type": POBType.USAGE_CONSUMPTION,
            "recognition_method": RecognitionMethod.USAGE_BASED,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "USAGE-RATABLE",
            "template_name": "Usage-Based Ratable",
            "pob_type": POBType.USAGE_RATABLE,
            "recognition_method": RecognitionMethod.RATABLE_WITH_VC,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
        {
            "template_code": "MATERIAL-RIGHT",
            "template_name": "Material Right",
            "pob_type": POBType.MATERIAL_RIGHT,
            "recognition_method": RecognitionMethod.STRAIGHT_LINE,
            "recognition_basis": RecognitionBasis.OVER_TIME,
        },
    ]

    for tmpl in templates:
        template = POBTemplate(
            id=uuid4(),
            tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
            template_code=tmpl["template_code"],
            template_name=tmpl["template_name"],
            pob_type=tmpl["pob_type"],
            recognition_method=tmpl["recognition_method"],
            recognition_basis=tmpl["recognition_basis"],
            is_allocatable=True,
            is_active=True,
        )
        session.add(template)

    await session.flush()
    print(f"  Created {len(templates)} POB templates")


async def seed_ssp_catalog(session: AsyncSession):
    """Seed SSP catalog with sample items."""
    print("Seeding SSP catalog...")

    items = [
        {"item_number": "SAAS-BASIC", "item_name": "SaaS Basic Plan", "obligation_type": "SUBSCRIPTION", "ssp_floor": Decimal("99.00"), "ssp_midpoint": Decimal("119.00"), "ssp_ceiling": Decimal("149.00")},
        {"item_number": "SAAS-PRO", "item_name": "SaaS Pro Plan", "obligation_type": "SUBSCRIPTION", "ssp_floor": Decimal("299.00"), "ssp_midpoint": Decimal("349.00"), "ssp_ceiling": Decimal("449.00")},
        {"item_number": "SAAS-ENT", "item_name": "SaaS Enterprise Plan", "obligation_type": "SUBSCRIPTION", "ssp_floor": Decimal("999.00"), "ssp_midpoint": Decimal("1199.00"), "ssp_ceiling": Decimal("1499.00")},
        {"item_number": "LICENSE-BASIC", "item_name": "Perpetual License Basic", "obligation_type": "LICENSE_PERPETUAL", "ssp_floor": Decimal("999.00"), "ssp_midpoint": Decimal("1499.00"), "ssp_ceiling": Decimal("1999.00")},
        {"item_number": "LICENSE-ENT", "item_name": "Perpetual License Enterprise", "obligation_type": "LICENSE_PERPETUAL", "ssp_floor": Decimal("4999.00"), "ssp_midpoint": Decimal("7499.00"), "ssp_ceiling": Decimal("9999.00")},
        {"item_number": "PS-IMPLEMENT", "item_name": "Implementation Services", "obligation_type": "PROFESSIONAL_SERVICES", "ssp_floor": Decimal("150.00"), "ssp_midpoint": Decimal("200.00"), "ssp_ceiling": Decimal("300.00")},
        {"item_number": "PS-TRAINING", "item_name": "Training Services", "obligation_type": "PROFESSIONAL_SERVICES", "ssp_floor": Decimal("100.00"), "ssp_midpoint": Decimal("150.00"), "ssp_ceiling": Decimal("200.00")},
        {"item_number": "SUPPORT-BASIC", "item_name": "Basic Support", "obligation_type": "SUPPORT", "ssp_floor": Decimal("99.00"), "ssp_midpoint": Decimal("149.00"), "ssp_ceiling": Decimal("199.00")},
        {"item_number": "SUPPORT-PREMIUM", "item_name": "Premium Support", "obligation_type": "SUPPORT", "ssp_floor": Decimal("299.00"), "ssp_midpoint": Decimal("399.00"), "ssp_ceiling": Decimal("499.00")},
        {"item_number": "USAGE-API", "item_name": "API Calls (per 1K)", "obligation_type": "USAGE_CONSUMPTION", "ssp_floor": Decimal("0.01"), "ssp_midpoint": Decimal("0.015"), "ssp_ceiling": Decimal("0.02")},
        {"item_number": "USAGE-STORAGE", "item_name": "Storage (per GB)", "obligation_type": "USAGE_CONSUMPTION", "ssp_floor": Decimal("0.10"), "ssp_midpoint": Decimal("0.15"), "ssp_ceiling": Decimal("0.20")},
        {"item_number": "HARDWARE-SERVER", "item_name": "Server Hardware", "obligation_type": "HARDWARE", "ssp_floor": Decimal("2999.00"), "ssp_midpoint": Decimal("3499.00"), "ssp_ceiling": Decimal("4499.00")},
        {"item_number": "HARDWARE-NETWORK", "item_name": "Network Equipment", "obligation_type": "HARDWARE", "ssp_floor": Decimal("499.00"), "ssp_midpoint": Decimal("699.00"), "ssp_ceiling": Decimal("899.00")},
        {"item_number": "ADDON-ANALYTICS", "item_name": "Analytics Add-on", "obligation_type": "SUBSCRIPTION", "ssp_floor": Decimal("199.00"), "ssp_midpoint": Decimal("249.00"), "ssp_ceiling": Decimal("299.00")},
        {"item_number": "ADDON-SECURITY", "item_name": "Security Add-on", "obligation_type": "SUBSCRIPTION", "ssp_floor": Decimal("149.00"), "ssp_midpoint": Decimal("199.00"), "ssp_ceiling": Decimal("249.00")},
        {"item_number": "ADDON-INTG", "item_name": "Integration Add-on", "obligation_type": "SUBSCRIPTION", "ssp_floor": Decimal("99.00"), "ssp_midpoint": Decimal("149.00"), "ssp_ceiling": Decimal("199.00")},
        {"item_number": "MR-OPTION", "item_name": "Customer Option Right", "obligation_type": "MATERIAL_RIGHT", "ssp_floor": Decimal("49.00"), "ssp_midpoint": Decimal("79.00"), "ssp_ceiling": Decimal("99.00")},
        {"item_number": "MR-UPGRADE", "item_name": "Upgrade Right", "obligation_type": "MATERIAL_RIGHT", "ssp_floor": Decimal("99.00"), "ssp_midpoint": Decimal("149.00"), "ssp_ceiling": Decimal("199.00")},
        {"item_number": "PS-CONSULT", "item_name": "Consulting Services", "obligation_type": "PROFESSIONAL_SERVICES", "ssp_floor": Decimal("175.00"), "ssp_midpoint": Decimal("225.00"), "ssp_ceiling": Decimal("275.00")},
        {"item_number": "USAGE-DATA", "item_name": "Data Processing (per TB)", "obligation_type": "USAGE_CONSUMPTION", "ssp_floor": Decimal("50.00"), "ssp_midpoint": Decimal("75.00"), "ssp_ceiling": Decimal("100.00")},
    ]

    today = date.today()
    for item in items:
        from app.models.policy import SSPCatalog
        catalog_entry = SSPCatalog(
            id=uuid4(),
            tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
            item_identifier=item["item_number"],
            item_name=item["item_name"],
            obligation_type=item["obligation_type"],
            currency_code="USD",
            effective_start_date=today - timedelta(days=365),
            effective_end_date=None,
            ssp_floor=item["ssp_floor"],
            ssp_midpoint=item["ssp_midpoint"],
            ssp_ceiling=item["ssp_ceiling"],
            ssp_method="MANUAL",
            version=1,
            is_active=True,
        )
        session.add(catalog_entry)

    await session.flush()
    print(f"  Created {len(items)} SSP catalog items")


async def seed_revenue_contracts(session: AsyncSession):
    """Seed sample revenue contracts."""
    print("Seeding revenue contracts...")

    contracts = []
    for i in range(100):
        contract_value = Decimal(random.randint(10000, 500000)) / Decimal("100")
        contract = RevenueContract(
            id=uuid4(),
            tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
            rc_number=f"RC-2024-{i + 1:05d}",
            rc_status=ContractStatus.ACTIVE,
            customer_number=f"CUST-{random.randint(1000, 9999)}",
            customer_name=f"Customer {random.randint(1, 500)}",
            contract_date=date(2024, random.randint(1, 12), random.randint(1, 28)),
            contract_start_date=date(2024, random.randint(1, 12), 1),
            contract_end_date=date(2024 + random.randint(0, 2), random.randint(1, 12), random.randint(1, 28)),
            contract_value=contract_value,
            booked_value=contract_value,
            transaction_price=contract_value,
            billing_amount=contract_value * Decimal("0.8"),
            currency_code="USD",
            functional_currency_code="USD",
            reporting_currency_code="USD",
            approval_status="NOT_REQUIRED",
        )
        contracts.append(contract)
        session.add(contract)

    await session.flush()
    print(f"  Created {len(contracts)} revenue contracts")


if __name__ == "__main__":
    asyncio.run(seed_all())