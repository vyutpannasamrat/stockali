"""Health check endpoint."""
import time

from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.database import get_db
from app.core.config import settings

router = APIRouter()

_start_time = time.time()


@router.get("/health")
async def health(db: AsyncSession = Depends(get_db)):
    """
    Health check endpoint.
    Returns service status and database connectivity.
    """
    db_ok = False
    db_version = None
    postgis_version = None

    try:
        result = await db.execute(text("SELECT version()"))
        db_version = result.scalar()

        result = await db.execute(text("SELECT PostGIS_version()"))
        postgis_version = result.scalar()
        db_ok = True
    except Exception as e:
        db_version = str(e)

    uptime_seconds = round(time.time() - _start_time, 1)

    return {
        "status": "healthy" if db_ok else "degraded",
        "service": "stockali-backend",
        "version": "0.1.0",
        "environment": settings.environment,
        "uptime_seconds": uptime_seconds,
        "database": {
            "connected": db_ok,
            "version": db_version,
            "postgis": postgis_version,
        },
        "data_note": "[SYNTHETIC] All data is synthetically generated for research purposes.",
    }
