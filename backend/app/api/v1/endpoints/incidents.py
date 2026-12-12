from datetime import datetime, timezone
from typing import Dict, List, Optional
from fastapi import APIRouter, Body, Depends, HTTPException, Query, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import selectinload

from app.api.deps import require_permissions
from app.core.rbac import Permission
from app.database.session import get_db
from app.models.incident import Incident, IncidentNote, IncidentStatus
from app.models.server import Server
from app.models.user import User
from app.schemas.incident import (
    IncidentNoteCreate,
    IncidentNoteRead,
    IncidentRead,
    IncidentResolveRequest,
    IncidentStatusUpdate,
)
from app.services.audit_service import AuditService

router = APIRouter()


async def _serialize_incidents(db: AsyncSession, incidents: List[Incident]) -> List[IncidentRead]:
    if not incidents:
        return []

    server_ids = {inc.server_id for inc in incidents}
    user_ids = {note.user_id for inc in incidents for note in inc.notes}

    server_names: Dict[int, str] = {}
    if server_ids:
        srv_rows = await db.execute(select(Server.id, Server.name).where(Server.id.in_(server_ids)))
        server_names = {sid: name for sid, name in srv_rows.all()}

    usernames: Dict[int, str] = {}
    if user_ids:
        usr_rows = await db.execute(select(User.id, User.username).where(User.id.in_(user_ids)))
        usernames = {uid: uname for uid, uname in usr_rows.all()}

    out: List[IncidentRead] = []
    for inc in incidents:
        notes_out = [
            IncidentNoteRead(
                id=n.id,
                incident_id=n.incident_id,
                user_id=n.user_id,
                author_username=usernames.get(n.user_id),
                note=n.note,
                created_at=n.created_at,
            )
            for n in sorted(inc.notes, key=lambda x: (x.created_at, x.id))
        ]
        item = IncidentRead(
            id=inc.id,
            server_id=inc.server_id,
            server_name=server_names.get(inc.server_id),
            alert_id=inc.alert_id,
            title=inc.title,
            description=inc.description,
            status=inc.status,
            assigned_user_id=inc.assigned_user_id,
            resolved_at=inc.resolved_at,
            resolution_summary=inc.resolution_summary,
            created_at=inc.created_at,
            updated_at=inc.updated_at,
            notes=notes_out,
        )
        out.append(item)
    return out


@router.get("", response_model=List[IncidentRead], summary="List incidents")
async def list_incidents(
    status: Optional[IncidentStatus] = None,
    server_id: Optional[int] = None,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.INCIDENTS_READ)),
):
    query = select(Incident).options(selectinload(Incident.notes))
    if status:
        query = query.where(Incident.status == status)
    if server_id is not None:
        query = query.where(Incident.server_id == server_id)
    result = await db.execute(query.order_by(Incident.created_at.desc(), Incident.id.desc()))
    incidents = list(result.scalars().all())
    return await _serialize_incidents(db, incidents)


@router.get("/{incident_id}", response_model=IncidentRead, summary="Get incident details with investigation notes")
async def get_incident(
    incident_id: int,
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.INCIDENTS_READ)),
):
    result = await db.execute(
        select(Incident).options(selectinload(Incident.notes)).where(Incident.id == incident_id)
    )
    incident = result.scalars().first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")
    serialized = await _serialize_incidents(db, [incident])
    return serialized[0]


@router.post("/{incident_id}/notes", response_model=IncidentNoteRead, summary="Add investigation note to incident")
async def add_incident_note(
    incident_id: int,
    request: Request,
    payload: Optional[IncidentNoteCreate] = Body(default=None),
    note_text: Optional[str] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INCIDENTS_MANAGE)),
):
    incident = await db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    text_val = (payload.note if payload else None) or (note_text.strip() if note_text else None)
    if not text_val:
        raise HTTPException(status_code=422, detail="Investigation note text is required")

    note = IncidentNote(
        incident_id=incident.id,
        user_id=current_user.id,
        note=text_val.strip(),
    )
    db.add(note)
    await db.flush()

    await AuditService.log_event(
        db,
        action="INCIDENT_NOTE_ADDED",
        resource_type="incident",
        resource_id=str(incident.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Added investigation note to incident #{incident.id}",
    )
    await db.commit()
    await db.refresh(note)

    return IncidentNoteRead(
        id=note.id,
        incident_id=note.incident_id,
        user_id=note.user_id,
        author_username=current_user.username,
        note=note.note,
        created_at=note.created_at,
    )


@router.put("/{incident_id}/status", response_model=IncidentRead, summary="Update incident status or assignee")
async def update_incident_status(
    incident_id: int,
    request: Request,
    payload: IncidentStatusUpdate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INCIDENTS_MANAGE)),
):
    result = await db.execute(
        select(Incident).options(selectinload(Incident.notes)).where(Incident.id == incident_id)
    )
    incident = result.scalars().first()
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    incident.status = payload.status
    if payload.assigned_user_id is not None:
        assignee = await db.get(User, payload.assigned_user_id)
        if not assignee:
            raise HTTPException(status_code=404, detail="Assigned user not found")
        incident.assigned_user_id = payload.assigned_user_id

    if payload.status in (IncidentStatus.RESOLVED, IncidentStatus.CLOSED):
        if incident.resolved_at is None:
            incident.resolved_at = datetime.now(timezone.utc)
    else:
        incident.resolved_at = None

    await AuditService.log_event(
        db,
        action="INCIDENT_STATUS_UPDATED",
        resource_type="incident",
        resource_id=str(incident.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Updated incident #{incident.id} status to '{payload.status.value}'",
    )
    await db.commit()

    refreshed = (
        await db.execute(
            select(Incident).options(selectinload(Incident.notes)).where(Incident.id == incident_id)
        )
    ).scalars().first()
    return (await _serialize_incidents(db, [refreshed]))[0]  # type: ignore[arg-type]


@router.put("/{incident_id}/resolve", summary="Resolve incident")
async def resolve_incident(
    incident_id: int,
    request: Request,
    payload: Optional[IncidentResolveRequest] = Body(default=None),
    summary: str = Query(default=""),
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.INCIDENTS_MANAGE)),
):
    incident = await db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    resolved_summary = payload.summary if payload and payload.summary else summary
    incident.status = IncidentStatus.RESOLVED
    incident.resolved_at = datetime.now(timezone.utc)
    incident.resolution_summary = resolved_summary

    await AuditService.log_event(
        db,
        action="INCIDENT_RESOLVED",
        resource_type="incident",
        resource_id=str(incident.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Resolved incident #{incident.id}: {resolved_summary or 'No summary provided'}",
    )
    await db.commit()
    return {"message": "Incident resolved successfully", "incident_id": incident.id, "status": incident.status.value}
