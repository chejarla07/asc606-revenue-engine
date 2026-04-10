"""
Health check API routes.
"""

from datetime import datetime

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession

from ..database import db_manager
from ..config import settings

router = APIRouter()


@router.get("")
async def health_check():
    """
    Health check endpoint for load balancers and monitoring.

    Returns:
        Health status with database connectivity check
    """
    db_healthy = await db_manager.health_check()

    return {
        "status": "healthy" if db_healthy else "degraded",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": "connected" if db_healthy else "disconnected",
        "timestamp": datetime.utcnow().isoformat(),
    }


@router.get("/ready")
async def readiness_check():
    """
    Readiness check for Kubernetes.

    Returns 200 only if all dependencies are healthy.
    """
    checks = {
        "database": await db_manager.health_check(),
    }

    all_healthy = all(checks.values())

    if not all_healthy:
        from fastapi import HTTPException
        raise HTTPException(
            status_code=503,
            detail={
                "status": "not_ready",
                "checks": checks,
            }
        )

    return {
        "status": "ready",
        "checks": checks,
    }


@router.get("/live")
async def liveness_check():
    """
    Liveness check for Kubernetes.

    Returns 200 if the application is running.
    """
    return {"status": "alive"}