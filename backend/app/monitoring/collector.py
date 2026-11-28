import logging
from typing import Optional
from app.monitoring.ssh_client import SecureSSHClient
from app.monitoring.commands import APPROVED_MONITORING_COMMANDS
from app.models.metric import ServerMetric

logger = logging.getLogger(__name__)


class MetricsCollector:
    """
    Executes approved monitoring commands via SecureSSHClient and builds ServerMetric records.
    """

    def __init__(self, client: SecureSSHClient):
        self.client = client

    def collect(self, server_id: int) -> Optional[ServerMetric]:
        try:
            # CPU Usage
            cpu_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["cpu_usage"])
            cpu_percent = float(cpu_raw) if cpu_raw else 0.0

            # Memory
            mem_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["memory_free"])
            mem_parts = mem_raw.split()
            mem_total = float(mem_parts[0]) if len(mem_parts) > 0 else 1024.0
            mem_used = float(mem_parts[1]) if len(mem_parts) > 1 else 0.0
            mem_free = float(mem_parts[2]) if len(mem_parts) > 2 else 0.0
            mem_percent = (mem_used / mem_total * 100.0) if mem_total > 0 else 0.0

            # Disk
            disk_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["disk_usage"])
            disk_parts = disk_raw.split()
            disk_total = float(disk_parts[0]) / 1024.0 if len(disk_parts) > 0 else 50.0
            disk_used = float(disk_parts[1]) / 1024.0 if len(disk_parts) > 1 else 10.0
            disk_free = float(disk_parts[2]) / 1024.0 if len(disk_parts) > 2 else 40.0
            disk_percent = (disk_used / disk_total * 100.0) if disk_total > 0 else 0.0

            # Uptime
            uptime_raw, _, _ = self.client.execute_command(APPROVED_MONITORING_COMMANDS["uptime_seconds"])
            uptime = int(uptime_raw) if uptime_raw.isdigit() else 0

            return ServerMetric(
                server_id=server_id,
                cpu_usage_percent=round(cpu_percent, 2),
                memory_total_mb=round(mem_total, 2),
                memory_used_mb=round(mem_used, 2),
                memory_free_mb=round(mem_free, 2),
                memory_usage_percent=round(mem_percent, 2),
                disk_total_gb=round(disk_total, 2),
                disk_used_gb=round(disk_used, 2),
                disk_free_gb=round(disk_free, 2),
                disk_usage_percent=round(disk_percent, 2),
                uptime_seconds=uptime,
            )
        except Exception as exc:
            logger.error("Error collecting metrics for server %d: %s", server_id, str(exc))
            return None
