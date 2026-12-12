from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import text

from app.core.config import settings
from app.database.session import get_db
from app.schemas.health import HealthCheckResponse

router = APIRouter()


@router.get("", response_model=HealthCheckResponse, summary="System Health and Status Check")
async def get_health_status(db: AsyncSession = Depends(get_db)):
    """
    Returns the operational status of the Server Health Monitor backend,
    including database connectivity, active database dialect, and runtime environment info.
    """
    db_status = "operational"
    try:
        await db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"unreachable: {str(exc)}"

    return HealthCheckResponse(
        status="healthy" if "operational" in db_status else "degraded",
        app_name=settings.APP_NAME,
        version=settings.APP_VERSION,
        environment=settings.APP_ENV,
        timestamp=datetime.now(timezone.utc),
        services={
            "database": db_status,
            "database_dialect": settings.database_dialect,
            "ssh_engine": "operational",
            "alert_engine": "operational",
            "api": "operational",
        },
    )
