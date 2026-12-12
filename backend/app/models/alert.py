import enum
from datetime import datetime
from typing import Optional
from sqlalchemy import Boolean, DateTime, Enum, Float, ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column

from app.database.base import Base


class AlertSeverity(str, enum.Enum):
    INFO = "info"
    WARNING = "warning"
    CRITICAL = "critical"


class AlertStatus(str, enum.Enum):
    ACTIVE = "active"
    ACKNOWLEDGED = "acknowledged"
    RESOLVED = "resolved"


class AlertThreshold(Base):
    __tablename__ = "alert_thresholds"

    server_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("servers.id", ondelete="CASCADE"), nullable=True)
    # If server_id is None, this threshold is the system-wide default
    
    cpu_warning_percent: Mapped[float] = mapped_column(Float, default=75.0, nullable=False)
    cpu_critical_percent: Mapped[float] = mapped_column(Float, default=90.0, nullable=False)
    
    memory_warning_percent: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    memory_critical_percent: Mapped[float] = mapped_column(Float, default=95.0, nullable=False)
    
    disk_warning_percent: Mapped[float] = mapped_column(Float, default=80.0, nullable=False)
    disk_critical_percent: Mapped[float] = mapped_column(Float, default=90.0, nullable=False)

    cooldown_minutes: Mapped[int] = mapped_column(Integer, default=15, nullable=False)
    is_enabled: Mapped[bool] = mapped_column(Boolean, default=True, nullable=False)


class Alert(Base):
    __tablename__ = "alerts"

    server_id: Mapped[int] = mapped_column(Integer, ForeignKey("servers.id", ondelete="CASCADE"), index=True, nullable=False)
    metric_name: Mapped[str] = mapped_column(String(50), nullable=False)
    current_value: Mapped[float] = mapped_column(Float, nullable=False)
    threshold_value: Mapped[float] = mapped_column(Float, nullable=False)
    
    severity: Mapped[AlertSeverity] = mapped_column(
        Enum(
            AlertSeverity,
            name="alert_severity_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=AlertSeverity.WARNING,
        nullable=False,
    )
    status: Mapped[AlertStatus] = mapped_column(
        Enum(
            AlertStatus,
            name="alert_status_enum",
            values_callable=lambda enum_cls: [member.value for member in enum_cls],
        ),
        default=AlertStatus.ACTIVE,
        nullable=False,
    )
    
    message: Mapped[str] = mapped_column(Text, nullable=False)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    acknowledged_by_user_id: Mapped[Optional[int]] = mapped_column(Integer, ForeignKey("users.id"), nullable=True)
