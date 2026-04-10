"""
Revenue Anomaly Detection.

Detects unusual patterns in revenue data that may indicate:
- Data quality issues
- Accounting errors
- Fraud indicators
- Business anomalies
"""

from dataclasses import dataclass
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any, Dict, List, Optional, Tuple
import math


@dataclass
class Anomaly:
    """Detected anomaly."""
    anomaly_id: str
    anomaly_type: str
    severity: str  # LOW, MEDIUM, HIGH, CRITICAL
    entity_type: str  # CONTRACT, POB, LINE, PERIOD
    entity_id: str
    description: str
    detected_value: Decimal
    expected_value: Decimal
    variance_percent: float
    detection_date: date
    recommendations: List[str]
    metadata: Dict[str, Any]


@dataclass
class AnomalyReport:
    """Report of detected anomalies."""
    report_date: date
    total_anomalies: int
    by_severity: Dict[str, int]
    by_type: Dict[str, int]
    anomalies: List[Anomaly]


class AnomalyDetector:
    """
    Revenue Anomaly Detection Engine.

    Uses statistical methods and pattern analysis to identify
    unusual revenue patterns.
    """

    def __init__(self, sensitivity: str = "MEDIUM"):
        """
        Initialize the anomaly detector.

        Args:
            sensitivity: Detection sensitivity (LOW, MEDIUM, HIGH)
        """
        self.sensitivity = sensitivity
        self.thresholds = {
            "LOW": {"z_score": 3.0, "iqr_multiplier": 2.0},
            "MEDIUM": {"z_score": 2.5, "iqr_multiplier": 1.5},
            "HIGH": {"z_score": 2.0, "iqr_multiplier": 1.0},
        }

    async def detect_contract_anomalies(
        self,
        contract_data: Dict[str, Any],
        historical_contracts: List[Dict[str, Any]],
    ) -> List[Anomaly]:
        """
        Detect anomalies in a revenue contract.

        Checks for:
        - Unusual contract values
        - Abnormal discount levels
        - Suspicious patterns
        - Missing data
        """
        anomalies = []

        # Check contract value anomaly
        value_anomaly = await self._check_value_anomaly(
            contract_data,
            historical_contracts,
        )
        if value_anomaly:
            anomalies.append(value_anomaly)

        # Check discount anomaly
        discount_anomaly = await self._check_discount_anomaly(
            contract_data,
            historical_contracts,
        )
        if discount_anomaly:
            anomalies.append(discount_anomaly)

        # Check term anomaly
        term_anomaly = await self._check_term_anomaly(
            contract_data,
            historical_contracts,
        )
        if term_anomaly:
            anomalies.append(term_anomaly)

        # Check SSP variance anomaly
        ssp_anomaly = await self._check_ssp_variance_anomaly(contract_data)
        if ssp_anomaly:
            anomalies.append(ssp_anomaly)

        return anomalies

    async def _check_value_anomaly(
        self,
        contract: Dict[str, Any],
        historical: List[Dict[str, Any]],
    ) -> Optional[Anomaly]:
        """Check for unusual contract value."""
        if len(historical) < 5:
            return None

        # Calculate historical statistics
        values = [float(c.get("total_value", 0)) for c in historical]
        mean_val = sum(values) / len(values)
        std_val = math.sqrt(sum((v - mean_val) ** 2 for v in values) / len(values))

        if std_val == 0:
            return None

        # Calculate z-score
        current_value = float(contract.get("total_value", 0))
        z_score = abs(current_value - mean_val) / std_val

        threshold = self.thresholds[self.sensitivity]["z_score"]

        if z_score > threshold:
            variance_percent = ((current_value - mean_val) / mean_val) * 100 if mean_val != 0 else 0

            severity = self._get_severity_from_zscore(z_score)

            return Anomaly(
                anomaly_id=f"VAL-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                anomaly_type="CONTRACT_VALUE",
                severity=severity,
                entity_type="CONTRACT",
                entity_id=contract.get("id", ""),
                description=f"Contract value {current_value:.2f} significantly differs from historical average {mean_val:.2f}",
                detected_value=Decimal(str(current_value)),
                expected_value=Decimal(str(round(mean_val, 2))),
                variance_percent=round(variance_percent, 2),
                detection_date=date.today(),
                recommendations=[
                    "Review contract pricing",
                    "Verify customer discount approval",
                    "Check for data entry errors",
                ],
                metadata={
                    "z_score": z_score,
                    "mean": mean_val,
                    "std_dev": std_val,
                },
            )

        return None

    async def _check_discount_anomaly(
        self,
        contract: Dict[str, Any],
        historical: List[Dict[str, Any]],
    ) -> Optional[Anomaly]:
        """Check for unusual discount levels."""
        # Extract discount information
        current_discount = contract.get("discount_percent", 0)
        if current_discount == 0:
            # Calculate implicit discount if not provided
            list_price = float(contract.get("list_price", 0))
            contract_value = float(contract.get("total_value", 0))
            if list_price > 0:
                current_discount = ((list_price - contract_value) / list_price) * 100

        if not historical:
            return None

        # Calculate historical discount statistics
        historical_discounts = []
        for c in historical:
            discount = c.get("discount_percent", 0)
            if discount == 0:
                list_price = float(c.get("list_price", 0))
                value = float(c.get("total_value", 0))
                if list_price > 0:
                    discount = ((list_price - value) / list_price) * 100
            if discount > 0:
                historical_discounts.append(discount)

        if len(historical_discounts) < 5:
            return None

        mean_discount = sum(historical_discounts) / len(historical_discounts)
        std_discount = math.sqrt(
            sum((d - mean_discount) ** 2 for d in historical_discounts) / len(historical_discounts)
        )

        if std_discount == 0:
            return None

        z_score = abs(current_discount - mean_discount) / std_discount
        threshold = self.thresholds[self.sensitivity]["z_score"]

        if z_score > threshold and current_discount > mean_discount:
            variance_percent = ((current_discount - mean_discount) / mean_discount) * 100 if mean_discount != 0 else 0

            severity = self._get_severity_from_zscore(z_score)

            return Anomaly(
                anomaly_id=f"DISC-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                anomaly_type="DISCOUNT",
                severity=severity,
                entity_type="CONTRACT",
                entity_id=contract.get("id", ""),
                description=f"Discount {current_discount:.1f}% significantly exceeds average {mean_discount:.1f}%",
                detected_value=Decimal(str(round(current_discount, 2))),
                expected_value=Decimal(str(round(mean_discount, 2))),
                variance_percent=round(variance_percent, 2),
                detection_date=date.today(),
                recommendations=[
                    "Verify discount approval documentation",
                    "Check customer tier for discount eligibility",
                    "Review sales authorization limits",
                ],
                metadata={
                    "z_score": z_score,
                    "discount_type": "PERCENTAGE",
                },
            )

        return None

    async def _check_term_anomaly(
        self,
        contract: Dict[str, Any],
        historical: List[Dict[str, Any]],
    ) -> Optional[Anomaly]:
        """Check for unusual contract terms."""
        # Calculate term length
        start_date = contract.get("start_date")
        end_date = contract.get("end_date")

        if not start_date or not end_date:
            return None

        if isinstance(start_date, str):
            start_date = date.fromisoformat(start_date)
        if isinstance(end_date, str):
            end_date = date.fromisoformat(end_date)

        current_term = (end_date - start_date).days

        if len(historical) < 5:
            return None

        # Calculate historical term statistics
        historical_terms = []
        for c in historical:
            c_start = c.get("start_date")
            c_end = c.get("end_date")
            if c_start and c_end:
                if isinstance(c_start, str):
                    c_start = date.fromisoformat(c_start)
                if isinstance(c_end, str):
                    c_end = date.fromisoformat(c_end)
                historical_terms.append((c_end - c_start).days)

        if len(historical_terms) < 5:
            return None

        mean_term = sum(historical_terms) / len(historical_terms)
        std_term = math.sqrt(
            sum((t - mean_term) ** 2 for t in historical_terms) / len(historical_terms)
        )

        if std_term == 0:
            return None

        z_score = abs(current_term - mean_term) / std_term
        threshold = self.thresholds[self.sensitivity]["z_score"]

        if z_score > threshold:
            variance_percent = ((current_term - mean_term) / mean_term) * 100 if mean_term != 0 else 0

            severity = self._get_severity_from_zscore(z_score)

            return Anomaly(
                anomaly_id=f"TERM-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                anomaly_type="CONTRACT_TERM",
                severity=severity,
                entity_type="CONTRACT",
                entity_id=contract.get("id", ""),
                description=f"Contract term {current_term} days differs from average {mean_term:.0f} days",
                detected_value=Decimal(str(current_term)),
                expected_value=Decimal(str(round(mean_term))),
                variance_percent=round(variance_percent, 2),
                detection_date=date.today(),
                recommendations=[
                    "Verify contract term accuracy",
                    "Check renewal terms alignment",
                    "Review revenue impact of extended terms",
                ],
                metadata={
                    "z_score": z_score,
                    "term_type": "DAYS",
                },
            )

        return None

    async def _check_ssp_variance_anomaly(
        self,
        contract: Dict[str, Any],
    ) -> Optional[Anomaly]:
        """Check for SSP variance issues."""
        # Get contract lines and their SSP variances
        lines = contract.get("lines", [])

        for line in lines:
            ssp_variance = line.get("ssp_variance_percent", 0)
            if abs(ssp_variance) > 20:  # More than 20% variance
                severity = "HIGH" if abs(ssp_variance) > 30 else "MEDIUM"

                return Anomaly(
                    anomaly_id=f"SSP-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                    anomaly_type="SSP_VARIANCE",
                    severity=severity,
                    entity_type="LINE",
                    entity_id=line.get("id", ""),
                    description=f"SSP variance of {ssp_variance:.1f}% exceeds threshold",
                    detected_value=Decimal(str(ssp_variance)),
                    expected_value=Decimal("0"),
                    variance_percent=round(ssp_variance, 2),
                    detection_date=date.today(),
                    recommendations=[
                        "Review SSP determination method",
                        "Verify price vs. standalone selling price",
                        "Document price concession rationale",
                    ],
                    metadata={
                        "product_code": line.get("product_code"),
                        "line_price": line.get("total_amount"),
                        "ssp_amount": line.get("ssp_amount"),
                    },
                )

        return None

    def _get_severity_from_zscore(self, z_score: float) -> str:
        """Determine severity from z-score."""
        if z_score > 3.0:
            return "CRITICAL"
        elif z_score > 2.5:
            return "HIGH"
        elif z_score > 2.0:
            return "MEDIUM"
        else:
            return "LOW"

    async def detect_period_anomalies(
        self,
        period_data: Dict[str, Any],
        historical_periods: List[Dict[str, Any]],
    ) -> List[Anomaly]:
        """
        Detect anomalies in period revenue.

        Checks for:
        - Unusual revenue amounts
        - Abnormal trends
        - Unexpected variances
        """
        anomalies = []

        if len(historical_periods) < 3:
            return anomalies

        # Revenue variance
        current_revenue = float(period_data.get("revenue", 0))
        historical_revenues = [float(p.get("revenue", 0)) for p in historical_periods]

        mean_revenue = sum(historical_revenues) / len(historical_revenues)
        std_revenue = math.sqrt(
            sum((r - mean_revenue) ** 2 for r in historical_revenues) / len(historical_revenues)
        )

        if std_revenue > 0:
            z_score = abs(current_revenue - mean_revenue) / std_revenue
            threshold = self.thresholds[self.sensitivity]["z_score"]

            if z_score > threshold:
                variance_percent = ((current_revenue - mean_revenue) / mean_revenue) * 100

                anomalies.append(Anomaly(
                    anomaly_id=f"REV-{datetime.utcnow().strftime('%Y%m%d%H%M%S')}",
                    anomaly_type="PERIOD_REVENUE",
                    severity=self._get_severity_from_zscore(z_score),
                    entity_type="PERIOD",
                    entity_id=period_data.get("period_name", ""),
                    description=f"Period revenue {current_revenue:.2f} differs from average {mean_revenue:.2f}",
                    detected_value=Decimal(str(current_revenue)),
                    expected_value=Decimal(str(round(mean_revenue, 2))),
                    variance_percent=round(variance_percent, 2),
                    detection_date=date.today(),
                    recommendations=["Review period close entries", "Check for missing contracts"],
                    metadata={"z_score": z_score},
                ))

        return anomalies

    async def generate_anomaly_report(
        self,
        contracts: List[Dict[str, Any]],
        historical_contracts: List[Dict[str, Any]],
    ) -> AnomalyReport:
        """Generate comprehensive anomaly report."""
        all_anomalies = []

        for contract in contracts:
            anomalies = await self.detect_contract_anomalies(
                contract,
                historical_contracts,
            )
            all_anomalies.extend(anomalies)

        # Aggregate statistics
        by_severity = {"LOW": 0, "MEDIUM": 0, "HIGH": 0, "CRITICAL": 0}
        by_type = {}

        for anomaly in all_anomalies:
            by_severity[anomaly.severity] = by_severity.get(anomaly.severity, 0) + 1
            by_type[anomaly.anomaly_type] = by_type.get(anomaly.anomaly_type, 0) + 1

        return AnomalyReport(
            report_date=date.today(),
            total_anomalies=len(all_anomalies),
            by_severity=by_severity,
            by_type=by_type,
            anomalies=all_anomalies,
        )