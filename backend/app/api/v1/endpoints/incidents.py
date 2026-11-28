from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.models.incident import Incident, IncidentNote, IncidentStatus

router = APIRouter()


@router.get("", summary="List incidents")
async def list_incidents(status: IncidentStatus = None, db: AsyncSession = Depends(get_db)):
    query = select(Incident)
    if status:
        query = query.where(Incident.status == status)
    result = await db.execute(query.order_by(Incident.created_at.desc()))
    return result.scalars().all()


@router.post("/{incident_id}/notes", summary="Add investigation note to incident")
async def add_incident_note(incident_id: int, note_text: str, db: AsyncSession = Depends(get_db)):
    incident = await db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    note = IncidentNote(
        incident_id=incident.id,
        user_id=1,  # Default system/admin user
        note=note_text
    )
    db.add(note)
    await db.commit()
    return {"message": "Note added successfully"}


@router.put("/{incident_id}/resolve", summary="Resolve incident")
async def resolve_incident(incident_id: int, summary: str = "", db: AsyncSession = Depends(get_db)):
    incident = await db.get(Incident, incident_id)
    if not incident:
        raise HTTPException(status_code=404, detail="Incident not found")

    incident.status = IncidentStatus.RESOLVED
    incident.resolved_at = datetime.now(timezone.utc)
    incident.resolution_summary = summary
    await db.commit()
    return {"message": "Incident resolved successfully"}
