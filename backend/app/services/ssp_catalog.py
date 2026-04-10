"""
SSP Catalog Service.

Manages Standalone Selling Prices for revenue allocation.
"""

from datetime import date
from decimal import Decimal
from typing import Dict, List, Optional, Tuple
from uuid import UUID

from sqlalchemy import select, and_
from sqlalchemy.ext.asyncio import AsyncSession

from ..models.policy import SSPCatalog, SSPConfiguration, SSPMethod


class SSPCatalogService:
    """
    SSP Catalog Service.

    Provides SSP lookup and management capabilities.
    """

    def __init__(self, db: AsyncSession, tenant_id: UUID):
        """
        Initialize the SSP Catalog Service.

        Args:
            db: Database session
            tenant_id: Current tenant ID for RLS
        """
        self.db = db
        self.tenant_id = tenant_id

    async def get_ssp(
        self,
        item_identifier: str,
        obligation_type: str,
        effective_date: Optional[date] = None,
        currency: str = "USD",
    ) -> Optional[Dict[str, Decimal]]:
        """
        Get SSP values for an item.

        Args:
            item_identifier: Item number/SKU
            obligation_type: POB type
            effective_date: Date for SSP lookup
            currency: Currency code

        Returns:
            Dictionary with floor, midpoint, ceiling or None
        """
        if effective_date is None:
            effective_date = date.today()

        # Look up in catalog
        result = await self.db.execute(
            select(SSPCatalog).where(
                and_(
                    SSPCatalog.tenant_id == self.tenant_id,
                    SSPCatalog.item_identifier == item_identifier,
                    SSPCatalog.currency_code == currency,
                    SSPCatalog.is_active == True,
                    SSPCatalog.effective_start_date <= effective_date,
                    or_(
                        SSPCatalog.effective_end_date >= effective_date,
                        SSPCatalog.effective_end_date.is_(None),
                    ),
                )
            )
            .order_by(SSPCatalog.version.desc())
            .limit(1)
        )
        catalog = result.scalar_one_or_none()

        if catalog:
            return {
                "floor": catalog.ssp_floor,
                "midpoint": catalog.ssp_midpoint,
                "ceiling": catalog.ssp_ceiling,
                "method": catalog.ssp_method,
                "confidence": catalog.confidence_score,
            }

        # Try obligation-type level lookup
        result = await self.db.execute(
            select(SSPCatalog).where(
                and_(
                    SSPCatalog.tenant_id == self.tenant_id,
                    SSPCatalog.obligation_type == obligation_type,
                    SSPCatalog.currency_code == currency,
                    SSPCatalog.is_active == True,
                    SSPCatalog.effective_start_date <= effective_date,
                    or_(
                        SSPCatalog.effective_end_date >= effective_date,
                        SSPCatalog.effective_end_date.is_(None),
                    ),
                )
            )
            .order_by(SSPCatalog.version.desc())
            .limit(1)
        )
        catalog = result.scalar_one_or_none()

        if catalog:
            return {
                "floor": catalog.ssp_floor,
                "midpoint": catalog.ssp_midpoint,
                "ceiling": catalog.ssp_ceiling,
                "method": catalog.ssp_method,
                "confidence": catalog.confidence_score,
            }

        return None

    async def validate_ssp_range(
        self,
        item_identifier: str,
        selling_price: Decimal,
        obligation_type: str,
        effective_date: Optional[date] = None,
    ) -> Dict[str, any]:
        """
        Validate if selling price is within SSP range.

        Args:
            item_identifier: Item number/SKU
            selling_price: Selling price to validate
            obligation_type: POB type
            effective_date: Date for SSP lookup

        Returns:
            Dictionary with validation results
        """
        ssp = await self.get_ssp(item_identifier, obligation_type, effective_date)

        if not ssp:
            return {
                "valid": True,
                "status": "NO_SSP",
                "message": "No SSP found for item",
            }

        floor = ssp["floor"]
        ceiling = ssp["ceiling"]

        if selling_price < floor:
            return {
                "valid": False,
                "status": "BELOW_FLOOR",
                "message": f"Price {selling_price} is below SSP floor {floor}",
                "variance_pct": float((floor - selling_price) / floor * 100),
            }

        if selling_price > ceiling:
            return {
                "valid": False,
                "status": "ABOVE_CEILING",
                "message": f"Price {selling_price} is above SSP ceiling {ceiling}",
                "variance_pct": float((selling_price - ceiling) / ceiling * 100),
            }

        return {
            "valid": True,
            "status": "IN_RANGE",
            "message": "Price is within SSP range",
            "floor": floor,
            "midpoint": ssp["midpoint"],
            "ceiling": ceiling,
        }

    async def create_or_update_ssp(
        self,
        item_identifier: str,
        item_name: str,
        obligation_type: str,
        floor: Decimal,
        midpoint: Decimal,
        ceiling: Decimal,
        method: str = "MANUAL",
        currency: str = "USD",
        effective_start_date: Optional[date] = None,
        effective_end_date: Optional[date] = None,
    ) -> SSPCatalog:
        """
        Create or update an SSP catalog entry.

        Args:
            item_identifier: Item number/SKU
            item_name: Item name
            obligation_type: POB type
            floor: SSP floor price
            midpoint: SSP midpoint price
            ceiling: SSP ceiling price
            method: SSP derivation method
            currency: Currency code
            effective_start_date: Start date
            effective_end_date: End date

        Returns:
            Created or updated SSP catalog entry
        """
        if effective_start_date is None:
            effective_start_date = date.today()

        # Check for existing entry
        result = await self.db.execute(
            select(SSPCatalog).where(
                and_(
                    SSPCatalog.tenant_id == self.tenant_id,
                    SSPCatalog.item_identifier == item_identifier,
                    SSPCatalog.currency_code == currency,
                    SSPCatalog.is_active == True,
                )
            )
            .order_by(SSPCatalog.version.desc())
            .limit(1)
        )
        existing = result.scalar_one_or_none()

        if existing:
            # Increment version and create new entry
            new_version = existing.version + 1

            # End-date existing entry
            existing.effective_end_date = effective_start_date - timedelta(days=1)

        from datetime import timedelta
        from uuid import uuid4

        catalog = SSPCatalog(
            id=uuid4(),
            tenant_id=self.tenant_id,
            item_identifier=item_identifier,
            item_name=item_name,
            obligation_type=obligation_type,
            currency_code=currency,
            effective_start_date=effective_start_date,
            effective_end_date=effective_end_date,
            ssp_floor=floor,
            ssp_midpoint=midpoint,
            ssp_ceiling=ceiling,
            ssp_method=method,
            version=new_version if existing else 1,
            is_active=True,
        )

        self.db.add(catalog)
        await self.db.flush()

        return catalog

    async def bulk_upload(
        self,
        items: List[Dict],
    ) -> Tuple[int, List[str]]:
        """
        Bulk upload SSP catalog entries.

        Args:
            items: List of item dictionaries

        Returns:
            Tuple of (success count, error messages)
        """
        success_count = 0
        errors = []

        for i, item in enumerate(items):
            try:
                await self.create_or_update_ssp(
                    item_identifier=item["item_identifier"],
                    item_name=item["item_name"],
                    obligation_type=item["obligation_type"],
                    floor=Decimal(str(item["floor"])),
                    midpoint=Decimal(str(item["midpoint"])),
                    ceiling=Decimal(str(item["ceiling"])),
                    method=item.get("method", "MANUAL"),
                    currency=item.get("currency", "USD"),
                )
                success_count += 1
            except Exception as e:
                errors.append(f"Row {i + 1}: {str(e)}")

        return success_count, errors


from sqlalchemy import or_
from datetime import timedelta
from uuid import uuid4