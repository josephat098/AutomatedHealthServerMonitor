"""
Metrics Recording, Live SSH Polling, and Processing Service
"""
import asyncio
from datetime import datetime, timezone
import logging
import random
from typing import Dict, List, Optional, Tuple
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import settings
from app.models.metric import ServerMetric
from app.models.server import AuthType, Server, ServerStatus
from app.monitoring.collector import MetricsCollector
from app.monitoring.ssh_client import SecureSSHClient
from app.services.alert_service import AlertService
from app.services.server_service import ServerService
from app.services.ws_manager import ws_manager

logger = logging.getLogger(__name__)


def _sync_collect_metrics(
    server_id: int,
    hostname: str,
    port: int,
    username: str,
    auth_type: AuthType,
    credential: Optional[str],
    passphrase: Optional[str],
) -> Tuple[Optional[ServerMetric], Optional[str]]:
    """Connects over SSH in a worker thread and collects ServerMetric telemetry."""
    client = SecureSSHClient(
        hostname=hostname,
        port=port,
        username=username,
        timeout=settings.SSH_CONNECTION_TIMEOUT_SECONDS,
        strict_host_key=settings.SSH_STRICT_HOST_KEY_CHECKING,
    )
    try:
        with client:
            if auth_type == AuthType.SSH_KEY:
                client.connect(private_key_str=credential, passphrase=passphrase)
            else:
                client.connect(password=credential)
            metric = MetricsCollector(client).collect(server_id)
            if metric is None:
                return None, "SSH connected, but metric collection returned no data"
            return metric, None
    except Exception as exc:
        return None, str(exc)


def _build_simulated_metric(server_id: int, profile: str = "normal") -> ServerMetric:
    """Generates bounded telemetry samples for MVP demo/threshold verification without a VPS."""
    if profile == "critical":
        cpu = round(random.uniform(91.5, 98.5), 2)
        mem_pct = round(random.uniform(95.2, 98.8), 2)
        disk_pct = round(random.uniform(90.5, 95.0), 2)
    elif profile == "warning":
        cpu = round(random.uniform(76.5, 86.0), 2)
        mem_pct = round(random.uniform(81.0, 88.0), 2)
        disk_pct = round(random.uniform(81.0, 87.0), 2)
    else:
        cpu = round(random.uniform(14.0, 42.0), 2)
        mem_pct = round(random.uniform(35.0, 62.0), 2)
        disk_pct = round(random.uniform(28.0, 58.0), 2)

    mem_total = 8192.0
    mem_used = round(mem_total * (mem_pct / 100.0), 2)
    mem_free = round(mem_total - mem_used, 2)

    disk_total = 100.0
    disk_used = round(disk_total * (disk_pct / 100.0), 2)
    disk_free = round(disk_total - disk_used, 2)

    top_procs = (
        "USER       PID %CPU %MEM COMMAND\n"
        f"www-data  1421 {round(cpu * 0.45, 1)}  4.2 nginx: worker process\n"
        f"postgres  1108 {round(cpu * 0.25, 1)}  8.1 postgres: writer process\n"
        "monitor    812  1.2  0.8 sshd: monitor@pts/0"
    )

    return ServerMetric(
        server_id=server_id,
        cpu_usage_percent=cpu,
        cpu_cores=4,
        load_avg_1m=round(cpu / 25.0, 2),
        load_avg_5m=round(cpu / 28.0, 2),
        load_avg_15m=round(cpu / 30.0, 2),
        memory_total_mb=mem_total,
        memory_used_mb=mem_used,
        memory_free_mb=mem_free,
        memory_usage_percent=mem_pct,
        disk_total_gb=disk_total,
        disk_used_gb=disk_used,
        disk_free_gb=disk_free,
        disk_usage_percent=disk_pct,
        network_rx_bytes=float(random.randint(12_000_000, 95_000_000)),
        network_tx_bytes=float(random.randint(8_000_000, 64_000_000)),
        uptime_seconds=86400 * 4 + 3600,
        os_name="Ubuntu 22.04.4 LTS (Simulated)",
        kernel_version="6.1.0-simulated-amd64",
        running_processes_count=random.randint(92, 148),
        top_processes_snapshot=top_procs,
    )


async def _broadcast_poll_event(
    server: Server,
    success: bool,
    metric: Optional[ServerMetric],
    alerts_triggered: int,
) -> None:
    try:
        await ws_manager.broadcast_json(
            {
                "type": "telemetry_update",
                "server_id": server.id,
                "server_name": server.name,
                "status": server.status.value,
                "success": success,
                "alerts_triggered": alerts_triggered,
                "timestamp": datetime.now(timezone.utc).isoformat(),
                "metric": {
                    "cpu_usage_percent": metric.cpu_usage_percent,
                    "memory_usage_percent": metric.memory_usage_percent,
                    "disk_usage_percent": metric.disk_usage_percent,
                    "uptime_seconds": metric.uptime_seconds,
                }
                if metric
                else None,
            }
        )
    except Exception as exc:
        logger.debug("WebSocket broadcast skipped: %s", exc)


class MetricService:
    @staticmethod
    async def record_metrics(db: AsyncSession, metric: ServerMetric) -> ServerMetric:
        db.add(metric)
        await db.commit()
        await db.refresh(metric)
        return metric

    @staticmethod
    async def get_recent_metrics(db: AsyncSession, server_id: int, count: int = 50) -> List[ServerMetric]:
        query = (
            select(ServerMetric)
            .where(ServerMetric.server_id == server_id)
            .order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc())
            .limit(count)
        )
        result = await db.execute(query)
        return list(result.scalars().all())

    @staticmethod
    async def get_latest_by_server(db: AsyncSession) -> Dict[int, ServerMetric]:
        result = await db.execute(
            select(ServerMetric).order_by(ServerMetric.created_at.desc(), ServerMetric.id.desc()).limit(500)
        )
        latest: Dict[int, ServerMetric] = {}
        for item in result.scalars().all():
            if item.server_id not in latest:
                latest[item.server_id] = item
        return latest

    @staticmethod
    async def poll_server(
        db: AsyncSession,
        server: Server,
        simulate: bool = False,
        profile: str = "normal",
    ) -> Tuple[bool, str, Optional[ServerMetric], int]:
        now = datetime.now(timezone.utc)
        server.last_check_at = now

        if simulate:
            metric = _build_simulated_metric(server.id, profile=profile)
            db.add(metric)
            server.last_error = None
            await db.flush()
            alerts = await AlertService.evaluate_thresholds(
                db,
                server_id=server.id,
                cpu_usage=metric.cpu_usage_percent,
                memory_usage=metric.memory_usage_percent,
                disk_usage=metric.disk_usage_percent,
            )
            await db.refresh(metric)
            await _broadcast_poll_event(server, True, metric, len(alerts))
            return True, f"Simulated {profile} telemetry collected for '{server.name}'", metric, len(alerts)

        try:
            credential, passphrase = ServerService.decrypt_server_credentials(server)
        except ValueError as exc:
            server.status = ServerStatus.OFFLINE
            server.last_error = str(exc)
            await db.flush()
            await _broadcast_poll_event(server, False, None, 0)
            return False, str(exc), None, 0

        if not credential:
            msg = f"No {server.auth_type.value} credentials configured for '{server.name}'"
            server.status = ServerStatus.OFFLINE
            server.last_error = msg
            await db.flush()
            await _broadcast_poll_event(server, False, None, 0)
            return False, msg, None, 0

        metric, error_msg = await asyncio.to_thread(
            _sync_collect_metrics,
            server.id,
            server.hostname,
            server.ssh_port,
            server.ssh_username,
            server.auth_type,
            credential,
            passphrase,
        )
        if metric is None:
            server.status = ServerStatus.OFFLINE
            server.last_error = error_msg or "Failed to collect SSH metrics"
            await db.flush()
            await _broadcast_poll_event(server, False, None, 0)
            return False, server.last_error, None, 0

        db.add(metric)
        server.last_error = None
        await db.flush()
        alerts = await AlertService.evaluate_thresholds(
            db,
            server_id=server.id,
            cpu_usage=metric.cpu_usage_percent,
            memory_usage=metric.memory_usage_percent,
            disk_usage=metric.disk_usage_percent,
        )
        await db.refresh(metric)
        await _broadcast_poll_event(server, True, metric, len(alerts))
        return True, f"Collected live SSH metrics from '{server.name}'", metric, len(alerts)
