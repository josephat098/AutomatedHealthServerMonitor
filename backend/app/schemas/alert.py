from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field, model_validator
from app.models.alert import AlertSeverity, AlertStatus


class AlertRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    server_id: int
    server_name: Optional[str] = None
    metric_name: str
    current_value: float
    threshold_value: float
    severity: AlertSeverity
    status: AlertStatus
    message: str
    created_at: datetime
    resolved_at: Optional[datetime] = None


class ThresholdConfig(BaseModel):
    server_id: Optional[int] = None
    cpu_warning_percent: float = Field(75.0, ge=1.0, le=100.0)
    cpu_critical_percent: float = Field(90.0, ge=1.0, le=100.0)
    memory_warning_percent: float = Field(80.0, ge=1.0, le=100.0)
    memory_critical_percent: float = Field(95.0, ge=1.0, le=100.0)
    disk_warning_percent: float = Field(80.0, ge=1.0, le=100.0)
    disk_critical_percent: float = Field(90.0, ge=1.0, le=100.0)
    cooldown_minutes: int = Field(15, ge=1, le=1440)
    is_enabled: bool = True

    @model_validator(mode="after")
    def validate_warning_below_critical(self) -> "ThresholdConfig":
        if self.cpu_warning_percent >= self.cpu_critical_percent:
            raise ValueError("cpu_warning_percent must be strictly less than cpu_critical_percent")
        if self.memory_warning_percent >= self.memory_critical_percent:
            raise ValueError("memory_warning_percent must be strictly less than memory_critical_percent")
        if self.disk_warning_percent >= self.disk_critical_percent:
            raise ValueError("disk_warning_percent must be strictly less than disk_critical_percent")
        return self
