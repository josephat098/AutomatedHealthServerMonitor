from typing import Optional
from sqlalchemy import Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class ServerMetric(Base):
    __tablename__ = "server_metrics"

    server_id: Mapped[int] = mapped_column(Integer, ForeignKey("servers.id", ondelete="CASCADE"), index=True, nullable=False)
    
    # CPU
    cpu_usage_percent: Mapped[float] = mapped_column(Float, nullable=False)
    cpu_cores: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    load_avg_1m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    load_avg_5m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)
    load_avg_15m: Mapped[Optional[float]] = mapped_column(Float, nullable=True)

    # Memory (in MB)
    memory_total_mb: Mapped[float] = mapped_column(Float, nullable=False)
    memory_used_mb: Mapped[float] = mapped_column(Float, nullable=False)
    memory_free_mb: Mapped[float] = mapped_column(Float, nullable=False)
    memory_usage_percent: Mapped[float] = mapped_column(Float, nullable=False)

    # Disk (in GB)
    disk_total_gb: Mapped[float] = mapped_column(Float, nullable=False)
    disk_used_gb: Mapped[float] = mapped_column(Float, nullable=False)
    disk_free_gb: Mapped[float] = mapped_column(Float, nullable=False)
    disk_usage_percent: Mapped[float] = mapped_column(Float, nullable=False)

    # Network
    network_rx_bytes: Mapped[Optional[float]] = mapped_column(Float, default=0.0)
    network_tx_bytes: Mapped[Optional[float]] = mapped_column(Float, default=0.0)

    # System Info & Status
    uptime_seconds: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    os_name: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    kernel_version: Mapped[Optional[str]] = mapped_column(String(100), nullable=True)
    
    # JSON or serialized details for processes and services
    running_processes_count: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    top_processes_snapshot: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    monitored_services_status: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
