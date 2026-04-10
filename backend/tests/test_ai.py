"""
Tests for AI Layer.
"""

import pytest
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import Mock, patch, AsyncMock

from app.ai.pob_disaggregation import POBDisaggregator, POBAnalysisResult, POBSuggestion
from app.ai.ssp_regression import SSPRegressor, SSPAnalysisResult, SSPTrainingData
from app.ai.anomaly_detection import AnomalyDetector, Anomaly
from app.ai.deal_preview import DealPreviewEngine, DealPreviewResult


class TestPOBDisaggregator:
    """Tests for POB Disaggregation."""

    @pytest.fixture
    def pob_disaggregator(self):
        """Create POB disaggregator instance."""
        return POBDisaggregator(api_key="test-key")

    @pytest.fixture
    def sample_contract(self):
        """Sample contract for testing."""
        return {
            "id": "test-contract-001",
            "customer_name": "Test Customer",
            "contract_type": "SUBSCRIPTION",
            "total_amount": 100000.00,
            "start_date": date.today().isoformat(),
            "end_date": (date.today() + timedelta(days=365)).isoformat(),
            "lines": [
                {
                    "product_code": "SAAS-001",
                    "product_name": "SaaS Platform Subscription",
                    "description": "Annual SaaS subscription",
                    "quantity": 100,
                    "unit_price": 800.00,
                    "total_amount": 80000.00,
                    "start_date": date.today().isoformat(),
                    "end_date": (date.today() + timedelta(days=365)).isoformat(),
                },
                {
                    "product_code": "IMPL-001",
                    "product_name": "Implementation Services",
                    "description": "One-time implementation",
                    "quantity": 1,
                    "unit_price": 20000.00,
                    "total_amount": 20000.00,
                    "start_date": date.today().isoformat(),
                    "end_date": (date.today() + timedelta(days=90)).isoformat(),
                },
            ],
        }

    def test_build_analysis_prompt(self, pob_disaggregator, sample_contract):
        """Test prompt building for AI analysis."""
        prompt = pob_disaggregator._build_analysis_prompt(sample_contract)

        assert "Test Customer" in prompt
        assert "SUBSCRIPTION" in prompt
        assert "SAAS-001" in prompt
        assert "IMPL-001" in prompt
        assert "ASC 606" in prompt

    def test_fallback_analysis(self, pob_disaggregator):
        """Test fallback analysis when AI unavailable."""
        result = pob_disaggregator._fallback_analysis("test prompt")

        assert "suggested_pobs" in result
        assert "disaggregation_reasoning" in result
        assert len(result["warnings"]) > 0

    @pytest.mark.asyncio
    async def test_analyze_contract(self, pob_disaggregator, sample_contract):
        """Test contract analysis."""
        # Mock the AI client
        pob_disaggregator._client = Mock()
        pob_disaggregator._client.messages = Mock()
        pob_disaggregator._client.messages.create = Mock(return_value=Mock(
            content=[Mock(text='{"suggested_pobs": [{"pob_name": "SaaS Subscription", "pob_type": "SERVICE", "recognition_method": "STRAIGHT_LINE", "confidence_score": 0.9, "reasoning": "Distinct service"}], "disaggregation_reasoning": "Test", "compliance_notes": [], "warnings": []}')]
        ))

        result = await pob_disaggregator.analyze_contract(sample_contract)

        assert result is not None
        assert result.contract_id == sample_contract["id"]
        assert isinstance(result, POBAnalysisResult)

    @pytest.mark.asyncio
    async def test_get_pob_recommendations(self, pob_disaggregator):
        """Test POB recommendations."""
        lines = [
            {"product_code": "SAAS-001", "product_name": "SaaS Platform"},
            {"product_code": "IMPL-001", "product_name": "Implementation"},
        ]

        # Mock analyze_contract
        pob_disaggregator._client = Mock()
        pob_disaggregator._client.messages = Mock()
        pob_disaggregator._client.messages.create = Mock(return_value=Mock(
            content=[Mock(text='{"suggested_pobs": [{"pob_name": "Platform", "pob_type": "SERVICE", "recognition_method": "STRAIGHT_LINE", "confidence_score": 0.85, "reasoning": "Subscription service"}], "disaggregation_reasoning": "Test", "compliance_notes": [], "warnings": []}')]
        ))

        recommendations = await pob_disaggregator.get_pob_recommendations(lines, "SUBSCRIPTION")

        assert isinstance(recommendations, list)


class TestSSPRegressor:
    """Tests for SSP Regression Analysis."""

    @pytest.fixture
    def ssp_regressor(self):
        """Create SSP regressor instance."""
        return SSPRegressor(use_ml=False)  # Use statistical methods for tests

    @pytest.fixture
    def sample_training_data(self):
        """Sample training data for SSP."""
        data = []
        base_date = date.today() - timedelta(days=365)

        for i in range(100):
            # Vary price slightly around $1000
            price = 1000 + (i % 10) * 50 - 250
            data.append(SSPTrainingData(
                product_code="SAAS-001",
                transaction_date=base_date + timedelta(days=i),
                amount=Decimal(str(price)),
                quantity=Decimal("1"),
                customer_type="ENTERPRISE" if i % 2 == 0 else "SMB",
                region="NA",
            ))

        return data

    def test_statistical_estimate(self, ssp_regressor, sample_training_data):
        """Test statistical SSP estimation."""
        import asyncio

        result = asyncio.run(ssp_regressor.estimate_ssp(
            "SAAS-001",
            sample_training_data,
        ))

        assert result is not None
        assert result.product_code == "SAAS-001"
        assert result.method == "STATISTICAL"
        assert result.ssp_floor <= result.ssp_midpoint <= result.ssp_ceiling
        assert result.sample_size == 100

    def test_estimate_ssp_insufficient_data(self, ssp_regressor):
        """Test SSP estimation with insufficient data."""
        import asyncio

        result = asyncio.run(ssp_regressor.estimate_ssp(
            "PRODUCT-001",
            [],  # No data
        ))

        assert result.method == "MANUAL"
        assert result.confidence_score == 0.0
        assert len(result.warnings) > 0

    def test_ssp_variance_calculation(self, ssp_regressor, sample_training_data):
        """Test SSP variance calculation."""
        import asyncio

        ssp_result = asyncio.run(ssp_regressor.estimate_ssp(
            "SAAS-001",
            sample_training_data,
        ))

        # Test within range
        variance_result = asyncio.run(ssp_regressor.calculate_ssp_variance(
            Decimal("1000"),
            ssp_result,
        ))

        assert variance_result["within_range"] == True
        assert variance_result["status"] == "WITHIN_RANGE"

        # Test outside range
        variance_result = asyncio.run(ssp_regressor.calculate_ssp_variance(
            Decimal("2000"),
            ssp_result,
        ))

        assert variance_result["within_range"] == False
        assert variance_result["status"] == "ABOVE_RANGE"

    def test_ssp_trend_analysis(self, ssp_regressor, sample_training_data):
        """Test SSP trend analysis."""
        import asyncio

        trend_result = asyncio.run(ssp_regressor.get_ssp_trend(
            "SAAS-001",
            sample_training_data,
            periods=12,
        ))

        assert "monthly_averages" in trend_result
        assert "trend" in trend_result
        assert trend_result["product_code"] == "SAAS-001"

    @pytest.mark.skipif(
        not pytest.importorskip("sklearn", reason="scikit-learn not installed"),
        reason="Requires scikit-learn"
    )
    def test_ml_estimate(self, sample_training_data):
        """Test ML-based SSP estimation."""
        regressor = SSPRegressor(use_ml=True)

        import asyncio

        # Train model
        train_result = asyncio.run(regressor.train_model(sample_training_data))

        if train_result["trained"]:
            result = asyncio.run(regressor.estimate_ssp(
                "SAAS-001",
                sample_training_data,
            ))

            assert result.method == "MACHINE_LEARNING"


class TestAnomalyDetector:
    """Tests for Anomaly Detection."""

    @pytest.fixture
    def detector(self):
        """Create anomaly detector instance."""
        return AnomalyDetector(sensitivity="MEDIUM")

    @pytest.fixture
    def sample_contract(self):
        """Sample contract for anomaly testing."""
        return {
            "id": "test-contract-001",
            "total_value": 150000.00,  # High value
            "discount_percent": 35.0,  # High discount
            "start_date": date.today(),
            "end_date": date.today() + timedelta(days=1825),  # 5 years
        }

    @pytest.fixture
    def historical_contracts(self):
        """Historical contracts for comparison."""
        contracts = []
        for i in range(20):
            contracts.append({
                "id": f"contract-{i}",
                "total_value": 50000.00 + (i * 1000),  # $50k - $70k range
                "discount_percent": 5.0 + (i * 0.5),  # 5% - 15% range
                "start_date": date.today() - timedelta(days=i * 30),
                "end_date": date.today() + timedelta(days=365 - i * 30),
            })
        return contracts

    @pytest.mark.asyncio
    async def test_detect_value_anomaly(self, detector, sample_contract, historical_contracts):
        """Test detection of value anomaly."""
        anomalies = await detector.detect_contract_anomalies(
            sample_contract,
            historical_contracts,
        )

        # Should detect value anomaly (150k vs 50-70k average)
        value_anomalies = [a for a in anomalies if a.anomaly_type == "CONTRACT_VALUE"]
        assert len(value_anomalies) > 0

    @pytest.mark.asyncio
    async def test_detect_discount_anomaly(self, detector, sample_contract, historical_contracts):
        """Test detection of discount anomaly."""
        anomalies = await detector.detect_contract_anomalies(
            sample_contract,
            historical_contracts,
        )

        # Should detect discount anomaly (35% vs 5-15% average)
        discount_anomalies = [a for a in anomalies if a.anomaly_type == "DISCOUNT"]
        assert len(discount_anomalies) > 0

    @pytest.mark.asyncio
    async def test_detect_term_anomaly(self, detector, sample_contract, historical_contracts):
        """Test detection of term anomaly."""
        anomalies = await detector.detect_contract_anomalies(
            sample_contract,
            historical_contracts,
        )

        # Should detect term anomaly (5 years vs 1 year average)
        term_anomalies = [a for a in anomalies if a.anomaly_type == "CONTRACT_TERM"]
        assert len(term_anomalies) > 0

    @pytest.mark.asyncio
    async def test_sensitivity_levels(self, sample_contract, historical_contracts):
        """Test different sensitivity levels."""
        # Low sensitivity - fewer anomalies detected
        low_detector = AnomalyDetector(sensitivity="LOW")
        low_anomalies = await low_detector.detect_contract_anomalies(
            sample_contract,
            historical_contracts,
        )

        # High sensitivity - more anomalies detected
        high_detector = AnomalyDetector(sensitivity="HIGH")
        high_anomalies = await high_detector.detect_contract_anomalies(
            sample_contract,
            historical_contracts,
        )

        # High sensitivity should detect same or more anomalies
        assert len(high_anomalies) >= len(low_anomalies)

    @pytest.mark.asyncio
    async def test_period_anomaly_detection(self, detector):
        """Test period-level anomaly detection."""
        historical_periods = []
        for i in range(12):
            historical_periods.append({
                "period_name": f"2023-{i+1:02d}",
                "revenue": 100000.00 + (i * 1000),
            })

        current_period = {
            "period_name": "2024-01",
            "revenue": 200000.00,  # Significantly higher
        }

        anomalies = await detector.detect_period_anomalies(
            current_period,
            historical_periods,
        )

        assert len(anomalies) > 0
        assert anomalies[0].anomaly_type == "PERIOD_REVENUE"


class TestDealPreviewEngine:
    """Tests for Deal Preview Engine."""

    @pytest.fixture
    def preview_engine(self):
        """Create deal preview engine instance."""
        return DealPreviewEngine()

    @pytest.fixture
    def sample_deal(self):
        """Sample deal for preview."""
        return {
            "deal_id": "DEAL-001",
            "total_value": 120000.00,
            "start_date": date.today().isoformat(),
            "end_date": (date.today() + timedelta(days=365)).isoformat(),
            "lines": [
                {
                    "id": "line-1",
                    "product_code": "SAAS-001",
                    "product_name": "SaaS Platform",
                    "total_amount": 100000.00,
                    "product_type": "SUBSCRIPTION",
                },
                {
                    "id": "line-2",
                    "product_code": "IMPL-001",
                    "product_name": "Implementation",
                    "total_amount": 20000.00,
                    "product_type": "SERVICE",
                },
            ],
        }

    @pytest.mark.asyncio
    async def test_preview_deal(self, preview_engine, sample_deal):
        """Test deal preview generation."""
        result = await preview_engine.preview_deal(sample_deal)

        assert result is not None
        assert isinstance(result, DealPreviewResult)
        assert result.total_contract_value == Decimal("120000.00")
        assert len(result.projections) > 0

    @pytest.mark.asyncio
    async def test_straight_line_projections(self, preview_engine, sample_deal):
        """Test straight-line revenue projections."""
        result = await preview_engine.preview_deal(sample_deal)

        # Should have monthly projections
        assert len(result.projections) == 12

        # Each month should recognize roughly equal amounts
        monthly_amounts = [float(p.recognized_revenue) for p in result.projections]
        avg_amount = sum(monthly_amounts) / len(monthly_amounts)

        # Monthly amounts should be within 10% of average
        for amount in monthly_amounts:
            assert abs(amount - avg_amount) / avg_amount < 0.10

    @pytest.mark.asyncio
    async def test_deferral_calculation(self, preview_engine, sample_deal):
        """Test deferred revenue calculation."""
        result = await preview_engine.preview_deal(sample_deal)

        assert "total_deferred" in result.deferrals
        assert result.deferrals["total_deferred"] >= 0

    @pytest.mark.asyncio
    async def test_compliance_notes(self, preview_engine, sample_deal):
        """Test compliance notes generation."""
        # Deal with high discount
        sample_deal["list_price"] = 150000.00
        sample_deal["has_variable_consideration"] = True

        result = await preview_engine.preview_deal(sample_deal)

        assert len(result.compliance_notes) > 0

    @pytest.mark.asyncio
    async def test_warning_generation(self, preview_engine, sample_deal):
        """Test warning generation."""
        # Long term deal
        sample_deal["end_date"] = (date.today() + timedelta(days=3650)).isoformat()  # 10 years

        result = await preview_engine.preview_deal(sample_deal)

        assert len(result.warnings) > 0

    @pytest.mark.asyncio
    async def test_compare_scenarios(self, preview_engine, sample_deal):
        """Test scenario comparison."""
        alternative_deal = sample_deal.copy()
        alternative_deal["total_value"] = 100000.00

        comparison = await preview_engine.compare_scenarios(
            sample_deal,
            [alternative_deal],
        )

        assert "base" in comparison
        assert "total_value_comparison" in comparison
        assert "recognition_timing" in comparison
        assert "deferred_comparison" in comparison

    @pytest.mark.asyncio
    async def test_ssp_variance_detection(self, preview_engine, sample_deal):
        """Test SSP variance detection in preview."""
        # SSP estimates significantly different from contract price
        ssp_estimates = {
            "line-1": Decimal("80000.00"),  # Contract has 100000 for this line
            "line-2": Decimal("15000.00"),  # Contract has 20000 for this line
        }

        result = await preview_engine.preview_deal(sample_deal, ssp_estimates=ssp_estimates)

        # Should have warnings about SSP variance
        assert len(result.warnings) > 0 or len(result.compliance_notes) > 0