"""
ERP Integrations for the Revenue Recognition Engine.

Provides connectors for:
- Zuora Billing
- Stripe Billing
- Salesforce CPQ
- Oracle Fusion
- SAP S/4HANA
- Workday
"""

from .base import (
    BaseConnector,
    ConnectionConfig,
    TransactionData,
    TransactionLineData,
    CustomerData,
    ProductData,
    SyncResult,
)
from .zuora import ZuoraConnector
from .stripe import StripeConnector

__all__ = [
    "BaseConnector",
    "ConnectionConfig",
    "TransactionData",
    "TransactionLineData",
    "CustomerData",
    "ProductData",
    "SyncResult",
    "ZuoraConnector",
    "StripeConnector",
]