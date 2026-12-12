import csv
from datetime import datetime, timedelta, timezone
import html
import io
from typing import Dict, List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Response
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.rbac import Permission
from app.database.session import get_db
from app.models.alert import Alert, AlertSeverity, AlertStatus
from app.models.incident import Incident, IncidentStatus
from app.models.metric import ServerMetric
from app.models.server import Server, ServerStatus
from app.models.user import User

router = APIRouter()


def _ensure_utc(dt: datetime) -> datetime:
    if dt.tzinfo is None:
        return dt.replace(tzinfo=timezone.utc)
    return dt


def _format_period_label(hours: int) -> str:
    if hours == 24:
        return "Last 24 Hours"
    if hours == 168:
        return "Last 7 Days"
    if hours == 720:
        return "Last 30 Days"
    return f"Last {hours} Hours"


@router.get("/summary", summary="System Health & SLA Report Summary")
async def get_report_summary(
    hours: int = Query(24, ge=1, le=720),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.REPORTS_READ)),
):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)

    servers = list((await db.execute(select(Server).order_by(Server.id.asc()))).scalars().all())
    total_servers = len(servers)
    offline_servers = sum(1 for s in servers if s.status == ServerStatus.OFFLINE)

    metrics = list(
        (
            await db.execute(
                select(ServerMetric)
                .where(ServerMetric.created_at >= cutoff)
                .order_by(ServerMetric.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    total_metrics_all = await db.scalar(select(func.count(ServerMetric.id))) or 0

    alerts_in_window = list(
        (await db.execute(select(Alert).where(Alert.created_at >= cutoff))).scalars().all()
    )
    total_alerts = len(alerts_in_window)
    critical_alerts = sum(1 for a in alerts_in_window if a.severity == AlertSeverity.CRITICAL)
    warning_alerts = sum(1 for a in alerts_in_window if a.severity == AlertSeverity.WARNING)
    resolved_alerts = sum(1 for a in alerts_in_window if a.status == AlertStatus.RESOLVED)

    all_incidents = list((await db.execute(select(Incident))).scalars().all())
    open_incidents = sum(
        1 for inc in all_incidents if inc.status not in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED)
    )
    resolved_incidents = [
        inc
        for inc in all_incidents
        if inc.resolved_at is not None and _ensure_utc(inc.created_at) >= cutoff
    ]

    if resolved_incidents:
        recovery_minutes = [
            max(0.0, (_ensure_utc(inc.resolved_at) - _ensure_utc(inc.created_at)).total_seconds() / 60.0)  # type: ignore[arg-type]
            for inc in resolved_incidents
        ]
        mttr_minutes = round(sum(recovery_minutes) / len(recovery_minutes), 2)
    else:
        mttr_minutes = 0.0

    # Aggregate metrics per server
    metrics_by_server: Dict[int, List[ServerMetric]] = {}
    for m in metrics:
        metrics_by_server.setdefault(m.server_id, []).append(m)

    active_alerts_by_server: Dict[int, int] = {}
    for a in alerts_in_window:
        if a.status in (AlertStatus.ACTIVE, AlertStatus.ACKNOWLEDGED):
            active_alerts_by_server[a.server_id] = active_alerts_by_server.get(a.server_id, 0) + 1

    server_breakdown = []
    for srv in servers:
        srv_metrics = metrics_by_server.get(srv.id, [])
        cnt = len(srv_metrics)
        avg_cpu = round(sum(m.cpu_usage_percent for m in srv_metrics) / cnt, 2) if cnt else 0.0
        avg_mem = round(sum(m.memory_usage_percent for m in srv_metrics) / cnt, 2) if cnt else 0.0
        avg_disk = round(sum(m.disk_usage_percent for m in srv_metrics) / cnt, 2) if cnt else 0.0
        srv_uptime = 0.0 if srv.status == ServerStatus.OFFLINE else (
            99.5 if active_alerts_by_server.get(srv.id, 0) > 0 else 100.0
        )
        server_breakdown.append(
            {
                "server_id": srv.id,
                "name": srv.name,
                "hostname": srv.hostname,
                "status": srv.status.value,
                "checks_count": cnt,
                "avg_cpu_percent": avg_cpu,
                "avg_memory_percent": avg_mem,
                "avg_disk_percent": avg_disk,
                "active_alerts": active_alerts_by_server.get(srv.id, 0),
                "uptime_percentage": srv_uptime,
            }
        )

    if server_breakdown:
        availability = round(
            sum(s["uptime_percentage"] for s in server_breakdown) / len(server_breakdown),
            2,
        )
    else:
        availability = 100.0

    return {
        "report_period": _format_period_label(hours),
        "hours": hours,
        "average_uptime_percentage": availability,
        "total_servers": total_servers,
        "total_outages": offline_servers,
        "total_alerts": total_alerts,
        "critical_alerts": critical_alerts,
        "warning_alerts": warning_alerts,
        "resolved_alerts": resolved_alerts,
        "open_incidents": open_incidents,
        "resolved_incidents": len(resolved_incidents),
        "mean_time_to_recovery_minutes": mttr_minutes,
        "total_metrics_collected": len(metrics) if metrics else total_metrics_all,
        "window_metrics_collected": len(metrics),
        "servers": server_breakdown,
    }


@router.get("/export", summary="Export monitoring logs and SLA reports (CSV/JSON/HTML)")
async def export_report(
    format: str = "json",
    hours: int = Query(24, ge=1, le=720),
    server_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.REPORTS_EXPORT)),
):
    cutoff = datetime.now(timezone.utc) - timedelta(hours=hours)
    query = (
        select(ServerMetric, Server.name)
        .join(Server, ServerMetric.server_id == Server.id)
        .where(ServerMetric.created_at >= cutoff)
    )
    if server_id is not None:
        query = query.where(ServerMetric.server_id == server_id)

    rows = (
        await db.execute(query.order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc()).limit(500))
    ).all()

    fmt = format.lower()
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow([
            "id",
            "server_id",
            "server_name",
            "created_at",
            "cpu_usage_percent",
            "load_avg_1m",
            "memory_usage_percent",
            "disk_usage_percent",
            "network_rx_bytes",
            "network_tx_bytes",
            "uptime_seconds",
        ])
        for row, server_name in rows:
            writer.writerow([
                row.id,
                row.server_id,
                server_name,
                row.created_at.isoformat(),
                row.cpu_usage_percent,
                row.load_avg_1m if row.load_avg_1m is not None else "",
                row.memory_usage_percent,
                row.disk_usage_percent,
                row.network_rx_bytes or 0.0,
                row.network_tx_bytes or 0.0,
                row.uptime_seconds or 0,
            ])
        return Response(
            content=buf.getvalue(),
            media_type="text/csv",
            headers={"Content-Disposition": 'attachment; filename="health-report-latest.csv"'},
        )

    if fmt == "html":
        row_html = "\n".join(
            f"<tr><td>{r.id}</td><td>{html.escape(srv_name)} (#{r.server_id})</td>"
            f"<td>{html.escape(r.created_at.isoformat())}</td>"
            f"<td>{r.cpu_usage_percent:.2f}%</td>"
            f"<td>{r.memory_usage_percent:.2f}%</td>"
            f"<td>{r.disk_usage_percent:.2f}%</td>"
            f"<td>{r.uptime_seconds or 0}s</td></tr>"
            for r, srv_name in rows
        )
        doc = f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8" />
<title>Server Health Monitor Report ({html.escape(_format_period_label(hours))})</title>
<style>
  body {{ font-family: system-ui, -apple-system, sans-serif; margin: 24px; color: #0f172a; }}
  h1 {{ margin-bottom: 4px; }}
  p.meta {{ color: #475569; margin-top: 0; }}
  table {{ width: 100%; border-collapse: collapse; margin-top: 16px; font-size: 13px; }}
  th, td {{ border: 1px solid #cbd5e1; padding: 8px 10px; text-align: left; }}
  th {{ background: #f1f5f9; }}
</style>
</head>
<body>
  <h1>Automated Remote Server Health Monitor — SLA &amp; Telemetry Report</h1>
  <p class="meta">Period: {html.escape(_format_period_label(hours))} | Samples: {len(rows)} | Generated UTC: {datetime.now(timezone.utc).isoformat()}</p>
  <table>
    <thead>
      <tr><th>ID</th><th>Server</th><th>Timestamp</th><th>CPU</th><th>Memory</th><th>Disk</th><th>Uptime</th></tr>
    </thead>
    <tbody>{row_html or '<tr><td colspan="7">No telemetry samples recorded in window.</td></tr>'}</tbody>
  </table>
</body>
</html>"""
        return Response(
            content=doc,
            media_type="text/html; charset=utf-8",
            headers={"Content-Disposition": 'attachment; filename="health-report-latest.html"'},
        )

    if fmt != "json":
        raise HTTPException(status_code=400, detail="Unsupported export format. Use json, csv, or html.")

    return {
        "status": "ready",
        "format": "json",
        "period": _format_period_label(hours),
        "count": len(rows),
        "metrics": [
            {
                "id": r.id,
                "server_id": r.server_id,
                "server_name": srv_name,
                "created_at": r.created_at.isoformat(),
                "cpu_usage_percent": r.cpu_usage_percent,
                "load_avg_1m": r.load_avg_1m,
                "memory_usage_percent": r.memory_usage_percent,
                "disk_usage_percent": r.disk_usage_percent,
                "network_rx_bytes": r.network_rx_bytes,
                "network_tx_bytes": r.network_tx_bytes,
                "uptime_seconds": r.uptime_seconds,
            }
            for r, srv_name in rows
        ],
    }
