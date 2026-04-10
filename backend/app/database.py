"""
Async database configuration with SQLAlchemy 2.0.
Supports multi-tenant Row-Level Security (RLS).
"""

from contextlib import asynccontextmanager
from typing import AsyncGenerator, Optional
from uuid import UUID

from sqlalchemy import event, text
from sqlalchemy.ext.asyncio import (
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)
from sqlalchemy.pool import NullPool

from .config import settings
from .models.base import Base  # Import from models.base


# Create async engine
engine = create_async_engine(
    settings.database_url,
    echo=settings.database_echo,
    pool_size=settings.database_pool_size,
    max_overflow=settings.database_max_overflow,
    pool_pre_ping=True,
    pool_recycle=3600,
)

# Use NullPool for tests to avoid connection issues
if settings.environment == "test":
    engine = create_async_engine(
        settings.database_url,
        echo=settings.database_echo,
        poolclass=NullPool,
    )

# Create async session factory
async_session_factory = async_sessionmaker(
    engine,
    class_=AsyncSession,
    expire_on_commit=False,
    autocommit=False,
    autoflush=False,
)


async def get_session() -> AsyncGenerator[AsyncSession, None]:
    """
    Dependency injection for FastAPI endpoints.
    Yields an async session with automatic cleanup.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise
        finally:
            await session.close()


@asynccontextmanager
async def get_session_context() -> AsyncGenerator[AsyncSession, None]:
    """
    Context manager for async sessions.
    Use for background tasks or non-FastAPI contexts.
    """
    async with async_session_factory() as session:
        try:
            yield session
            await session.commit()
        except Exception:
            await session.rollback()
            raise


async def set_tenant_context(session: AsyncSession, tenant_id: UUID) -> None:
    """
    Set the tenant context for Row-Level Security.
    This must be called at the start of each request.

    Args:
        session: Database session
        tenant_id: UUID of the current tenant
    """
    await session.execute(
        f"SET app.current_tenant = '{tenant_id}'"
    )


async def clear_tenant_context(session: AsyncSession) -> None:
    """Clear the tenant context."""
    await session.execute("RESET app.current_tenant")


class DatabaseManager:
    """
    Database manager for handling connections and migrations.
    """

    def __init__(self):
        self.engine = engine
        self.session_factory = async_session_factory

    async def create_tables(self) -> None:
        """Create all tables (for development/testing only)."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.create_all)

    async def drop_tables(self) -> None:
        """Drop all tables (for testing only)."""
        async with self.engine.begin() as conn:
            await conn.run_sync(Base.metadata.drop_all)

    async def close(self) -> None:
        """Close all connections."""
        await self.engine.dispose()

    async def health_check(self) -> bool:
        """Check database connectivity."""
        try:
            async with self.engine.connect() as conn:
                await conn.execute(text("SELECT 1"))
            return True
        except Exception:
            return False


# Global database manager instance
db_manager = DatabaseManager()


# Event listener to set tenant context for each connection
@event.listens_for(engine.sync_engine, "connect")
def set_default_search_path(dbapi_conn, connection_record):
    """
    Set default search path and prepare for RLS on each connection.
    This ensures proper tenant isolation.
    Only applies to PostgreSQL - SQLite is skipped.
    """
    # Skip for SQLite (no schemas or PL/pgSQL functions)
    if "sqlite" in str(engine.url):
        return

    cursor = dbapi_conn.cursor()
    try:
        # Create the app schema if it doesn't exist
        cursor.execute("CREATE SCHEMA IF NOT EXISTS app")
        # Set default search path
        cursor.execute("SET search_path TO public, app")
        # Create the tenant context function if it doesn't exist
        cursor.execute("""
            CREATE OR REPLACE FUNCTION current_tenant_id()
            RETURNS UUID AS $$
            BEGIN
                RETURN NULLIF(current_setting('app.current_tenant', TRUE), '')::UUID;
            END;
            $$ LANGUAGE plpgsql STABLE;
        """)
        dbapi_conn.commit()
    except Exception:
        dbapi_conn.rollback()
    finally:
        cursor.close()