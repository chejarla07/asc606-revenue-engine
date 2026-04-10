"""
ASC 606 Revenue Recognition Engine - FastAPI Application
==========================================================

Production-grade Revenue Recognition Engine following ASC 606/IFRS 15 standards.
Supports multi-tenancy, 10M+ contracts, and complete audit trail.
"""

from contextlib import asynccontextmanager
from datetime import datetime
from pathlib import Path
from typing import AsyncGenerator

from fastapi import FastAPI, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.middleware.gzip import GZipMiddleware
from fastapi.responses import JSONResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from .config import settings
from .database import db_manager
from .middleware.tenant import TenantMiddleware
from .middleware.audit import AuditMiddleware


@asynccontextmanager
async def lifespan(app: FastAPI) -> AsyncGenerator[None, None]:
    """Application lifespan manager for startup/shutdown."""
    # Startup
    await db_manager.create_tables()
    print(f"[{datetime.utcnow()}] Application started - {settings.app_name} v{settings.app_version}")

    yield

    # Shutdown
    await db_manager.close()
    print(f"[{datetime.utcnow()}] Application shutdown complete")


# Create FastAPI application
app = FastAPI(
    title=settings.app_name,
    description="""
    ASC 606 Revenue Recognition Engine

    A production-grade revenue recognition system following ASC 606/IFRS 15 standards.

    ## Features

    * **Revenue Contract Grouping** - Automatic grouping of transactions into revenue contracts
    * **Performance Obligation Identification** - Identify distinct POBs from contract lines
    * **Standalone Selling Price (SSP)** - SSP catalog, analyzer, and allocation engine
    * **Variable Consideration** - VC estimation, constraint, and allocation
    * **Revenue Allocation** - Proportional, residual, and second-level allocation
    * **Revenue Recognition** - 6 recognition methods (straight-line, PIT, milestone, usage, etc.)
    * **Contract Modifications** - Prospective, cumulative catch-up, retrospective methods
    * **Holds & Approvals** - Workflow management with multi-level approvals
    * **Journal Entry Generation** - Automated JE creation and GL transfer
    * **Reporting** - 60+ reports including disclosures

    ## Multi-tenancy

    All endpoints support multi-tenancy via the `X-Tenant-ID` header.

    ## Authentication

    JWT-based authentication with role-based access control (RBAC).
    """,
    version=settings.app_version,
    docs_url=settings.docs_url,
    openapi_url=settings.openapi_url,
    lifespan=lifespan,
)

# Add CORS middleware
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins,
    allow_credentials=settings.cors_allow_credentials,
    allow_methods=settings.cors_allow_methods,
    allow_headers=settings.cors_allow_headers,
)

# Add GZip compression
app.add_middleware(GZipMiddleware, minimum_size=1000)

# Add tenant middleware (sets tenant context for RLS)
app.add_middleware(TenantMiddleware)

# Add audit middleware (logs all requests)
if settings.audit_enabled:
    app.add_middleware(AuditMiddleware)


# Exception handlers
@app.exception_handler(Exception)
async def global_exception_handler(request: Request, exc: Exception) -> JSONResponse:
    """Global exception handler for unhandled exceptions."""
    return JSONResponse(
        status_code=500,
        content={
            "detail": "Internal server error",
            "error": str(exc) if settings.debug else "An unexpected error occurred",
        },
    )


# Health check endpoint
@app.get("/health", tags=["Health"])
async def health_check() -> dict:
    """Health check endpoint for load balancers and monitoring."""
    db_healthy = await db_manager.health_check()
    return {
        "status": "healthy" if db_healthy else "degraded",
        "app_name": settings.app_name,
        "version": settings.app_version,
        "environment": settings.environment,
        "database": "connected" if db_healthy else "disconnected",
        "timestamp": datetime.utcnow().isoformat(),
    }


# Root endpoint
@app.get("/", tags=["Root"])
async def root() -> dict:
    """Root endpoint with API information."""
    return {
        "name": settings.app_name,
        "version": settings.app_version,
        "description": "ASC 606 Revenue Recognition Engine",
        "docs_url": settings.docs_url,
        "openapi_url": settings.openapi_url,
    }


# Include routers
from app.routers import api_router

app.include_router(api_router, prefix=settings.api_v1_prefix)

# Serve frontend static files in production
# Check if frontend dist directory exists
FRONTEND_DIST = Path(__file__).parent.parent.parent / "frontend" / "dist"

if FRONTEND_DIST.exists():
    # Mount static assets
    app.mount("/assets", StaticFiles(directory=FRONTEND_DIST / "assets"), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def serve_spa(full_path: str):
        """
        Serve the React SPA for all non-API routes.
        This enables client-side routing.
        """
        # Check if requesting a static file
        file_path = FRONTEND_DIST / full_path
        if file_path.exists() and file_path.is_file():
            return FileResponse(file_path)
        # Return index.html for SPA routing
        return FileResponse(FRONTEND_DIST / "index.html")


if __name__ == "__main__":
    import uvicorn

    uvicorn.run(
        "app.main:app",
        host="0.0.0.0",
        port=8000,
        reload=settings.debug,
    )