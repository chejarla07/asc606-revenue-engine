"""
AI Layer for the Revenue Recognition Engine.

Provides:
- POB disaggregation using Claude
- SSP regression analysis
- Anomaly detection
- Deal preview simulations
"""

from .pob_disaggregation import POBDisaggregator
from .ssp_regression import SSPRegressor
from .anomaly_detection import AnomalyDetector
from .deal_preview import DealPreviewEngine

__all__ = [
    "POBDisaggregator",
    "SSPRegressor",
    "AnomalyDetector",
    "DealPreviewEngine",
]