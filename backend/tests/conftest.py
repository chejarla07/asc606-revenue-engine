"""
Pytest configuration and fixtures for ASC 606 Revenue Recognition Engine tests.
"""

import asyncio
from datetime import date, datetime
from decimal import Decimal
from typing import AsyncGenerator, Generator
from uuid import uuid4, UUID

import pytest
import pytest_asyncio
from sqlalchemy import create_engine
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, async_sessionmaker
from sqlalchemy.orm import sessionmaker
from httpx import AsyncClient
from fastapi.testclient import TestClient

import sys
import os

# Add backend to path
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from app.main import app
from app.database import Base, get_session
from app.config import settings


# Test database URL
TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture(scope="session")
def event_loop() -> Generator:
    """Create event loop for async tests."""
    loop = asyncio.get_event_loop_policy().new_event_loop()
    yield loop
    loop.close()


@pytest_asyncio.fixture(scope="function")
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    """Create async database session for tests."""
    engine = create_async_engine(
        TEST_DATABASE_URL,
        echo=False,
    )

    async_session_maker = async_sessionmaker(
        engine,
        class_=AsyncSession,
        expire_on_commit=False,
    )

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)

    async with async_session_maker() as session:
        yield session

    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.drop_all)

    await engine.dispose()


@pytest.fixture(scope="function")
def client(db_session: AsyncSession) -> Generator:
    """Create test client."""
    async def override_get_session():
        yield db_session

    app.dependency_overrides[get_session] = override_get_session

    with TestClient(app) as test_client:
        yield test_client

    app.dependency_overrides.clear()


@pytest_asyncio.fixture(scope="function")
async def async_client(db_session: AsyncSession) -> AsyncGenerator:
    """Create async test client."""
    async def override_get_session():
        yield db_session

    app.dependency_overrides[get_session] = override_get_session

    async with AsyncClient(app=app, base_url="http://test") as ac:
        yield ac

    app.dependency_overrides.clear()


# ============================================================================
# TEST DATA FIXTURES
# ============================================================================

@pytest.fixture
def tenant_id() -> UUID:
    """Default tenant ID for tests."""
    return UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def org_id() -> UUID:
    """Default organization ID for tests."""
    return UUID("00000000-0000-0000-0000-000000000001")


@pytest.fixture
def sample_contract_data() -> dict:
    """Sample contract data for tests."""
    return {
        "contract_number": "RC-2024-001",
        "customer_id": "CUST-001",
        "customer_name": "Acme Corporation",
        "contract_type": "SUBSCRIPTION",
        "total_transaction_price": Decimal("120000.00"),
        "currency_code": "USD",
        "contract_start_date": "2024-01-01",
        "contract_end_date": "2024-12-31",
        "status": "ACTIVE",
        "lines": [
            {
                "product_code": "SAAS-001",
                "product_name": "SaaS Subscription",
                "quantity": 100,
                "unit_price": Decimal("1000.00"),
                "total_amount": Decimal("100000.00"),
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
            },
            {
                "product_code": "IMPL-001",
                "product_name": "Implementation Services",
                "quantity": 1,
                "unit_price": Decimal("20000.00"),
                "total_amount": Decimal("20000.00"),
                "start_date": "2024-01-01",
                "end_date": "2024-03-31",
            },
        ],
    }


@pytest.fixture
def sample_pob_template_data() -> dict:
    """Sample POB template data for tests."""
    return {
        "template_code": "SAAS-MONTHLY",
        "template_name": "SaaS Monthly Subscription",
        "pob_type": "SERVICE",
        "recognition_method": "STRAIGHT_LINE",
        "recognition_basis": "OVER_TIME",
        "term_source": "CONTRACT_LINE",
        "is_allocatable": True,
        "is_seed_pob": False,
        "vc_types_enabled": [],
    }


@pytest.fixture
def sample_ssp_data() -> dict:
    """Sample SSP catalog data for tests."""
    return {
        "item_identifier": "SAAS-001",
        "item_name": "SaaS Subscription",
        "obligation_type": "SERVICE",
        "currency_code": "USD",
        "effective_start_date": "2024-01-01",
        "effective_end_date": "2024-12-31",
        "ssp_floor": Decimal("900.00"),
        "ssp_midpoint": Decimal("1000.00"),
        "ssp_ceiling": Decimal("1100.00"),
        "ssp_method": "MANUAL",
        "confidence_score": Decimal("0.95"),
        "sample_size": 100,
    }


@pytest.fixture
def sample_period_data() -> dict:
    """Sample accounting period data for tests."""
    return {
        "period_name": "2024-01",
        "org_id": "00000000-0000-0000-0000-000000000001",
        "period_start_date": "2024-01-01",
        "period_end_date": "2024-01-31",
        "period_status": "OPEN",
        "period_type": "MONTH",
        "fiscal_year": 2024,
        "fiscal_quarter": 1,
    }


@pytest.fixture
def sample_journal_entry_data() -> dict:
    """Sample journal entry data for tests."""
    return {
        "journal_number": "JE-2024-001",
        "period_name": "2024-01",
        "journal_type": "REVENUE_RECOGNITION",
        "status": "DRAFT",
        "functional_currency": "USD",
        "description": "Revenue recognition for January 2024",
        "lines": [
            {
                "account_code": "DEFERRED_REV",
                "account_name": "Deferred Revenue",
                "debit_amount": Decimal("10000.00"),
                "credit_amount": None,
            },
            {
                "account_code": "REV",
                "account_name": "Revenue",
                "debit_amount": None,
                "credit_amount": Decimal("10000.00"),
            },
        ],
    }


# ============================================================================
# MODEL FACTORIES
# ============================================================================

class ModelFactory:
    """Factory for creating test model instances."""

    @staticmethod
    def create_contract(**kwargs) -> dict:
        """Create a contract with defaults."""
        defaults = {
            "id": str(uuid4()),
            "contract_number": f"RC-{uuid4().hex[:8].upper()}",
            "customer_id": "CUST-001",
            "customer_name": "Test Customer",
            "contract_type": "SUBSCRIPTION",
            "total_transaction_price": Decimal("10000.00"),
            "currency_code": "USD",
            "contract_start_date": date.today(),
            "contract_end_date": date.today().replace(year=date.today().year + 1),
            "status": "ACTIVE",
        }
        defaults.update(kwargs)
        return defaults

    @staticmethod
    def create_pob(**kwargs) -> dict:
        """Create a POB with defaults."""
        defaults = {
            "id": str(uuid4()),
            "pob_name": "Test POB",
            "pob_type": "SERVICE",
            "recognition_method": "STRAIGHT_LINE",
            "allocated_ssp": Decimal("5000.00"),
            "recognition_status": "PENDING",
        }
        defaults.update(kwargs)
        return defaults

    @staticmethod
    def create_schedule(**kwargs) -> dict:
        """Create a revenue schedule with defaults."""
        defaults = {
            "id": str(uuid4()),
            "period_name": f"{date.today().year}-{date.today().month:02d}",
            "period_start_date": date.today().replace(day=1),
            "period_end_date": date.today().replace(day=28),
            "beginning_balance": Decimal("10000.00"),
            "new_revenue": Decimal("0.00"),
            "recognized_revenue": Decimal("1000.00"),
            "ending_balance": Decimal("9000.00"),
            "deferred_balance": Decimal("9000.00"),
        }
        defaults.update(kwargs)
        return defaults


# ============================================================================
# TEST UTILITIES
# ============================================================================

def assert_response_ok(response, expected_status: int = 200):
    """Assert response is successful."""
    assert response.status_code == expected_status, f"Expected {expected_status}, got {response.status_code}: {response.text}"


def assert_response_created(response):
    """Assert response is 201 Created."""
    assert_response_ok(response, 201)


def assert_response_not_found(response):
    """Assert response is 404 Not Found."""
    assert response.status_code == 404


def assert_response_bad_request(response):
    """Assert response is 400 Bad Request."""
    assert response.status_code == 400


async def create_test_contract(db_session: AsyncSession, **kwargs) -> dict:
    """Create a test contract in the database."""
    from app.models.contracts import RevenueContract, RevenueContractLine

    contract_data = ModelFactory.create_contract(**kwargs)

    contract = RevenueContract(
        id=UUID(contract_data["id"]),
        tenant_id=UUID("00000000-0000-0000-0000-000000000001"),
        contract_number=contract_data["contract_number"],
        customer_id=contract_data["customer_id"],
        customer_name=contract_data["customer_name"],
        contract_type=contract_data["contract_type"],
        total_transaction_price=contract_data["total_transaction_price"],
        currency_code=contract_data["currency_code"],
        contract_start_date=contract_data["contract_start_date"],
        contract_end_date=contract_data["contract_end_date"],
        status=contract_data["status"],
    )

    db_session.add(contract)
    await db_session.commit()

    return contract_data