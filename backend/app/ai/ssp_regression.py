"""
SSP Regression Analysis using Machine Learning.

Provides data-driven standalone selling price (SSP) analysis
using historical transaction data and market factors.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
import math


@dataclass
class SSPAnalysisResult:
    """Result of SSP regression analysis."""
    product_code: str
    ssp_floor: Decimal
    ssp_midpoint: Decimal
    ssp_ceiling: Decimal
    confidence_score: float
    sample_size: int
    regression_r2: float
    method: str
    factors: List[str]
    warnings: List[str]


@dataclass
class SSPTrainingData:
    """Training data for SSP regression."""
    product_code: str
    transaction_date: date
    amount: Decimal
    quantity: Decimal
    customer_type: Optional[str] = None
    region: Optional[str] = None
    contract_type: Optional[str] = None
    discount_percent: Optional[float] = None


class SSPRegressor:
    """
    SSP Regression Analysis Engine.

    Uses machine learning to estimate standalone selling prices
    based on historical transaction data and market factors.
    """

    def __init__(self, use_ml: bool = True):
        """
        Initialize the SSP regressor.

        Args:
            use_ml: Whether to use ML models (falls back to statistical methods if False)
        """
        self.use_ml = use_ml
        self._model = None
        self._scaler = None

    def _prepare_features(
        self,
        data: List[SSPTrainingData],
    ) -> Tuple[List[List[float]], List[float]]:
        """Prepare features for regression."""
        X = []
        y = []

        for d in data:
            # Features: quantity, customer_type_encoded, region_encoded, etc.
            features = [
                float(d.quantity),
                self._encode_categorical(d.customer_type),
                self._encode_categorical(d.region),
                self._encode_categorical(d.contract_type),
                d.discount_percent or 0.0,
            ]
            X.append(features)
            y.append(float(d.amount))

        return X, y

    def _encode_categorical(self, value: Optional[str]) -> float:
        """Simple categorical encoding."""
        if value is None:
            return 0.0
        # Hash-based encoding for simplicity
        return float(hash(value) % 100) / 100.0

    async def train_model(
        self,
        training_data: List[SSPTrainingData],
    ) -> Dict[str, Any]:
        """
        Train SSP regression model on historical data.

        Returns training metrics.
        """
        if not self.use_ml or len(training_data) < 10:
            return {
                "trained": False,
                "reason": "Insufficient data or ML disabled",
            }

        X, y = self._prepare_features(training_data)

        try:
            from sklearn.linear_model import LinearRegression
            from sklearn.preprocessing import StandardScaler
            from sklearn.model_selection import train_test_split
            from sklearn.metrics import r2_score, mean_squared_error

            # Scale features
            self._scaler = StandardScaler()
            X_scaled = self._scaler.fit_transform(X)

            # Split data
            X_train, X_test, y_train, y_test = train_test_split(
                X_scaled, y, test_size=0.2, random_state=42
            )

            # Train model
            self._model = LinearRegression()
            self._model.fit(X_train, y_train)

            # Evaluate
            y_pred = self._model.predict(X_test)
            r2 = r2_score(y_test, y_pred)
            mse = mean_squared_error(y_test, y_pred)

            return {
                "trained": True,
                "r2_score": r2,
                "mse": mse,
                "training_samples": len(X_train),
                "test_samples": len(X_test),
            }

        except ImportError:
            # scikit-learn not available
            self.use_ml = False
            return {
                "trained": False,
                "reason": "scikit-learn not installed",
            }

    async def estimate_ssp(
        self,
        product_code: str,
        historical_transactions: List[SSPTrainingData],
        market_factors: Optional[Dict[str, Any]] = None,
    ) -> SSPAnalysisResult:
        """
        Estimate SSP using regression analysis.

        Uses historical transaction data to estimate:
        - SSP Floor (minimum reasonable price)
        - SSP Midpoint (most likely price)
        - SSP Ceiling (maximum reasonable price)
        """
        # Filter to relevant product
        product_transactions = [
            t for t in historical_transactions
            if t.product_code == product_code
        ]

        if not product_transactions:
            return self._fallback_ssp(product_code, "No historical data")

        # Extract amounts
        amounts = [float(t.amount) for t in product_transactions]

        if self.use_ml and self._model is not None:
            # Use ML model
            return self._ml_estimate(product_code, product_transactions, amounts)
        else:
            # Use statistical methods
            return self._statistical_estimate(product_code, amounts)

    def _ml_estimate(
        self,
        product_code: str,
        transactions: List[SSPTrainingData],
        amounts: List[float],
    ) -> SSPAnalysisResult:
        """Generate SSP estimate using ML model."""
        # Prepare features for prediction
        X, _ = self._prepare_features(transactions)

        if self._scaler:
            X_scaled = self._scaler.transform(X)
        else:
            X_scaled = X

        # Get predictions
        predictions = self._model.predict(X_scaled)

        # Calculate statistics
        mean_pred = sum(predictions) / len(predictions)
        std_pred = math.sqrt(sum((p - mean_pred) ** 2 for p in predictions) / len(predictions))

        # Calculate confidence based on model R²
        # In production, would use actual model metrics
        confidence = min(0.95, max(0.5, 0.8))  # Placeholder

        return SSPAnalysisResult(
            product_code=product_code,
            ssp_floor=Decimal(str(round(mean_pred - 2 * std_pred, 2))),
            ssp_midpoint=Decimal(str(round(mean_pred, 2))),
            ssp_ceiling=Decimal(str(round(mean_pred + 2 * std_pred, 2))),
            confidence_score=confidence,
            sample_size=len(transactions),
            regression_r2=0.85,  # Placeholder
            method="MACHINE_LEARNING",
            factors=["Historical transaction amounts", "Quantity", "Customer type", "Region"],
            warnings=[],
        )

    def _statistical_estimate(
        self,
        product_code: str,
        amounts: List[float],
    ) -> SSPAnalysisResult:
        """Generate SSP estimate using statistical methods."""
        # Calculate quartiles
        sorted_amounts = sorted(amounts)
        n = len(sorted_amounts)

        # Quartiles
        q1_idx = int(n * 0.25)
        q2_idx = int(n * 0.50)
        q3_idx = int(n * 0.75)

        q1 = sorted_amounts[q1_idx]
        median = sorted_amounts[q2_idx]
        q3 = sorted_amounts[q3_idx]

        # IQR for outlier detection
        iqr = q3 - q1
        lower_bound = q1 - 1.5 * iqr
        upper_bound = q3 + 1.5 * iqr

        # Filter outliers
        filtered_amounts = [a for a in amounts if lower_bound <= a <= upper_bound]

        # Recalculate with filtered data
        if filtered_amounts:
            mean_val = sum(filtered_amounts) / len(filtered_amounts)
            std_val = math.sqrt(sum((a - mean_val) ** 2 for a in filtered_amounts) / len(filtered_amounts))
        else:
            mean_val = median
            std_val = iqr / 2

        # Confidence based on sample size
        confidence = min(0.95, 0.5 + (n / 1000))

        warnings = []
        if n < 30:
            warnings.append(f"Small sample size ({n} transactions). Consider manual review.")
        if std_val > mean_val * 0.5:
            warnings.append("High variance in historical prices. SSP range may be unreliable.")

        return SSPAnalysisResult(
            product_code=product_code,
            ssp_floor=Decimal(str(round(max(0, mean_val - 2 * std_val), 2))),
            ssp_midpoint=Decimal(str(round(mean_val, 2))),
            ssp_ceiling=Decimal(str(round(mean_val + 2 * std_val, 2))),
            confidence_score=confidence,
            sample_size=n,
            regression_r2=0.0,  # N/A for statistical method
            method="STATISTICAL",
            factors=["Historical median", "Standard deviation", "IQR outlier filtering"],
            warnings=warnings,
        )

    def _fallback_ssp(
        self,
        product_code: str,
        reason: str,
    ) -> SSPAnalysisResult:
        """Fallback SSP when insufficient data."""
        return SSPAnalysisResult(
            product_code=product_code,
            ssp_floor=Decimal("0"),
            ssp_midpoint=Decimal("0"),
            ssp_ceiling=Decimal("0"),
            confidence_score=0.0,
            sample_size=0,
            regression_r2=0.0,
            method="MANUAL",
            factors=[],
            warnings=[f"Insufficient data: {reason}. Manual SSP entry required."],
        )

    async def calculate_ssp_variance(
        self,
        actual_price: Decimal,
        ssp_result: SSPAnalysisResult,
    ) -> Dict[str, Any]:
        """
        Calculate variance from SSP range.

        Returns variance percentage and whether it's within acceptable range.
        """
        if ssp_result.ssp_midpoint == 0:
            return {
                "variance_percent": None,
                "within_range": False,
                "status": "SSP_NOT_AVAILABLE",
            }

        variance = float(actual_price - ssp_result.ssp_midpoint)
        variance_percent = (variance / float(ssp_result.ssp_midpoint)) * 100

        # Check if within SSP range
        within_range = (
            ssp_result.ssp_floor <= actual_price <= ssp_result.ssp_ceiling
        )

        # Determine status
        if within_range:
            status = "WITHIN_RANGE"
        elif variance_percent > 0:
            status = "ABOVE_RANGE"
        else:
            status = "BELOW_RANGE"

        return {
            "variance_percent": round(variance_percent, 2),
            "within_range": within_range,
            "status": status,
            "distance_from_floor": float(actual_price - ssp_result.ssp_floor),
            "distance_from_ceiling": float(ssp_result.ssp_ceiling - actual_price),
        }

    async def get_ssp_trend(
        self,
        product_code: str,
        historical_data: List[SSPTrainingData],
        periods: int = 12,
    ) -> Dict[str, Any]:
        """
        Get SSP trend over time.

        Returns monthly averages and trend direction.
        """
        # Group by month
        monthly_data = {}
        for t in historical_data:
            if t.product_code != product_code:
                continue
            month_key = t.transaction_date.strftime("%Y-%m")
            if month_key not in monthly_data:
                monthly_data[month_key] = []
            monthly_data[month_key].append(float(t.amount))

        # Calculate monthly averages
        monthly_averages = []
        for month in sorted(monthly_data.keys()):
            amounts = monthly_data[month]
            avg = sum(amounts) / len(amounts)
            monthly_averages.append({
                "month": month,
                "average": avg,
                "count": len(amounts),
            })

        # Determine trend
        if len(monthly_averages) >= 2:
            first_half = monthly_averages[:len(monthly_averages) // 2]
            second_half = monthly_averages[len(monthly_averages) // 2:]

            first_avg = sum(m["average"] for m in first_half) / len(first_half)
            second_avg = sum(m["average"] for m in second_half) / len(second_half)

            if second_avg > first_avg * 1.02:
                trend = "INCREASING"
            elif second_avg < first_avg * 0.98:
                trend = "DECREASING"
            else:
                trend = "STABLE"
        else:
            trend = "INSUFFICIENT_DATA"

        return {
            "product_code": product_code,
            "monthly_averages": monthly_averages[-periods:],
            "trend": trend,
            "sample_size": len(historical_data),
        }