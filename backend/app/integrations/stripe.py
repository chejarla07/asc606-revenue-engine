"""
Stripe Billing Connector.

Provides integration with Stripe for:
- Customer/Subscription sync
- Invoice/Credit Note import
- Product Catalog sync
"""

from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
import hashlib
import json

from .base import (
    BaseConnector,
    ConnectionConfig,
    TransactionData,
    TransactionLineData,
    CustomerData,
    ProductData,
    SyncResult,
)


class StripeConnector(BaseConnector):
    """
    Stripe Billing System Connector.

    Supports Stripe API for data synchronization.
    """

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self.base_url = "https://api.stripe.com/v1"
        self._stripe = None

    async def connect(self) -> bool:
        """Initialize Stripe client."""
        self._validate_config()

        # Stripe uses API key directly, no separate auth step
        if not self.config.api_key:
            return False

        self._connected = True
        return True

    async def disconnect(self) -> None:
        """Disconnect from Stripe."""
        self._connected = False

    async def test_connection(self) -> Dict[str, Any]:
        """Test connection to Stripe."""
        import aiohttp

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"{self.base_url}/account",
                    headers=self._get_headers(),
                    timeout=self.config.timeout,
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        return {
                            "success": True,
                            "account_id": data.get("id"),
                            "business_name": data.get("business_name"),
                            "country": data.get("country"),
                        }
                    return {
                        "success": False,
                        "error": f"API returned status {response.status}",
                    }
            except Exception as e:
                return {
                    "success": False,
                    "error": str(e),
                }

    def _get_headers(self) -> Dict[str, str]:
        """Get API request headers."""
        return {
            "Authorization": f"Bearer {self.config.api_key}",
            "Content-Type": "application/x-www-form-urlencoded",
            "Stripe-Version": "2023-10-16",
        }

    async def fetch_transactions(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[TransactionData]:
        """
        Fetch invoices from Stripe.

        Maps Stripe Invoices to standard transactions.
        """
        import aiohttp

        transactions = []

        # Fetch invoices
        invoices = await self._fetch_invoices(start_date, end_date, filters)
        for invoice in invoices:
            transaction = self._map_invoice_to_transaction(invoice)
            transactions.append(transaction)

        # Fetch credit notes
        for invoice in invoices:
            credit_notes = await self._fetch_credit_notes(invoice.get("id"))
            for note in credit_notes:
                transaction = self._map_credit_note_to_transaction(note, invoice)
                transactions.append(transaction)

        return transactions

    async def _fetch_invoices(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict]:
        """Fetch invoices from Stripe."""
        import aiohttp

        params = {
            "created[gte]": int(datetime.combine(start_date, datetime.min.time()).timestamp()),
            "created[lte]": int(datetime.combine(end_date, datetime.max.time()).timestamp()),
            "status": "paid",
            "limit": 100,
        }

        if filters and filters.get("customer_id"):
            params["customer"] = filters["customer_id"]

        url = f"{self.base_url}/invoices"
        invoices = []

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    invoices.extend(data.get("data", []))

                    # Handle pagination
                    has_more = data.get("has_more", False)
                    while has_more:
                        last_id = invoices[-1].get("id")
                        params["starting_after"] = last_id

                        async with session.get(
                            url,
                            headers=self._get_headers(),
                            params=params,
                            timeout=self.config.timeout,
                        ) as next_response:
                            if next_response.status == 200:
                                next_data = await next_response.json()
                                invoices.extend(next_data.get("data", []))
                                has_more = next_data.get("has_more", False)
                            else:
                                has_more = False

        return invoices

    async def _fetch_credit_notes(
        self,
        invoice_id: str,
    ) -> List[Dict]:
        """Fetch credit notes for an invoice from Stripe."""
        import aiohttp

        url = f"{self.base_url}/credit_notes"
        params = {"invoice": invoice_id}

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("data", [])
                return []

    def _map_invoice_to_transaction(self, invoice: Dict) -> TransactionData:
        """Map Stripe Invoice to TransactionData."""
        lines = []
        for item in invoice.get("lines", {}).get("data", []):
            line = TransactionLineData(
                line_number=len(lines) + 1,
                product_code=item.get("price", {}).get("id", ""),
                product_name=item.get("description", ""),
                description=item.get("description"),
                quantity=Decimal(str(item.get("quantity", 1))),
                unit_price=Decimal(str(item.get("price", {}).get("unit_amount", 0))) / Decimal("100"),
                total_amount=Decimal(str(item.get("amount", 0))) / Decimal("100"),
                start_date=self._parse_stripe_timestamp(item.get("period", {}).get("start")),
                end_date=self._parse_stripe_timestamp(item.get("period", {}).get("end")),
                line_type="PRODUCT",
                metadata=item.get("metadata"),
            )
            lines.append(line)

        return TransactionData(
            source_system="STRIPE",
            source_id=invoice.get("id", ""),
            source_date=self._parse_stripe_timestamp(invoice.get("created")),
            transaction_type="INVOICE",
            contract_type="SUBSCRIPTION",
            customer_id=invoice.get("customer", ""),
            customer_name=invoice.get("customer_name", ""),
            total_amount=Decimal(str(invoice.get("amount_paid", 0))) / Decimal("100"),
            currency_code=invoice.get("currency", "usd").upper(),
            lines=lines,
            raw_payload=invoice,
        )

    def _map_credit_note_to_transaction(
        self,
        credit_note: Dict,
        invoice: Dict,
    ) -> TransactionData:
        """Map Stripe Credit Note to TransactionData."""
        lines = []
        for item in credit_note.get("lines", {}).get("data", []):
            line = TransactionLineData(
                line_number=len(lines) + 1,
                product_code=item.get("price", {}).get("id", ""),
                product_name=item.get("description", ""),
                description=item.get("description"),
                quantity=Decimal(str(item.get("quantity", 1))),
                unit_price=Decimal(str(item.get("amount", 0))) / Decimal("100"),
                total_amount=Decimal(str(abs(item.get("amount", 0)))) / Decimal("100"),
                line_type="CREDIT",
            )
            lines.append(line)

        return TransactionData(
            source_system="STRIPE",
            source_id=credit_note.get("id", ""),
            source_date=self._parse_stripe_timestamp(credit_note.get("created")),
            transaction_type="CREDIT_MEMO",
            contract_type="SUBSCRIPTION",
            customer_id=invoice.get("customer", ""),
            customer_name=invoice.get("customer_name", ""),
            total_amount=Decimal(str(abs(credit_note.get("total", 0)))) / Decimal("100"),
            currency_code=credit_note.get("currency", "usd").upper(),
            lines=lines,
            raw_payload=credit_note,
        )

    def _parse_stripe_timestamp(self, timestamp: Optional[int]) -> Optional[date]:
        """Parse Stripe timestamp."""
        if not timestamp:
            return None
        try:
            return datetime.fromtimestamp(timestamp).date()
        except (ValueError, TypeError):
            return None

    async def fetch_transaction_by_id(
        self,
        transaction_id: str,
    ) -> Optional[TransactionData]:
        """Fetch a single invoice from Stripe."""
        import aiohttp

        url = f"{self.base_url}/invoices/{transaction_id}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._map_invoice_to_transaction(data)
                return None

    async def sync_transactions(
        self,
        start_date: date,
        end_date: date,
        batch_size: int = 100,
    ) -> SyncResult:
        """Synchronize transactions from Stripe."""
        start_time = datetime.utcnow()

        transactions = await self.fetch_transactions(start_date, end_date)

        errors = []
        records_processed = len(transactions)
        records_created = 0
        records_updated = 0
        records_failed = 0

        for txn in transactions:
            try:
                # In production, would insert into staging_transactions
                records_created += 1
            except Exception as e:
                records_failed += 1
                errors.append({
                    "transaction_id": txn.source_id,
                    "error": str(e),
                })

        duration_ms = int((datetime.utcnow() - start_time).total_seconds() * 1000)

        return SyncResult(
            success=records_failed == 0,
            records_processed=records_processed,
            records_created=records_created,
            records_updated=records_updated,
            records_failed=records_failed,
            errors=errors,
            duration_ms=duration_ms,
        )

    async def fetch_customers(
        self,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[CustomerData]:
        """Fetch customer data from Stripe."""
        import aiohttp

        params = {"limit": 100}

        if filters and filters.get("customer_id"):
            params["starting_after"] = filters["customer_id"]

        url = f"{self.base_url}/customers"
        customers = []

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    for record in data.get("data", []):
                        customer = CustomerData(
                            source_system="STRIPE",
                            customer_id=record.get("id"),
                            customer_name=record.get("name", "") or record.get("email", ""),
                            email=record.get("email"),
                            metadata=record.get("metadata"),
                        )
                        customers.append(customer)

        return customers

    async def fetch_products(
        self,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[ProductData]:
        """Fetch product catalog from Stripe."""
        import aiohttp

        params = {"limit": 100, "active": "true"}

        url = f"{self.base_url}/products"
        products = []

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    for record in data.get("data", []):
                        product = ProductData(
                            source_system="STRIPE",
                            product_code=record.get("id"),
                            product_name=record.get("name", ""),
                            product_type="SUBSCRIPTION",
                            description=record.get("description"),
                            metadata=record.get("metadata"),
                        )
                        products.append(product)

        return products

    async def push_journal_entry(
        self,
        journal_entry: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Push journal entry to external system.

        Note: Stripe doesn't have a native GL, so this would integrate
        with an external accounting system via Stripe's webhooks or extensions.
        """
        # Stripe doesn't have a native journal entry system
        # This would typically push to an external accounting system
        return {
            "success": False,
            "error": "Stripe does not support direct journal entry creation",
        }

    async def get_journal_entry_status(
        self,
        external_je_id: str,
    ) -> Dict[str, Any]:
        """Get journal entry status."""
        return {
            "external_id": external_je_id,
            "status": "NOT_SUPPORTED",
            "error": "Stripe does not support journal entries",
        }

    async def get_exchange_rates(
        self,
        currency_codes: List[str],
        rate_date: date,
    ) -> Dict[str, Decimal]:
        """Get exchange rates from Stripe."""
        # Stripe provides exchange rates for multi-currency
        import aiohttp

        rates = {}

        # USD is the base currency for Stripe
        async with aiohttp.ClientSession() as session:
            for currency in currency_codes:
                if currency == "USD":
                    rates["USD"] = Decimal("1.0")
                    continue

                try:
                    async with session.get(
                        f"{self.base_url}/exchange_rates",
                        headers=self._get_headers(),
                        params={"currency": currency.lower()},
                        timeout=self.config.timeout,
                    ) as response:
                        if response.status == 200:
                            data = await response.json()
                            rates[currency] = Decimal(str(data.get("rates", {}).get("usd", 1)))
                except Exception:
                    rates[currency] = Decimal("1.0")

        return rates

    async def fetch_subscriptions(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict[str, Any]]:
        """Fetch subscriptions from Stripe."""
        import aiohttp

        params = {
            "created[gte]": int(datetime.combine(start_date, datetime.min.time()).timestamp()),
            "created[lte]": int(datetime.combine(end_date, datetime.max.time()).timestamp()),
            "limit": 100,
        }

        url = f"{self.base_url}/subscriptions"
        subscriptions = []

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                params=params,
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    subscriptions.extend(data.get("data", []))

        return subscriptions