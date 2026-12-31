"""Health and readiness check endpoints."""

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.core.database import get_db

router = APIRouter()


@router.get("/health", summary="Liveness health check")
async def health_check() -> dict[str, str]:
    """Return API liveness status and version."""
    return {
        "status": "ok",
        "service": "agentproof-api",
        "version": settings.app_version,
    }


@router.get("/health/ready", summary="Database readiness check")
async def readiness_check(db: AsyncSession = Depends(get_db)) -> dict[str, str]:
    """Verify PostgreSQL connectivity via SELECT 1."""
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable.",
        ) from exc
    return {"status": "ready", "database": "connected"}
