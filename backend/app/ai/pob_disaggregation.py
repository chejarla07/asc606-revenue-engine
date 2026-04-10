"""
POB Disaggregation using AI/ML.

Uses Claude API to analyze contract lines and identify
distinct performance obligations following ASC 606 guidance.
"""

from dataclasses import dataclass
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID
import json


@dataclass
class POBSuggestion:
    """AI-generated POB suggestion."""
    pob_name: str
    pob_type: str
    recognition_method: str
    confidence_score: float
    reasoning: str
    standalone_selling_price: Optional[Decimal] = None
    estimated_ssp_range: Optional[Dict[str, Decimal]] = None
    key_factors: Optional[List[str]] = None


@dataclass
class POBAnalysisResult:
    """Result of POB analysis."""
    contract_id: str
    suggested_pobs: List[POBSuggestion]
    disaggregation_reasoning: str
    asc606_compliance_notes: List[str]
    warnings: List[str]


class POBDisaggregator:
    """
    AI-powered Performance Obligation Disaggregation.

    Analyzes contract data to identify distinct performance obligations
    following ASC 606 guidance on bundling vs. unbundling.
    """

    def __init__(self, api_key: Optional[str] = None):
        """
        Initialize the POB disaggregator.

        Args:
            api_key: Optional Claude API key (defaults to environment variable)
        """
        self.api_key = api_key
        self._client = None

    def _get_client(self):
        """Get or create Claude client."""
        if self._client is None:
            try:
                import anthropic
                self._client = anthropic.Client(api_key=self.api_key)
            except ImportError:
                raise ImportError(
                    "anthropic package is required for AI features. "
                    "Install with: pip install anthropic"
                )
        return self._client

    async def analyze_contract(
        self,
        contract_data: Dict[str, Any],
        historical_data: Optional[Dict[str, Any]] = None,
    ) -> POBAnalysisResult:
        """
        Analyze a contract to identify distinct POBs.

        Args:
            contract_data: Contract information including lines
            historical_data: Optional historical transaction data for context

        Returns:
            POB analysis result with suggestions
        """
        # Build prompt for Claude
        prompt = self._build_analysis_prompt(contract_data, historical_data)

        # Get AI analysis
        ai_response = await self._get_ai_analysis(prompt)

        # Parse and structure the response
        result = self._parse_ai_response(ai_response, contract_data)

        return result

    def _build_analysis_prompt(
        self,
        contract_data: Dict[str, Any],
        historical_data: Optional[Dict[str, Any]] = None,
    ) -> str:
        """Build the analysis prompt for Claude."""
        lines = contract_data.get("lines", [])

        prompt = f"""Analyze the following contract and identify distinct performance obligations (POBs) following ASC 606 guidance.

Contract Details:
- Customer: {contract_data.get('customer_name', 'Unknown')}
- Contract Type: {contract_data.get('contract_type', 'Unknown')}
- Total Value: {contract_data.get('total_amount', 'Unknown')} {contract_data.get('currency', 'USD')}
- Contract Start: {contract_data.get('start_date', 'Unknown')}
- Contract End: {contract_data.get('end_date', 'Unknown')}

Contract Lines:
"""
        for i, line in enumerate(lines, 1):
            prompt += f"""
Line {i}:
- Product Code: {line.get('product_code', 'N/A')}
- Product Name: {line.get('product_name', 'N/A')}
- Description: {line.get('description', 'N/A')}
- Quantity: {line.get('quantity', 1)}
- Unit Price: {line.get('unit_price', 'N/A')}
- Total: {line.get('total_amount', 'N/A')}
- Start Date: {line.get('start_date', 'N/A')}
- End Date: {line.get('end_date', 'N/A')}
"""

        if historical_data:
            prompt += f"""
Historical Context:
{json.dumps(historical_data, indent=2)}
"""

        prompt += """
Based on ASC 606 guidance, analyze these contract lines and provide:

1. **POB Identification**: Identify distinct performance obligations. Consider:
   - Whether goods/services are capable of being distinct
   - Whether goods/services are distinct within the context of the contract
   - Whether multiple promises are a single performance obligation (bundled)

2. **Recognition Method**: For each POB, suggest the appropriate recognition method:
   - STRAIGHT_LINE: Revenue recognized ratably over time
   - POINT_IN_TIME: Revenue recognized at a single point
   - MILESTONE: Revenue recognized at specific milestones
   - USAGE_BASED: Revenue based on actual usage
   - IMMEDIATE: Revenue recognized immediately

3. **SSP Estimation**: If applicable, estimate standalone selling price range

4. **Compliance Notes**: Any ASC 606 compliance considerations

5. **Warnings**: Any concerns or areas requiring human review

Format your response as JSON with the following structure:
{
  "suggested_pobs": [
    {
      "pob_name": "...",
      "pob_type": "GOODS|SERVICE|LICENSE|SUBSCRIPTION|MIXED",
      "recognition_method": "STRAIGHT_LINE|POINT_IN_TIME|MILESTONE|USAGE_BASED|IMMEDIATE",
      "confidence_score": 0.0-1.0,
      "reasoning": "...",
      "estimated_ssp_range": {"min": 0.0, "max": 0.0},
      "key_factors": ["..."]
    }
  ],
  "disaggregation_reasoning": "...",
  "compliance_notes": ["..."],
  "warnings": ["..."]
}
"""
        return prompt

    async def _get_ai_analysis(self, prompt: str) -> str:
        """Get analysis from Claude API."""
        client = self._get_client()

        try:
            response = client.messages.create(
                model="claude-sonnet-4-6-20250514",
                max_tokens=4096,
                messages=[{
                    "role": "user",
                    "content": prompt,
                }],
            )
            return response.content[0].text
        except Exception as e:
            # Fallback to rule-based analysis if AI fails
            return self._fallback_analysis(prompt)

    def _fallback_analysis(self, prompt: str) -> str:
        """Fallback rule-based analysis when AI is unavailable."""
        import json

        # Extract basic POB structure from contract lines
        # This is a simplified fallback - real implementation would be more sophisticated
        return json.dumps({
            "suggested_pobs": [
                {
                    "pob_name": "Combined POB",
                    "pob_type": "MIXED",
                    "recognition_method": "STRAIGHT_LINE",
                    "confidence_score": 0.5,
                    "reasoning": "Unable to perform detailed AI analysis. Defaulting to combined POB.",
                    "estimated_ssp_range": None,
                    "key_factors": ["AI analysis unavailable"],
                }
            ],
            "disaggregation_reasoning": "Fallback rule-based analysis applied.",
            "compliance_notes": ["Manual review recommended when AI analysis is available"],
            "warnings": ["AI analysis was not performed"],
        })

    def _parse_ai_response(
        self,
        ai_response: str,
        contract_data: Dict[str, Any],
    ) -> POBAnalysisResult:
        """Parse AI response into structured result."""
        import json
        import re

        # Try to extract JSON from response
        json_match = re.search(r'\{[\s\S]*\}', ai_response)
        if json_match:
            try:
                data = json.loads(json_match.group())
            except json.JSONDecodeError:
                data = self._extract_structured_data(ai_response)
        else:
            data = self._extract_structured_data(ai_response)

        # Build POB suggestions
        suggested_pobs = []
        for pob_data in data.get("suggested_pobs", []):
            ssp_range = pob_data.get("estimated_ssp_range")
            pob = POBSuggestion(
                pob_name=pob_data.get("pob_name", "Unknown POB"),
                pob_type=pob_data.get("pob_type", "SERVICE"),
                recognition_method=pob_data.get("recognition_method", "STRAIGHT_LINE"),
                confidence_score=pob_data.get("confidence_score", 0.5),
                reasoning=pob_data.get("reasoning", ""),
                estimated_ssp_range={
                    "min": Decimal(str(ssp_range.get("min", 0))) if ssp_range else None,
                    "max": Decimal(str(ssp_range.get("max", 0))) if ssp_range else None,
                } if ssp_range else None,
                key_factors=pob_data.get("key_factors", []),
            )
            suggested_pobs.append(pob)

        return POBAnalysisResult(
            contract_id=contract_data.get("id", ""),
            suggested_pobs=suggested_pobs,
            disaggregation_reasoning=data.get("disaggregation_reasoning", ""),
            asc606_compliance_notes=data.get("compliance_notes", []),
            warnings=data.get("warnings", []),
        )

    def _extract_structured_data(self, text: str) -> Dict[str, Any]:
        """Extract structured data from unstructured AI response."""
        # Simple extraction for fallback
        return {
            "suggested_pobs": [],
            "disaggregation_reasoning": text[:500],
            "compliance_notes": [],
            "warnings": ["Response was not in expected JSON format"],
        }

    async def get_pob_recommendations(
        self,
        contract_lines: List[Dict[str, Any]],
        contract_type: str,
    ) -> List[Dict[str, Any]]:
        """
        Get POB recommendations for contract lines.

        Simplified interface for quick POB suggestions.
        """
        contract_data = {
            "lines": contract_lines,
            "contract_type": contract_type,
        }

        result = await self.analyze_contract(contract_data)

        return [
            {
                "pob_name": pob.pob_name,
                "pob_type": pob.pob_type,
                "recognition_method": pob.recognition_method,
                "confidence": pob.confidence_score,
                "reasoning": pob.reasoning,
            }
            for pob in result.suggested_pobs
        ]

    async def validate_pob_assignment(
        self,
        contract_data: Dict[str, Any],
        existing_pobs: List[Dict[str, Any]],
    ) -> Dict[str, Any]:
        """
        Validate existing POB assignments against AI analysis.

        Returns compliance score and recommendations.
        """
        # Get AI analysis
        analysis = await self.analyze_contract(contract_data)

        # Compare with existing POBs
        validation_result = {
            "is_compliant": True,
            "compliance_score": 0.0,
            "recommendations": [],
            "missing_pobs": [],
            "consolidation_opportunities": [],
        }

        existing_pob_names = {pob.get("pob_name") for pob in existing_pobs}
        suggested_pob_names = {pob.pob_name for pob in analysis.suggested_pobs}

        # Check for missing POBs
        missing = suggested_pob_names - existing_pob_names
        if missing:
            validation_result["missing_pobs"] = list(missing)
            validation_result["is_compliant"] = False

        # Calculate compliance score
        if suggested_pob_names:
            overlap = existing_pob_names & suggested_pob_names
            validation_result["compliance_score"] = len(overlap) / len(suggested_pob_names)

        # Add compliance notes as recommendations
        validation_result["recommendations"] = analysis.asc606_compliance_notes

        return validation_result