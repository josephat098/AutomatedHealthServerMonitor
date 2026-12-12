from datetime import datetime
from typing import List, Optional
from pydantic import BaseModel, ConfigDict, Field
from app.models.incident import IncidentStatus


class IncidentNoteCreate(BaseModel):
    note: str = Field(..., min_length=1, max_length=2000)


class IncidentNoteRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    incident_id: int
    user_id: int
    author_username: Optional[str] = None
    note: str
    created_at: datetime


class IncidentStatusUpdate(BaseModel):
    status: IncidentStatus
    assigned_user_id: Optional[int] = None


class IncidentResolveRequest(BaseModel):
    summary: str = Field(default="", max_length=2000)


class IncidentRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    server_id: int
    server_name: Optional[str] = None
    alert_id: Optional[int] = None
    title: str
    description: str
    status: IncidentStatus
    assigned_user_id: Optional[int] = None
    resolved_at: Optional[datetime] = None
    resolution_summary: Optional[str] = None
    created_at: datetime
    updated_at: datetime
    notes: List[IncidentNoteRead] = Field(default_factory=list)
