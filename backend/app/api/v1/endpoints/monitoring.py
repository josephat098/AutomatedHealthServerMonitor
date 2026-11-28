from typing import List
from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func

from app.database.session import get_db
from app.models.server import Server, ServerStatus
from app.models.metric import ServerMetric
from app.models.alert import Alert, AlertStatus
from app.models.incident import Incident, IncidentStatus
from app.schemas.metric import MetricRead, OverviewStats

router = APIRouter()


@router.get("/overview", response_model=OverviewStats, summary="Monitoring Overview Statistics")
async def get_monitoring_overview(db: AsyncSession = Depends(get_db)):
    """
    Returns aggregated counts of online/offline servers, active alerts, and open incidents.
    """
    total = await db.scalar(select(func.count(Server.id))) or 0
    online = await db.scalar(select(func.count(Server.id)).where(Server.status == ServerStatus.ONLINE)) or 0
    offline = await db.scalar(select(func.count(Server.id)).where(Server.status == ServerStatus.OFFLINE)) or 0
    warning = await db.scalar(select(func.count(Server.id)).where(Server.status == ServerStatus.WARNING)) or 0
    critical = await db.scalar(select(func.count(Server.id)).where(Server.status == ServerStatus.CRITICAL)) or 0
    
    active_alerts = await db.scalar(select(func.count(Alert.id)).where(Alert.status == AlertStatus.ACTIVE)) or 0
    open_incidents = await db.scalar(select(func.count(Incident.id)).where(Incident.status == IncidentStatus.OPEN)) or 0

    return OverviewStats(
        total_servers=total,
        online_servers=online,
        offline_servers=offline,
        warning_servers=warning,
        critical_servers=critical,
        active_alerts=active_alerts,
        open_incidents=open_incidents,
    )


@router.get("/{server_id}", response_model=MetricRead, summary="Get latest metrics for a server")
async def get_latest_server_metrics(server_id: int, db: AsyncSession = Depends(get_db)):
    query = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .order_by(ServerMetric.created_at.desc())
        .limit(1)
    )
    result = await db.execute(query)
    metric = result.scalars().first()
    if not metric:
        raise HTTPException(status_code=404, detail="No metrics recorded yet for this server")
    return metric


@router.get("/{server_id}/history", response_model=List[MetricRead], summary="Get historical metrics for a server")
async def get_server_metrics_history(
    server_id: int,
    limit: int = Query(50, ge=1, le=500),
    db: AsyncSession = Depends(get_db)
):
    query = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .order_by(ServerMetric.created_at.desc())
        .limit(limit)
    )
    result = await db.execute(query)
    metrics = result.scalars().all()
    return list(reversed(metrics))
