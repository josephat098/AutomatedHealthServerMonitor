from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict


class MetricRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    server_id: int
    created_at: datetime

    # CPU
    cpu_usage_percent: float
    cpu_cores: Optional[int] = None
    load_avg_1m: Optional[float] = None
    load_avg_5m: Optional[float] = None
    load_avg_15m: Optional[float] = None

    # Memory
    memory_total_mb: float
    memory_used_mb: float
    memory_free_mb: float
    memory_usage_percent: float

    # Disk
    disk_total_gb: float
    disk_used_gb: float
    disk_free_gb: float
    disk_usage_percent: float

    # Network
    network_rx_bytes: Optional[float] = 0.0
    network_tx_bytes: Optional[float] = 0.0

    # System Info
    uptime_seconds: Optional[int] = None
    os_name: Optional[str] = None
    kernel_version: Optional[str] = None
    running_processes_count: Optional[int] = None
    top_processes_snapshot: Optional[str] = None
    monitored_services_status: Optional[str] = None


class OverviewStats(BaseModel):
    total_servers: int
    online_servers: int
    offline_servers: int
    warning_servers: int
    critical_servers: int
    active_alerts: int
    open_incidents: int


class TimeseriesPoint(BaseModel):
    time: str
    cpu: float
    memory: float
    disk: float


class PollResult(BaseModel):
    server_id: int
    success: bool
    status: str
    simulated: bool = False
    message: str
    metric: Optional[MetricRead] = None
    alerts_triggered: int = 0
