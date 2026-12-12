from datetime import datetime
from typing import Optional
from pydantic import BaseModel, ConfigDict, Field
from app.models.server import AuthType, ServerStatus


class ServerBase(BaseModel):
    name: str = Field(..., min_length=1, max_length=100)
    hostname: str = Field(..., min_length=1, max_length=255)
    ssh_port: int = Field(22, ge=1, le=65535)
    ssh_username: str = Field(..., min_length=1, max_length=64)
    auth_type: AuthType = AuthType.SSH_KEY
    tags: Optional[str] = None
    monitoring_interval: int = Field(60, ge=10, le=3600)
    group_id: Optional[int] = None


class ServerCreate(ServerBase):
    private_key: Optional[str] = None
    password: Optional[str] = None
    passphrase: Optional[str] = None


class ServerUpdate(BaseModel):
    name: Optional[str] = None
    hostname: Optional[str] = None
    ssh_port: Optional[int] = None
    ssh_username: Optional[str] = None
    auth_type: Optional[AuthType] = None
    tags: Optional[str] = None
    monitoring_interval: Optional[int] = None
    is_active: Optional[bool] = None
    group_id: Optional[int] = None
    private_key: Optional[str] = None
    password: Optional[str] = None
    passphrase: Optional[str] = None


class ServerRead(ServerBase):
    model_config = ConfigDict(from_attributes=True)

    id: int
    is_active: bool
    status: ServerStatus
    last_check_at: Optional[datetime] = None
    last_error: Optional[str] = None
    created_at: datetime
    updated_at: datetime


class ConnectionTestResult(BaseModel):
    server_id: Optional[int] = None
    success: bool
    latency_ms: Optional[float] = None
    message: str
    details: Optional[dict] = None
