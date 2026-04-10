"""
Deal Preview Engine.

Simulates revenue recognition for proposed deals to provide
pre-close visibility into revenue impact.
"""

from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID


@dataclass
class RevenueProjection:
    """Revenue projection for a period."""
    period_name: str
    period_start: date
    period_end: date
    new_revenue: Decimal
    recognized_revenue: Decimal
    deferred_balance: Decimal
    cumulative_recognized: Decimal


@dataclass
class DealPreviewResult:
    """Result of deal preview simulation."""
    deal_id: str
    total_contract_value: Decimal
    total_revenue_to_recognize: Decimal
    recognition_method: str
    estimated_duration_months: int
    projections: List[RevenueProjection]
    deferrals: Dict[str, Decimal]
    compliance_notes: List[str]
    warnings: List[str]
    alternative_scenarios: List[Dict[str, Any]]


class DealPreviewEngine:
    """
    Pre-close deal simulation engine.

    Provides revenue impact preview before contract is signed.
    """

    def __init__(self):
        """Initialize the deal preview engine."""
        pass

    async def preview_deal(
        self,
        deal_data: Dict[str, Any],
        ssp_estimates: Optional[Dict[str, Decimal]] = None,
        recognition_rules: Optional[Dict[str, Any]] = None,
    ) -> DealPreviewResult:
        """
        Preview revenue recognition for a proposed deal.

        Args:
            deal_data: Proposed deal information
            ssp_estimates: Optional SSP estimates for allocation
            recognition_rules: Optional recognition rules override

        Returns:
            Simulated revenue recognition results
        """
        # Extract deal information
        lines = deal_data.get("lines", [])
        contract_start = self._parse_date(deal_data.get("start_date", date.today()))
        contract_end = self._parse_date(deal_data.get("end_date", contract_start))
        total_value = Decimal(str(deal_data.get("total_value", 0)))

        # Calculate contract duration
        duration_days = (contract_end - contract_start).days
        duration_months = max(1, duration_days // 30)

        # Determine recognition method for each line
        recognition_methods = self._determine_recognition_methods(lines, recognition_rules)

        # Get SSP estimates
        ssp_values = ssp_estimates or self._estimate_ssp_values(lines)

        # Allocate transaction price
        allocations = self._allocate_transaction_price(lines, ssp_values, total_value)

        # Generate revenue projections
        projections = self._generate_projections(
            allocations,
            recognition_methods,
            contract_start,
            contract_end,
        )

        # Calculate deferrals
        deferrals = self._calculate_deferrals(projections)

        # Generate compliance notes
        compliance_notes = self._generate_compliance_notes(
            deal_data,
            allocations,
            ssp_values,
        )

        # Generate warnings
        warnings = self._generate_warnings(
            deal_data,
            allocations,
            ssp_values,
            duration_months,
        )

        # Generate alternative scenarios
        alternatives = self._generate_alternatives(deal_data, ssp_values)

        # Determine primary recognition method
        primary_method = self._get_primary_recognition_method(recognition_methods)

        return DealPreviewResult(
            deal_id=deal_data.get("deal_id", "PREVIEW"),
            total_contract_value=total_value,
            total_revenue_to_recognize=sum(p.recognized_revenue for p in projections),
            recognition_method=primary_method,
            estimated_duration_months=duration_months,
            projections=projections,
            deferrals=deferrals,
            compliance_notes=compliance_notes,
            warnings=warnings,
            alternative_scenarios=alternatives,
        )

    async def compare_scenarios(
        self,
        base_scenario: Dict[str, Any],
        alternative_scenarios: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Compare multiple deal scenarios.

        Returns side-by-side comparison of revenue impact.
        """
        results = {}

        # Preview base scenario
        base_result = await self.preview_deal(base_scenario)
        results["base"] = base_result

        # Preview alternatives
        for i, alt in enumerate(alternative_scenarios):
            alt_result = await self.preview_deal(alt)
            results[f"alternative_{i + 1}"] = alt_result

        # Generate comparison
        comparison = {
            "total_value_comparison": {
                "base": float(base_result.total_contract_value),
                "alternatives": [
                    float(results[f"alternative_{i + 1}"].total_contract_value)
                    for i in range(len(alternative_scenarios))
                ],
            },
            "recognition_timing": {
                "base": {
                    "first_period": float(base_result.projections[0].recognized_revenue) if base_result.projections else 0,
                    "total_periods": len(base_result.projections),
                },
                "alternatives": [
                    {
                        "first_period": float(results[f"alternative_{i + 1}"].projections[0].recognized_revenue) if results[f"alternative_{i + 1}"].projections else 0,
                        "total_periods": len(results[f"alternative_{i + 1}"].projections),
                    }
                    for i in range(len(alternative_scenarios))
                ],
            },
            "deferred_comparison": {
                "base": {k: float(v) for k, v in base_result.deferrals.items()},
                "alternatives": [
                    {k: float(v) for k, v in results[f"alternative_{i + 1}"].deferrals.items()}
                    for i in range(len(alternative_scenarios))
                ],
            },
        }

        return comparison

    def _parse_date(self, date_value: Any) -> date:
        """Parse date from various formats."""
        if isinstance(date_value, date):
            return date_value
        if isinstance(date_value, str):
            return date.fromisoformat(date_value)
        return date.today()

    def _determine_recognition_methods(
        self,
        lines: List[Dict[str, Any]],
        rules: Optional[Dict[str, Any]],
    ) -> Dict[str, str]:
        """Determine recognition method for each line."""
        methods = {}

        for line in lines:
            line_id = line.get("id", line.get("product_code", "unknown"))
            product_type = line.get("product_type", line.get("line_type", "PRODUCT"))

            # Determine based on product type
            if product_type in ("SUBSCRIPTION", "SAAS", "SERVICE"):
                methods[line_id] = rules.get("subscription_method", "STRAIGHT_LINE") if rules else "STRAIGHT_LINE"
            elif product_type in ("LICENSE", "PERPETUAL"):
                methods[line_id] = rules.get("license_method", "POINT_IN_TIME") if rules else "POINT_IN_TIME"
            elif product_type in ("IMPLEMENTATION", "SETUP"):
                methods[line_id] = rules.get("implementation_method", "MILESTONE") if rules else "MILESTONE"
            elif product_type in ("USAGE", "CONSUMABLE"):
                methods[line_id] = rules.get("usage_method", "USAGE_BASED") if rules else "USAGE_BASED"
            else:
                methods[line_id] = "STRAIGHT_LINE"  # Default

        return methods

    def _estimate_ssp_values(
        self,
        lines: List[Dict[str, Any]],
    ) -> Dict[str, Decimal]:
        """Estimate SSP values when not provided."""
        ssp_values = {}

        total = sum(Decimal(str(line.get("total_amount", 0))) for line in lines)

        for line in lines:
            line_id = line.get("id", line.get("product_code", "unknown"))
            line_amount = Decimal(str(line.get("total_amount", 0)))

            # Simple proportional estimation
            # In production, would use actual SSP catalog
            ssp_values[line_id] = line_amount

        return ssp_values

    def _allocate_transaction_price(
        self,
        lines: List[Dict[str, Any]],
        ssp_values: Dict[str, Decimal],
        total_value: Decimal,
    ) -> Dict[str, Decimal]:
        """Allocate transaction price based on SSP."""
        allocations = {}

        total_ssp = sum(ssp_values.values())

        if total_ssp == 0:
            # Equal allocation if no SSP
            per_line = total_value / len(lines) if lines else 0
            for line in lines:
                line_id = line.get("id", line.get("product_code", "unknown"))
                allocations[line_id] = per_line
        else:
            # Proportional allocation
            for line in lines:
                line_id = line.get("id", line.get("product_code", "unknown"))
                ssp_ratio = ssp_values.get(line_id, Decimal("0")) / total_ssp
                allocations[line_id] = total_value * ssp_ratio

        return allocations

    def _generate_projections(
        self,
        allocations: Dict[str, Decimal],
        recognition_methods: Dict[str, str],
        start_date: date,
        end_date: date,
    ) -> List[RevenueProjection]:
        """Generate revenue projections by period."""
        projections = []

        # Generate monthly periods
        current = start_date.replace(day=1)
        cumulative = Decimal("0")

        while current <= end_date:
            # Calculate days in period
            if current.month == 12:
                next_month = current.replace(year=current.year + 1, month=1)
            else:
                next_month = current.replace(month=current.month + 1)

            period_end = min(next_month - __import__('datetime').timedelta(days=1), end_date)
            days_in_period = (period_end - current).days + 1
            total_days = (end_date - start_date).days + 1

            # Calculate period revenue
            period_revenue = Decimal("0")
            for line_id, allocation in allocations.items():
                method = recognition_methods.get(line_id, "STRAIGHT_LINE")

                if method == "STRAIGHT_LINE":
                    # Daily rate allocation
                    daily_rate = allocation / total_days
                    period_revenue += daily_rate * days_in_period
                elif method == "POINT_IN_TIME":
                    # Recognize at end
                    if period_end >= end_date:
                        period_revenue += allocation
                elif method == "IMMEDIATE":
                    # Recognize in first period
                    if current == start_date.replace(day=1):
                        period_revenue += allocation

            cumulative += period_revenue

            projections.append(RevenueProjection(
                period_name=current.strftime("%Y-%m"),
                period_start=current,
                period_end=period_end,
                new_revenue=allocation if current == start_date.replace(day=1) else Decimal("0"),
                recognized_revenue=period_revenue,
                deferred_balance=allocation - cumulative,
                cumulative_recognized=cumulative,
            ))

            current = next_month

        return projections

    def _calculate_deferrals(
        self,
        projections: List[RevenueProjection],
    ) -> Dict[str, Decimal]:
        """Calculate deferral balances."""
        if not projections:
            return {"total_deferred": Decimal("0")}

        total_value = projections[0].new_revenue
        total_recognized = sum(p.recognized_revenue for p in projections)
        total_deferred = total_value - total_recognized

        return {
            "total_deferred": total_deferred,
            "total_recognized": total_recognized,
            "deferred_start": projections[0].new_revenue,
            "deferred_end": projections[-1].deferred_balance if projections else Decimal("0"),
        }

    def _generate_compliance_notes(
        self,
        deal_data: Dict[str, Any],
        allocations: Dict[str, Decimal],
        ssp_values: Dict[str, Decimal],
    ) -> List[str]:
        """Generate ASC 606 compliance notes."""
        notes = []

        # Check for SSP variance
        total_ssp = sum(ssp_values.values())
        total_allocation = sum(allocations.values())

        if total_ssp > 0 and total_allocation > 0:
            variance = abs(total_allocation - total_ssp) / total_ssp
            if variance > Decimal("0.20"):  # 20% variance
                notes.append(
                    f"SSP variance of {float(variance * 100):.1f}% detected. "
                    "Consider documenting pricing rationale."
                )

        # Check for variable consideration
        if deal_data.get("has_variable_consideration"):
            notes.append(
                "Variable consideration detected. Ensure constraint assessment is performed."
            )

        # Check for significant discount
        list_price = Decimal(str(deal_data.get("list_price", 0)))
        contract_value = Decimal(str(deal_data.get("total_value", 0)))
        if list_price > 0:
            discount = (list_price - contract_value) / list_price
            if discount > Decimal("0.20"):  # 20% discount
                notes.append(
                    f"Significant discount of {float(discount * 100):.1f}% applied. "
                    "Verify SSP determination and document price concession rationale."
                )

        if not notes:
            notes.append("No significant ASC 606 compliance concerns identified.")

        return notes

    def _generate_warnings(
        self,
        deal_data: Dict[str, Any],
        allocations: Dict[str, Decimal],
        ssp_values: Dict[str, Decimal],
        duration_months: int,
    ) -> List[str]:
        """Generate warnings for potential issues."""
        warnings = []

        # Check for very long contracts
        if duration_months > 60:  # 5 years
            warnings.append(
                f"Contract duration of {duration_months} months exceeds typical term. "
                "Verify revenue recognition over extended period."
            )

        # Check for missing SSP
        missing_ssp = [k for k, v in ssp_values.items() if v == 0]
        if missing_ssp:
            warnings.append(
                f"Missing SSP for {len(missing_ssp)} line(s). "
                "Manual SSP determination required."
            )

        # Check for revenue timing
        first_period_revenue = sum(allocations.values()) / max(1, duration_months)
        if first_period_revenue > Decimal("1000000"):  # $1M threshold
            warnings.append(
                "High monthly revenue recognition may require additional review."
            )

        return warnings

    def _generate_alternatives(
        self,
        deal_data: Dict[str, Any],
        ssp_values: Dict[str, Decimal],
    ) -> List[Dict[str, Any]]:
        """Generate alternative deal scenarios."""
        alternatives = []

        # Alternative 1: Upfront payment
        upfront = deal_data.copy()
        upfront["payment_terms"] = "UPFRONT"
        alternatives.append({
            "name": "Upfront Payment",
            "description": "Full payment at contract start",
            "data": upfront,
        })

        # Alternative 2: Annual billing
        annual = deal_data.copy()
        annual["billing_frequency"] = "ANNUAL"
        alternatives.append({
            "name": "Annual Billing",
            "description": "Billed annually in advance",
            "data": annual,
        })

        return alternatives

    def _get_primary_recognition_method(
        self,
        methods: Dict[str, str],
    ) -> str:
        """Get the primary recognition method for display."""
        if not methods:
            return "STRAIGHT_LINE"

        # Return most common method
        from collections import Counter
        counts = Counter(methods.values())
        return counts.most_common(1)[0][0]