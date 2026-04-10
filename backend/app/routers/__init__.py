"""API routers for the Revenue Recognition Engine."""

from fastapi import APIRouter

from .health import router as health_router
from .contracts import router as contracts_router
from .admin import router as admin_router
from .policy import router as policy_router
from .transactions import router as transactions_router
from .recognition import router as recognition_router
from .reports import router as reports_router

# Main API router
api_router = APIRouter()

# Include all routers
api_router.include_router(health_router, prefix="/health", tags=["Health"])
api_router.include_router(contracts_router, prefix="/contracts", tags=["Revenue Contracts"])
api_router.include_router(admin_router, prefix="/admin", tags=["Administration"])
api_router.include_router(policy_router, prefix="/policy", tags=["Policy Configuration"])
api_router.include_router(transactions_router, prefix="/transactions", tags=["Transactions"])
api_router.include_router(recognition_router, prefix="/recognition", tags=["Revenue Recognition"])
api_router.include_router(reports_router, prefix="/reports", tags=["Reports"])

# Additional routers will be added as modules are implemented:
# api_router.include_router(integrations_router, prefix="/integrations", tags=["Integrations"])

__all__ = ["api_router"]