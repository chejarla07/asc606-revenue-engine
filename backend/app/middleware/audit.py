"""
Audit Middleware for Request Logging.
Logs all API requests for security and compliance.
"""

import json
import logging
import time
from typing import Callable
from uuid import UUID, uuid4

from fastapi import Request, Response
from starlette.middleware.base import BaseHTTPMiddleware

from ..config import settings

logger = logging.getLogger(__name__)


class AuditMiddleware(BaseHTTPMiddleware):
    """
    Middleware to audit log all requests.
    Records request method, path, status, duration, and user.
    """

    # Paths to exclude from audit logging
    EXCLUDE_PATHS = {
        "/health",
        "/",
        "/docs",
        "/openapi.json",
        "/redoc",
        "/favicon.ico",
    }

    # Sensitive fields to mask in logs
    SENSITIVE_FIELDS = {
        "password",
        "hashed_password",
        "secret_key",
        "api_key",
        "token",
        "authorization",
    }

    async def dispatch(self, request: Request, call_next: Callable) -> Response:
        """Log request and response details."""
        # Skip audit for excluded paths
        if request.url.path in self.EXCLUDE_PATHS:
            return await call_next(request)

        # Generate request ID
        request_id = str(uuid4())
        request.state.request_id = request_id

        # Record start time
        start_time = time.time()

        # Get request details
        method = request.method
        path = request.url.path
        query_params = dict(request.query_params)
        tenant_id = getattr(request.state, "tenant_id", None)
        user_id = getattr(request.state, "user_id", None)

        # Log request
        logger.info(
            json.dumps({
                "event": "request_start",
                "request_id": request_id,
                "method": method,
                "path": path,
                "query_params": self._mask_sensitive(query_params),
                "tenant_id": str(tenant_id) if tenant_id else None,
                "user_id": str(user_id) if user_id else None,
                "client_ip": self._get_client_ip(request),
            })
        )

        # Process request
        response = await call_next(request)

        # Calculate duration
        duration_ms = (time.time() - start_time) * 1000

        # Log response
        logger.info(
            json.dumps({
                "event": "request_end",
                "request_id": request_id,
                "method": method,
                "path": path,
                "status_code": response.status_code,
                "duration_ms": round(duration_ms, 2),
                "tenant_id": str(tenant_id) if tenant_id else None,
                "user_id": str(user_id) if user_id else None,
            })
        )

        # Add request ID to response headers
        response.headers["X-Request-ID"] = request_id

        return response

    def _get_client_ip(self, request: Request) -> str:
        """Extract client IP from request."""
        forwarded = request.headers.get("X-Forwarded-For")
        if forwarded:
            return forwarded.split(",")[0].strip()
        return request.client.host if request.client else "unknown"

    def _mask_sensitive(self, data: dict) -> dict:
        """Mask sensitive fields in logs."""
        if not isinstance(data, dict):
            return data

        masked = {}
        for key, value in data.items():
            if key.lower() in self.SENSITIVE_FIELDS:
                masked[key] = "***MASKED***"
            else:
                masked[key] = value
        return masked