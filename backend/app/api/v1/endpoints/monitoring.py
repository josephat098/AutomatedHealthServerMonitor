from collections import defaultdict
from datetime import datetime, timezone
from typing import Dict, List, Literal, Optional
from fastapi import (
    APIRouter,
    Depends,
    HTTPException,
    Query,
    Request,
    WebSocket,
    WebSocketDisconnect,
    status,
)
import jwt
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.rbac import Permission, has_permission
from app.core.security import decode_access_token
from app.database.session import AsyncSessionLocal, get_db
from app.models.alert import Alert, AlertStatus
from app.models.incident import Incident, IncidentStatus
from app.models.metric import ServerMetric
from app.models.server import Server, ServerStatus
from app.models.user import User
from app.schemas.metric import MetricRead, OverviewStats, PollResult, TimeseriesPoint
from app.services.audit_service import AuditService
from app.services.auth_service import AuthService
from app.services.metric_service import MetricService
from app.services.ws_manager import ws_manager

router = APIRouter()


async def _authenticate_ws(websocket: WebSocket, token: Optional[str]) -> Optional[User]:
    raw_token = token
    if not raw_token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

    if not raw_token:
        return None

    try:
        payload = decode_access_token(raw_token)
        sub = payload.get("sub")
        jti = payload.get("jti")
        token_version = payload.get("token_version")
        if not sub or not jti:
            return None
        user_id = int(sub)
    except (jwt.PyJWTError, TypeError, ValueError):
        return None

    async with AsyncSessionLocal() as session:
        if await AuthService.is_token_revoked(session, jti):
            return None
        user = await AuthService.get_user_by_id(session, user_id)
        if not user or not user.is_active:
            return None
        if token_version is not None and token_version != user.token_version:
            return None
        if not has_permission(user.role_name, Permission.MONITORING_READ):
            return None
        return user


@router.websocket("/ws")
async def monitoring_websocket(
    websocket: WebSocket,
    token: Optional[str] = Query(default=None),
):
    """Authenticated real-time telemetry stream for dashboard & monitoring views."""
    user = await _authenticate_ws(websocket, token)
    if not user:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(websocket)
    try:
        await websocket.send_json(
            {
                "type": "connected",
                "user": user.username,
                "timestamp": datetime.now(timezone.utc).isoformat(),
            }
        )
        while True:
            msg = await websocket.receive_text()
            if msg == "ping":
                await websocket.send_json({"type": "pong"})
    except WebSocketDisconnect:
        ws_manager.disconnect(websocket)
    except Exception:
        ws_manager.disconnect(websocket)


@router.get("/overview", response_model=OverviewStats, summary="Monitoring Overview Statistics")
async def get_monitoring_overview(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.MONITORING_READ)),
):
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


@router.get("/latest", response_model=Dict[int, MetricRead], summary="Get latest metrics keyed by server ID")
async def get_latest_all_servers(
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.MONITORING_READ)),
):
    latest = await MetricService.get_latest_by_server(db)
    return {sid: MetricRead.model_validate(metric) for sid, metric in latest.items()}


@router.get("/timeseries", response_model=List[TimeseriesPoint], summary="Aggregate recent telemetry series")
async def get_aggregate_timeseries(
    limit: int = Query(30, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.MONITORING_READ)),
):
    result = await db.execute(
        select(ServerMetric)
        .order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc())
        .limit(limit)
    )
    rows = list(reversed(result.scalars().all()))
    buckets = defaultdict(list)
    for row in rows:
        ts = row.created_at
        if ts.tzinfo is None:
            ts = ts.replace(tzinfo=timezone.utc)
        label = ts.strftime("%H:%M:%S")
        buckets[label].append(row)

    series: List[TimeseriesPoint] = []
    for label, group in buckets.items():
        count = len(group)
        series.append(
            TimeseriesPoint(
                time=label,
                cpu=round(sum(m.cpu_usage_percent for m in group) / count, 2),
                memory=round(sum(m.memory_usage_percent for m in group) / count, 2),
                disk=round(sum(m.disk_usage_percent for m in group) / count, 2),
            )
        )
    return series


@router.post("/{server_id}/poll", response_model=PollResult, summary="Poll live SSH or simulated metrics for a server")
async def poll_server_metrics(
    server_id: int,
    request: Request,
    simulate: bool = Query(False),
    profile: Literal["normal", "warning", "critical"] = Query("normal"),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.SERVERS_TEST)),
):
    server = await db.get(Server, server_id)
    if not server:
        raise HTTPException(status_code=404, detail="Server not found")

    success, message, metric, alerts_triggered = await MetricService.poll_server(
        db,
        server,
        simulate=simulate,
        profile=profile,
    )
    await AuditService.log_event(
        db,
        action="SERVER_METRICS_POLLED",
        resource_type="server",
        resource_id=str(server.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"{message} (alerts_triggered={alerts_triggered})",
    )
    await db.commit()

    return PollResult(
        server_id=server.id,
        success=success,
        status=server.status.value,
        simulated=simulate,
        message=message,
        metric=MetricRead.model_validate(metric) if metric else None,
        alerts_triggered=alerts_triggered,
    )


@router.get("/{server_id}", response_model=MetricRead, summary="Get latest metrics for a server")
async def get_latest_server_metrics(
    server_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.MONITORING_READ)),
):
    query = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc())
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
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.MONITORING_READ)),
):
    query = (
        select(ServerMetric)
        .where(ServerMetric.server_id == server_id)
        .order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc())
        .limit(limit)
    )
    result = await db.execute(query)
    metrics = result.scalars().all()
    return list(reversed(metrics))
