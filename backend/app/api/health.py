"""Operational health checks."""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.db.session import get_db

router = APIRouter(tags=["Health"])
_settings = get_settings()


@router.get("/health", summary="Liveness and database connectivity")
@router.get(
    "/api/health",
    summary="Liveness and database connectivity",
    include_in_schema=False,
)
async def health(session: Annotated[AsyncSession, Depends(get_db)]) -> dict[str, str]:
    try:
        await session.execute(text("SELECT 1"))
    except SQLAlchemyError as exc:
        raise HTTPException(
            status_code=status.HTTP_503_SERVICE_UNAVAILABLE,
            detail="Database is unavailable.",
        ) from exc

    return {
        "status": "ok",
        "database": "connected",
        "environment": _settings.environment,
        "version": _settings.app_version,
    }
