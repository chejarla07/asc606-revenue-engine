"""
Tenant Middleware for Multi-tenancy.
Sets tenant context for Row-Level Security (RLS).
"""

import logging
from typing import Callable
from uuid import UUID

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..config import settings

logger = logging.getLogger(__name__)


class TenantMiddleware(BaseHTTPMiddleware):
    """
    Middleware to extract tenant context from requests.
    Sets tenant_id for Row-Level Security policies.
    """

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Extract tenant context and add to request state."""
        # Get tenant ID from header
        tenant_id = request.headers.get("X-Tenant-ID")

        if tenant_id:
            try:
                # Validate UUID format
                tenant_uuid = UUID(tenant_id)
                request.state.tenant_id = tenant_uuid
            except ValueError:
                logger.warning(f"Invalid tenant ID format: {tenant_id}")
                request.state.tenant_id = None
        else:
            # Use default tenant for internal requests
            request.state.tenant_id = UUID(settings.default_tenant_id)

        # Continue processing request
        response = await call_next(request)
        return response