"""
Tests for API Routes.
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal
from uuid import uuid4, UUID

from fastapi.testclient import TestClient
from httpx import AsyncClient


class TestHealthRoutes:
    """Tests for health check endpoints."""

    def test_health_check(self, client):
        """Test health check endpoint."""
        response = client.get("/api/v1/health")
        assert response.status_code == 200
        data = response.json()
        assert "status" in data
        assert data["status"] in ["healthy", "degraded"]

    def test_readiness_check(self, client):
        """Test readiness check endpoint."""
        response = client.get("/api/v1/health/ready")
        assert response.status_code in [200, 503]

    def test_liveness_check(self, client):
        """Test liveness check endpoint."""
        response = client.get("/api/v1/health/live")
        assert response.status_code == 200
        data = response.json()
        assert data["status"] == "alive"


class TestAdminRoutes:
    """Tests for admin endpoints."""

    def test_list_currencies(self, client):
        """Test list currencies endpoint."""
        response = client.get("/api/v1/admin/currencies")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_create_currency(self, client):
        """Test create currency endpoint."""
        currency_data = {
            "currency_code": "EUR",
            "currency_name": "Euro",
            "decimal_places": 2,
            "is_functional": False,
            "is_reporting": False,
            "is_transactional": True,
        }
        response = client.post("/api/v1/admin/currencies", json=currency_data)
        assert response.status_code == 201
        data = response.json()
        assert data["message"] == "Currency created successfully"

    def test_list_accounting_periods(self, client):
        """Test list accounting periods endpoint."""
        response = client.get("/api/v1/admin/calendar")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_create_accounting_period(self, client, sample_period_data):
        """Test create accounting period endpoint."""
        period_data = sample_period_data.copy()
        period_data["id"] = str(uuid4())

        response = client.post("/api/v1/admin/calendar", json=period_data)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data

    def test_list_organizations(self, client):
        """Test list organizations endpoint."""
        response = client.get("/api/v1/admin/organizations")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestPolicyRoutes:
    """Tests for policy configuration endpoints."""

    def test_list_rc_grouping_templates(self, client):
        """Test list RC grouping templates."""
        response = client.get("/api/v1/policy/rc-grouping")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_create_rc_grouping_template(self, client):
        """Test create RC grouping template."""
        template_data = {
            "template_name": "Standard Subscription Grouping",
            "grouping_keys": ["customer_id", "contract_type"],
            "grouping_logic": "EXACT_MATCH",
            "include_amendments": True,
            "include_credit_memos": True,
            "contract_type": "SUBSCRIPTION",
        }
        response = client.post("/api/v1/policy/rc-grouping", json=template_data)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data

    def test_list_pob_templates(self, client):
        """Test list POB templates."""
        response = client.get("/api/v1/policy/pob-templates")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_create_pob_template(self, client, sample_pob_template_data):
        """Test create POB template."""
        template_data = sample_pob_template_data.copy()

        response = client.post("/api/v1/policy/pob-templates", json=template_data)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data

    def test_list_ssp_catalog(self, client):
        """Test list SSP catalog."""
        response = client.get("/api/v1/policy/ssp/catalog")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_create_ssp_catalog_entry(self, client, sample_ssp_data):
        """Test create SSP catalog entry."""
        ssp_data = sample_ssp_data.copy()
        ssp_data["effective_start_date"] = "2024-01-01"
        ssp_data["effective_end_date"] = "2024-12-31"

        response = client.post("/api/v1/policy/ssp/catalog", json=ssp_data)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data

    def test_list_vc_rules(self, client):
        """Test list VC rules."""
        response = client.get("/api/v1/policy/vc-rules")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_list_revenue_holds(self, client):
        """Test list revenue holds."""
        response = client.get("/api/v1/policy/holds")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestTransactionRoutes:
    """Tests for transaction endpoints."""

    def test_list_staging_transactions(self, client):
        """Test list staging transactions."""
        response = client.get("/api/v1/transactions/staging")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_import_transactions(self, client, sample_contract_data):
        """Test import transactions."""
        import_data = [{
            "source_system": "TEST",
            "source_id": f"TXN-{uuid4().hex[:8]}",
            "source_date": date.today().isoformat(),
            "contract_type": "SUBSCRIPTION",
            "customer_id": sample_contract_data["customer_id"],
            "customer_name": sample_contract_data["customer_name"],
            "total_amount": 10000.00,
            "currency_code": "USD",
            "lines": [
                {
                    "product_code": "SAAS-001",
                    "product_name": "SaaS Subscription",
                    "quantity": 1,
                    "unit_price": 10000.00,
                    "total_amount": 10000.00,
                    "start_date": date.today().isoformat(),
                    "end_date": (date.today() + timedelta(days=365)).isoformat(),
                }
            ]
        }]

        response = client.post("/api/v1/transactions/staging/import", json=import_data)
        assert response.status_code == 201
        data = response.json()
        assert "imported_count" in data
        assert data["imported_count"] == 1

    def test_get_transaction_stats(self, client):
        """Test transaction statistics."""
        response = client.get("/api/v1/transactions/staging/stats")
        assert response.status_code == 200
        data = response.json()
        assert "status_counts" in data

    def test_list_transaction_errors(self, client):
        """Test list transaction errors."""
        response = client.get("/api/v1/transactions/staging/errors")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestContractRoutes:
    """Tests for contract endpoints."""

    def test_list_contracts(self, client):
        """Test list contracts."""
        response = client.get("/api/v1/contracts")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_create_contract(self, client, sample_contract_data):
        """Test create contract."""
        contract_data = sample_contract_data.copy()
        contract_data["contract_start_date"] = date.today().isoformat()
        contract_data["contract_end_date"] = (date.today() + timedelta(days=365)).isoformat()

        response = client.post("/api/v1/contracts", json=contract_data)
        assert response.status_code == 201
        data = response.json()
        assert "id" in data


class TestRecognitionRoutes:
    """Tests for recognition endpoints."""

    def test_get_waterfall(self, client):
        """Test revenue waterfall."""
        response = client.get(
            "/api/v1/recognition/waterfall",
            params={"start_period": "2024-01", "end_period": "2024-12"}
        )
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)

    def test_list_journal_entries(self, client):
        """Test list journal entries."""
        response = client.get("/api/v1/recognition/journal-entries")
        assert response.status_code == 200
        data = response.json()
        assert isinstance(data, list)


class TestReportRoutes:
    """Tests for report endpoints."""

    def test_revenue_waterfall_report(self, client):
        """Test revenue waterfall report."""
        response = client.get(
            "/api/v1/reports/revenue/waterfall",
            params={"start_period": "2024-01", "end_period": "2024-12"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data
        assert data["report_code"] == "RC-01"

    def test_revenue_rollforward_report(self, client):
        """Test revenue rollforward report."""
        response = client.get(
            "/api/v1/reports/revenue/rollforward",
            params={"period_name": "2024-01"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data
        assert data["report_code"] == "RC-02"

    def test_revenue_summary_report(self, client):
        """Test revenue summary report."""
        response = client.get(
            "/api/v1/reports/revenue/summary",
            params={"period_name": "2024-01"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data

    def test_deferred_revenue_report(self, client):
        """Test deferred revenue report."""
        response = client.get(
            "/api/v1/reports/revenue/deferred",
            params={"as_of_date": date.today().isoformat()}
        )
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data

    def test_contracts_list_report(self, client):
        """Test contracts list report."""
        response = client.get("/api/v1/reports/contracts/list")
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data

    def test_je_summary_report(self, client):
        """Test journal entry summary report."""
        response = client.get(
            "/api/v1/reports/journal-entries/summary",
            params={"period_name": "2024-01"}
        )
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data

    def test_contract_balances_disclosure(self, client):
        """Test contract balances disclosure."""
        response = client.get(
            "/api/v1/reports/disclosures/contract-balances",
            params={"as_of_date": date.today().isoformat()}
        )
        assert response.status_code == 200
        data = response.json()
        assert "report_code" in data


class TestIntegrationScenarios:
    """Integration tests for complete workflows."""

    @pytest.mark.asyncio
    async def test_complete_contract_workflow(self, async_client, db_session):
        """Test complete contract creation and processing workflow."""
        # Step 1: Create accounting period
        period_data = {
            "period_name": "2024-01",
            "org_id": "00000000-0000-0000-0000-000000000001",
            "period_start_date": "2024-01-01",
            "period_end_date": "2024-01-31",
            "period_status": "OPEN",
            "period_type": "MONTH",
            "fiscal_year": 2024,
            "fiscal_quarter": 1,
        }
        response = await async_client.post("/api/v1/admin/calendar", json=period_data)
        assert response.status_code == 201

        # Step 2: Create SSP catalog entry
        ssp_data = {
            "item_identifier": "SAAS-001",
            "item_name": "SaaS Subscription",
            "obligation_type": "SERVICE",
            "currency_code": "USD",
            "effective_start_date": "2024-01-01",
            "effective_end_date": "2024-12-31",
            "ssp_floor": 900.00,
            "ssp_midpoint": 1000.00,
            "ssp_ceiling": 1100.00,
            "ssp_method": "MANUAL",
        }
        response = await async_client.post("/api/v1/policy/ssp/catalog", json=ssp_data)
        assert response.status_code == 201

        # Step 3: Import transaction
        transaction_data = [{
            "source_system": "TEST",
            "source_id": f"TXN-{uuid4().hex[:8]}",
            "source_date": "2024-01-15",
            "contract_type": "SUBSCRIPTION",
            "customer_id": "CUST-001",
            "customer_name": "Test Customer",
            "total_amount": 12000.00,
            "currency_code": "USD",
            "lines": [{
                "product_code": "SAAS-001",
                "product_name": "SaaS Subscription",
                "quantity": 1,
                "unit_price": 12000.00,
                "total_amount": 12000.00,
                "start_date": "2024-01-01",
                "end_date": "2024-12-31",
            }]
        }]
        response = await async_client.post("/api/v1/transactions/staging/import", json=transaction_data)
        assert response.status_code == 201
        data = response.json()
        assert data["imported_count"] == 1


class TestErrorHandling:
    """Tests for error handling."""

    def test_404_not_found(self, client):
        """Test 404 error handling."""
        response = client.get("/api/v1/contracts/nonexistent-id")
        assert response.status_code == 404

    def test_invalid_json(self, client):
        """Test invalid JSON handling."""
        response = client.post(
            "/api/v1/admin/currencies",
            content="invalid json",
            headers={"Content-Type": "application/json"}
        )
        assert response.status_code == 422

    def test_missing_required_field(self, client):
        """Test missing required field validation."""
        incomplete_data = {
            "currency_code": "EUR"
            # Missing currency_name
        }
        response = client.post("/api/v1/admin/currencies", json=incomplete_data)
        assert response.status_code == 422