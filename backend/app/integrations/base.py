"""
Base Connector for ERP Integrations.

Abstract base class for all ERP system connectors.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from typing import Any, Dict, List, Optional
from uuid import UUID


@dataclass
class ConnectionConfig:
    """Configuration for connecting to an external system."""
    host: str
    port: Optional[int] = None
    username: str
    password: str
    api_key: Optional[str] = None
    api_secret: Optional[str] = None
    tenant_id: Optional[str] = None
    sandbox: bool = False
    timeout: int = 30
    retry_count: int = 3


@dataclass
class TransactionData:
    """Standardized transaction data from external systems."""
    source_system: str
    source_id: str
    source_date: date
    transaction_type: str
    contract_type: str
    customer_id: str
    customer_name: str
    total_amount: Decimal
    currency_code: str
    exchange_rate: Optional[Decimal] = None
    lines: List["TransactionLineData"]
    raw_payload: Optional[Dict[str, Any]] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class TransactionLineData:
    """Standardized transaction line data."""
    line_number: int
    product_code: str
    product_name: str
    description: Optional[str] = None
    quantity: Decimal = Decimal("1")
    unit_price: Decimal = Decimal("0")
    total_amount: Decimal = Decimal("0")
    start_date: Optional[date] = None
    end_date: Optional[date] = None
    term_months: Optional[int] = None
    line_type: str = "PRODUCT"
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class SyncResult:
    """Result of a synchronization operation."""
    success: bool
    records_processed: int
    records_created: int
    records_updated: int
    records_failed: int
    errors: List[Dict[str, Any]]
    duration_ms: int
    last_sync_id: Optional[str] = None


@dataclass
class CustomerData:
    """Standardized customer data from external systems."""
    source_system: str
    customer_id: str
    customer_name: str
    customer_type: Optional[str] = None
    email: Optional[str] = None
    phone: Optional[str] = None
    billing_address: Optional[Dict[str, str]] = None
    metadata: Optional[Dict[str, Any]] = None


@dataclass
class ProductData:
    """Standardized product/rate plan data from external systems."""
    source_system: str
    product_code: str
    product_name: str
    product_type: str
    description: Optional[str] = None
    ssp_amount: Optional[Decimal] = None
    currency_code: str = "USD"
    metadata: Optional[Dict[str, Any]] = None


class BaseConnector(ABC):
    """
    Abstract base class for ERP system connectors.

    All ERP integrations (Zuora, Stripe, Salesforce, etc.) must implement
    this interface.
    """

    def __init__(self, config: ConnectionConfig):
        """Initialize connector with configuration."""
        self.config = config
        self._client = None
        self._connected = False

    @abstractmethod
    async def connect(self) -> bool:
        """
        Establish connection to the external system.

        Returns:
            True if connection successful, False otherwise
        """
        pass

    @abstractmethod
    async def disconnect(self) -> None:
        """Close connection to the external system."""
        pass

    @abstractmethod
    async def test_connection(self) -> Dict[str, Any]:
        """
        Test the connection and return status.

        Returns:
            Dictionary with connection status and metadata
        """
        pass

    @abstractmethod
    async def fetch_transactions(
        self,
        start_date: date,
        end_date: date,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[TransactionData]:
        """
        Fetch transactions from the external system.

        Args:
            start_date: Start date for fetch range
            end_date: End date for fetch range
            filters: Optional filters to apply

        Returns:
            List of standardized transaction data
        """
        pass

    @abstractmethod
    async def fetch_transaction_by_id(
        self,
        transaction_id: str,
    ) -> Optional[TransactionData]:
        """
        Fetch a single transaction by ID.

        Args:
            transaction_id: External system transaction ID

        Returns:
            Transaction data if found, None otherwise
        """
        pass

    @abstractmethod
    async def sync_transactions(
        self,
        start_date: date,
        end_date: date,
        batch_size: int = 100,
    ) -> SyncResult:
        """
        Synchronize transactions from external system.

        Args:
            start_date: Start date for sync range
            end_date: End date for sync range
            batch_size: Number of records per batch

        Returns:
            Sync result with counts and any errors
        """
        pass

    @abstractmethod
    async def fetch_customers(
        self,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[CustomerData]:
        """
        Fetch customer data from external system.

        Args:
            filters: Optional filters to apply

        Returns:
            List of standardized customer data
        """
        pass

    @abstractmethod
    async def fetch_products(
        self,
        filters: Optional[Dict[str, Any]] = None,
    ) -> List[ProductData]:
        """
        Fetch product/rate plan data from external system.

        Args:
            filters: Optional filters to apply

        Returns:
            List of standardized product data
        """
        pass

    @abstractmethod
    async def push_journal_entry(
        self,
        journal_entry: Dict[str, Any],
    ) -> Dict[str, Any]:
        """
        Push a journal entry to the external GL system.

        Args:
            journal_entry: Standardized journal entry data

        Returns:
            Result with external system ID and status
        """
        pass

    @abstractmethod
    async def get_journal_entry_status(
        self,
        external_je_id: str,
    ) -> Dict[str, Any]:
        """
        Get status of a pushed journal entry.

        Args:
            external_je_id: External system journal entry ID

        Returns:
            Status information from external system
        """
        pass

    @abstractmethod
    async def get_exchange_rates(
        self,
        currency_codes: List[str],
        rate_date: date,
    ) -> Dict[str, Decimal]:
        """
        Get exchange rates from external system.

        Args:
            currency_codes: List of currency codes to get rates for
            rate_date: Date for which to get rates

        Returns:
            Dictionary mapping currency code to rate
        """
        pass

    def get_connector_name(self) -> str:
        """Get the name of this connector."""
        return self.__class__.__name__

    def _validate_config(self) -> bool:
        """Validate connector configuration."""
        if not self.config.host:
            raise ValueError("Host is required")
        if not self.config.username:
            raise ValueError("Username is required")
        return True

    async def _retry_with_backoff(
        self,
        operation: str,
        func: callable,
        *args,
        **kwargs
    ) -> Any:
        """
        Execute a function with retry and exponential backoff.

        Args:
            operation: Name of operation for logging
            func: Function to execute
            *args, **kwargs: Arguments to pass to function

        Returns:
            Result of the function call
        """
        import asyncio

        max_retries = self.config.retry_count
        base_delay = 1  # seconds

        for attempt in range(max_retries):
            try:
                return await func(*args, **kwargs)
            except Exception as e:
                if attempt == max_retries - 1:
                    raise
                delay = base_delay * (2 ** attempt)
                await asyncio.sleep(delay)

        return None

    def _map_transaction_type(
        self,
        external_type: str,
    ) -> str:
        """
        Map external transaction type to internal type.

        Override this in subclass for system-specific mapping.

        Args:
            external_type: Transaction type from external system

        Returns:
            Standardized transaction type
        """
        type_mapping = {
            "INVOICE": "INVOICE",
            "CREDIT_MEMO": "CREDIT_MEMO",
            "PAYMENT": "PAYMENT",
            "REFUND": "REFUND",
            "ADJUSTMENT": "ADJUSTMENT",
            "AMENDMENT": "AMENDMENT",
            "RENEWAL": "RENEWAL",
            "CANCELLATION": "CANCELLATION",
        }
        return type_mapping.get(external_type.upper(), "OTHER")

    def _map_contract_type(
        self,
        external_type: str,
    ) -> str:
        """
        Map external contract type to internal type.

        Override this in subclass for system-specific mapping.

        Args:
            external_type: Contract type from external system

        Returns:
            Standardized contract type
        """
        type_mapping = {
            "SUBSCRIPTION": "SUBSCRIPTION",
            "ONE_TIME": "ONE_TIME",
            "USAGE": "USAGE",
            "MIXED": "MIXED",
            "SERVICE": "SERVICE",
            "PRODUCT": "PRODUCT",
        }
        return type_mapping.get(external_type.upper(), "OTHER")