from datetime import datetime
from typing import Dict, Optional
from pydantic import BaseModel, Field


class HealthCheckResponse(BaseModel):
    status: str = Field(..., json_schema_extra={"example": "healthy"})
    app_name: str
    version: str
    environment: str
    timestamp: datetime
    services: Dict[str, str] = Field(
        default_factory=dict,
        json_schema_extra={"example": {"database": "operational", "monitoring_worker": "ready"}}
    )
