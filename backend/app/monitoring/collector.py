import logging
import re
from typing import Optional
from app.monitoring.ssh_client import SecureSSHClient
from app.monitoring.commands import APPROVED_MONITORING_COMMANDS
from app.models.metric import ServerMetric

logger = logging.getLogger(__name__)


def _parse_float(raw: str, default: float = 0.0) -> float:
    if not raw:
        return default
    cleaned = re.sub(r"[^0-9.\-]", "", raw.strip())
    if not cleaned:
        return default
    try:
        return float(cleaned)
    except ValueError:
        return default


def _parse_int(raw: str, default: Optional[int] = None) -> Optional[int]:
    if not raw:
        return default
    cleaned = re.sub(r"[^0-9\-]", "", raw.strip())
    if not cleaned:
        return default
    try:
        return int(cleaned)
    except ValueError:
        return default


class MetricsCollector:
    """
    Executes approved monitoring commands via SecureSSHClient and builds ServerMetric records.
    """

    def __init__(self, client: SecureSSHClient):
        self.client = client

    def _safe_exec(self, command_key: str) -> str:
        """Runs an optional approved command, returning stdout or empty string on error."""
        try:
            out, _, exit_code = self.client.execute_command(APPROVED_MONITORING_COMMANDS[command_key])
            return out if exit_code == 0 else ""
        except Exception as exc:
            logger.debug("Optional metric command '%s' skipped: %s", command_key, exc)
            return ""

    def collect(self, server_id: int) -> Optional[ServerMetric]:
        try:
            # CPU Usage
            cpu_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["cpu_usage"])
            cpu_percent = max(0.0, min(100.0, _parse_float(cpu_raw, 0.0)))

            # CPU Cores (optional)
            cpu_cores = _parse_int(self._safe_exec("cpu_cores"))

            # Load average (optional)
            load_1m = load_5m = load_15m = None
            load_raw = self._safe_exec("load_avg")
            load_parts = load_raw.split() if load_raw else []
            if len(load_parts) >= 3:
                load_1m = _parse_float(load_parts[0])
                load_5m = _parse_float(load_parts[1])
                load_15m = _parse_float(load_parts[2])

            # Memory (MB)
            mem_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["memory_free"])
            mem_parts = mem_raw.split() if mem_raw else []
            mem_total = _parse_float(mem_parts[0], 1024.0) if len(mem_parts) > 0 else 1024.0
            mem_used = _parse_float(mem_parts[1], 0.0) if len(mem_parts) > 1 else 0.0
            mem_free = _parse_float(mem_parts[2], 0.0) if len(mem_parts) > 2 else max(0.0, mem_total - mem_used)
            mem_percent = (mem_used / mem_total * 100.0) if mem_total > 0 else 0.0

            # Disk (GB from df -m)
            disk_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["disk_usage"])
            disk_parts = disk_raw.split() if disk_raw else []
            disk_total = (_parse_float(disk_parts[0], 51200.0) / 1024.0) if len(disk_parts) > 0 else 50.0
            disk_used = (_parse_float(disk_parts[1], 0.0) / 1024.0) if len(disk_parts) > 1 else 0.0
            disk_free = (_parse_float(disk_parts[2], 0.0) / 1024.0) if len(disk_parts) > 2 else max(0.0, disk_total - disk_used)
            disk_percent = (disk_used / disk_total * 100.0) if disk_total > 0 else 0.0

            # Network I/O bytes (optional)
            net_rx = net_tx = 0.0
            net_raw = self._safe_exec("network_io")
            net_parts = net_raw.split() if net_raw else []
            if len(net_parts) >= 2:
                net_rx = max(0.0, _parse_float(net_parts[0], 0.0))
                net_tx = max(0.0, _parse_float(net_parts[1], 0.0))

            # Uptime & System Info
            uptime_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["uptime_seconds"])
            uptime = int(_parse_float(uptime_raw, 0.0))

            os_name = self._safe_exec("os_release").strip()[:100] or None
            kernel_version = self._safe_exec("kernel_version").strip()[:100] or None
            process_count = _parse_int(self._safe_exec("process_count"))
            top_processes = self._safe_exec("top_processes").strip() or None

            return ServerMetric(
                server_id=server_id,
                cpu_usage_percent=round(cpu_percent, 2),
                cpu_cores=cpu_cores,
                load_avg_1m=load_1m,
                load_avg_5m=load_5m,
                load_avg_15m=load_15m,
                memory_total_mb=round(mem_total, 2),
                memory_used_mb=round(mem_used, 2),
                memory_free_mb=round(mem_free, 2),
                memory_usage_percent=round(mem_percent, 2),
                disk_total_gb=round(disk_total, 2),
                disk_used_gb=round(disk_used, 2),
                disk_free_gb=round(disk_free, 2),
                disk_usage_percent=round(disk_percent, 2),
                network_rx_bytes=round(net_rx, 2),
                network_tx_bytes=round(net_tx, 2),
                uptime_seconds=uptime,
                os_name=os_name,
                kernel_version=kernel_version,
                running_processes_count=process_count,
                top_processes_snapshot=top_processes,
            )
        except Exception as exc:
            logger.error("Error collecting metrics for server %d: %s", server_id, str(exc))
            return None
