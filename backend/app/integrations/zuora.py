"""
Zuora Billing Connector.

Provides integration with Zuora for:
- Account/Subscription sync
- Invoice/Credit Memo import
- Product Catalog sync
- Journal Entry push to Zuora Finance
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


class ZuoraConnector(BaseConnector):
    """
    Zuora Billing System Connector.

    Supports Zuora REST API for data synchronization.
    """

    def __init__(self, config: ConnectionConfig):
        super().__init__(config)
        self.base_url = self._get_base_url()
        self._auth_token = None
        self._token_expires = None

    def _get_base_url(self) -> str:
        """Get API base URL based on environment."""
        if self.config.sandbox:
            return "https://rest.apisandbox.zuora.com/v1"
        return "https://rest.zuora.com/v1"

    async def connect(self) -> bool:
        """Authenticate with Zuora and get access token."""
        import aiohttp

        self._validate_config()

        auth_url = f"{self.base_url}/connections"

        async with aiohttp.ClientSession() as session:
            try:
                async with session.post(
                    auth_url,
                    json={
                        "username": self.config.username,
                        "password": self.config.password,
                    },
                    timeout=self.config.timeout,
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        self._auth_token = data.get("token")
                        self._connected = True
                        return True
                    return False
            except Exception as e:
                self._connected = False
                return False

    async def disconnect(self) -> None:
        """Disconnect from Zuora."""
        self._auth_token = None
        self._connected = False

    async def test_connection(self) -> Dict[str, Any]:
        """Test connection to Zuora."""
        if not self._connected:
            connected = await self.connect()
            if not connected:
                return {
                    "success": False,
                    "error": "Failed to authenticate",
                }

        # Try to fetch current user info
        import aiohttp

        async with aiohttp.ClientSession() as session:
            try:
                async with session.get(
                    f"{self.base_url}/users/me",
                    headers=self._get_headers(),
                    timeout=self.config.timeout,
                ) as response:
                    if response.status == 200:
                        data = await response.json()
                        return {
                            "success": True,
                            "username": data.get("username"),
                            "tenant_id": data.get("tenantId"),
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
        if self.config.api_key:
            # OAuth token
            return {
                "Authorization": f"Bearer {self.config.api_key}",
                "Content-Type": "application/json",
            }
        # Basic auth
        return {
            "apiAccessKeyId": self.config.username,
            "apiSecretAccessKey": self.config.password,
            "Content-Type": "application/json",
        }

    async def fetch_transactions(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[TransactionData]:
        """
        Fetch invoices and credit memos from Zuora.

        Maps Zuora Invoices and Credit Memos to standard transactions.
        """
        import aiohttp

        transactions = []

        # Fetch invoices
        invoices = await self._fetch_invoices(start_date, end_date, filters)
        for invoice in invoices:
            transaction = self._map_invoice_to_transaction(invoice)
            transactions.append(transaction)

        # Fetch credit memos
        credit_memos = await self._fetch_credit_memos(start_date, end_date, filters)
        for memo in credit_memos:
            transaction = self._map_credit_memo_to_transaction(memo)
            transactions.append(transaction)

        return transactions

    async def _fetch_invoices(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict]:
        """Fetch invoices from Zuora."""
        import aiohttp

        query = f"Status:Posted AND InvoiceDate >= '{start_date.isoformat()}' AND InvoiceDate <= '{end_date.isoformat()}'"

        if filters:
            if filters.get("account_id"):
                query += f" AND AccountId='{filters['account_id']}'"

        url = f"{self.base_url}/action/query"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "queryString": f"SELECT Id, Number, AccountId, InvoiceDate, Amount, Currency, Status, TargetDate FROM Invoice WHERE {query}",
                },
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("records", [])
                return []

    async def _fetch_credit_memos(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[Dict]:
        """Fetch credit memos from Zuora."""
        import aiohttp

        query = f"Status:Posted AND MemoDate >= '{start_date.isoformat()}' AND MemoDate <= '{end_date.isoformat()}'"

        if filters:
            if filters.get("account_id"):
                query += f" AND AccountId='{filters['account_id']}'"

        url = f"{self.base_url}/action/query"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "queryString": f"SELECT Id, Number, AccountId, MemoDate, Amount, Currency, Status FROM CreditMemo WHERE {query}",
                },
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return data.get("records", [])
                return []

    def _map_invoice_to_transaction(self, invoice: Dict) -> TransactionData:
        """Map Zuora Invoice to TransactionData."""
        lines = []
        for item in invoice.get("InvoiceItems", []):
            line = TransactionLineData(
                line_number=item.get("ChargeNumber", 1),
                product_code=item.get("ProductRatePlanChargeId", ""),
                product_name=item.get("ChargeName", ""),
                description=item.get("Description"),
                quantity=Decimal(str(item.get("Quantity", 1))),
                unit_price=Decimal(str(item.get("UnitPrice", 0))),
                total_amount=Decimal(str(item.get("ChargeAmount", 0))),
                start_date=self._parse_zuora_date(item.get("ServiceStartDate")),
                end_date=self._parse_zuora_date(item.get("ServiceEndDate")),
                line_type=item.get("ChargeType", "PRODUCT"),
            )
            lines.append(line)

        return TransactionData(
            source_system="ZUORA",
            source_id=invoice.get("Id", ""),
            source_date=self._parse_zuora_date(invoice.get("InvoiceDate")),
            transaction_type="INVOICE",
            contract_type="SUBSCRIPTION",
            customer_id=invoice.get("AccountId", ""),
            customer_name=invoice.get("AccountName", ""),
            total_amount=Decimal(str(invoice.get("Amount", 0))),
            currency_code=invoice.get("Currency", "USD"),
            lines=lines,
            raw_payload=invoice,
        )

    def _map_credit_memo_to_transaction(self, memo: Dict) -> TransactionData:
        """Map Zuora Credit Memo to TransactionData."""
        lines = []
        for item in memo.get("CreditMemoItems", []):
            line = TransactionLineData(
                line_number=item.get("ChargeNumber", 1),
                product_code=item.get("ProductRatePlanChargeId", ""),
                product_name=item.get("ChargeName", ""),
                description=item.get("Description"),
                quantity=Decimal(str(item.get("Quantity", 1))),
                unit_price=Decimal(str(item.get("UnitPrice", 0))),
                total_amount=Decimal(str(abs(item.get("CreditAmount", 0)))),
                start_date=self._parse_zuora_date(item.get("ServiceStartDate")),
                end_date=self._parse_zuora_date(item.get("ServiceEndDate")),
                line_type=item.get("ChargeType", "CREDIT"),
            )
            lines.append(line)

        return TransactionData(
            source_system="ZUORA",
            source_id=memo.get("Id", ""),
            source_date=self._parse_zuora_date(memo.get("MemoDate")),
            transaction_type="CREDIT_MEMO",
            contract_type="SUBSCRIPTION",
            customer_id=memo.get("AccountId", ""),
            customer_name=memo.get("AccountName", ""),
            total_amount=Decimal(str(abs(memo.get("Amount", 0)))),
            currency_code=memo.get("Currency", "USD"),
            lines=lines,
            raw_payload=memo,
        )

    def _parse_zuora_date(self, date_str: Optional[str]) -> Optional[date]:
        """Parse Zuora date format."""
        if not date_str:
            return None
        try:
            return datetime.fromisoformat(date_str.replace("Z", "+00:00")).date()
        except (ValueError, TypeError):
            return None

    async def fetch_transaction_by_id(
        self,
        transaction_id: str,
    ) -> Optional[TransactionData]:
        """Fetch a single transaction from Zuora."""
        import aiohttp

        # Try to fetch as invoice first
        url = f"{self.base_url}/object/invoice/{transaction_id}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._map_invoice_to_transaction(data)

        # Try credit memo
        url = f"{self.base_url}/object/credit-memo/{transaction_id}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return self._map_credit_memo_to_transaction(data)

        return None

    async def sync_transactions(
        self,
        start_date: date,
        end_date: date,
        batch_size: int = 100,
    ) -> SyncResult:
        """Synchronize transactions from Zuora."""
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
                # and mark as created/updated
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
        """Fetch customer (account) data from Zuora."""
        import aiohttp

        query = "Status:Active"

        if filters:
            if filters.get("account_id"):
                query += f" AND Id='{filters['account_id']}'"

        url = f"{self.base_url}/action/query"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "queryString": f"SELECT Id, Name, AccountNumber, Status, Currency, CreatedDate FROM Account WHERE {query}",
                },
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    customers = []
                    for record in data.get("records", []):
                        customer = CustomerData(
                            source_system="ZUORA",
                            customer_id=record.get("Id"),
                            customer_name=record.get("Name", ""),
                            customer_type=record.get("AccountType", "BUSINESS"),
                            email=record.get("Email"),
                        )
                        customers.append(customer)
                    return customers
                return []

    async def fetch_products(
        self,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[ProductData]:
        """Fetch product catalog from Zuora."""
        import aiohttp

        url = f"{self.base_url}/action/query"

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "queryString": "SELECT Id, Name, Description, Status FROM Product WHERE Status='Active'",
                },
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    products = []
                    for record in data.get("records", []):
                        product = ProductData(
                            source_system="ZUORA",
                            product_code=record.get("Id"),
                            product_name=record.get("Name", ""),
                            product_type="SUBSCRIPTION",
                            description=record.get("Description"),
                        )
                        products.append(product)
                    return products
                return []

    async def push_journal_entry(
        self,
        journal_entry: Dict[str, Any],
    ) -> Dict[str, Any]:
        """Push journal entry to Zuora Finance."""
        import aiohttp

        url = f"{self.base_url}/object/journal-entry"

        # Map to Zuora journal entry format
        zuora_entry = {
            "JournalEntryDate": journal_entry.get("entry_date"),
            "Currency": journal_entry.get("currency", "USD"),
            "Description": journal_entry.get("description"),
            "LineItems": [
                {
                    "GlAccountCode": line.get("account_code"),
                    "Debit": line.get("debit_amount", 0),
                    "Credit": line.get("credit_amount", 0),
                    "Description": line.get("description"),
                }
                for line in journal_entry.get("lines", [])
            ],
        }

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json=zuora_entry,
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "success": True,
                        "external_id": data.get("Id"),
                        "status": "POSTED",
                    }
                return {
                    "success": False,
                    "error": f"API returned status {response.status}",
                }

    async def get_journal_entry_status(
        self,
        external_je_id: str,
    ) -> Dict[str, Any]:
        """Get status of a journal entry in Zuora."""
        import aiohttp

        url = f"{self.base_url}/object/journal-entry/{external_je_id}"

        async with aiohttp.ClientSession() as session:
            async with session.get(
                url,
                headers=self._get_headers(),
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    return {
                        "external_id": external_je_id,
                        "status": data.get("Status", "UNKNOWN"),
                        "posted_date": data.get("PostedDate"),
                    }
                return {
                    "external_id": external_je_id,
                    "status": "NOT_FOUND",
                }

    async def get_exchange_rates(
        self,
        currency_codes: List[str],
        rate_date: date,
    ) -> Dict[str, Decimal]:
        """Get exchange rates from Zuora."""
        # Zuora provides exchange rates in Finance module
        import aiohttp

        url = f"{self.base_url}/action/query"

        rates = {}

        async with aiohttp.ClientSession() as session:
            async with session.post(
                url,
                headers=self._get_headers(),
                json={
                    "queryString": f"SELECT FromCurrency, ToCurrency, Rate FROM ExchangeRate WHERE RateDate='{rate_date.isoformat()}'",
                },
                timeout=self.config.timeout,
            ) as response:
                if response.status == 200:
                    data = await response.json()
                    for record in data.get("records", []):
                        from_curr = record.get("FromCurrency")
                        if from_curr in currency_codes:
                            rates[from_curr] = Decimal(str(record.get("Rate", 1)))

        return rates