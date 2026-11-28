from typing import List
from datetime import datetime, timezone
from fastapi import APIRouter, Depends, HTTPException
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select

from app.database.session import get_db
from app.models.alert import Alert, AlertThreshold, AlertStatus
from app.schemas.alert import AlertRead, ThresholdConfig

router = APIRouter()


@router.get("", response_model=List[AlertRead], summary="List system alerts")
async def list_alerts(
    status: AlertStatus = None,
    limit: int = 50,
    db: AsyncSession = Depends(get_db)
):
    query = select(Alert)
    if status:
        query = query.where(Alert.status == status)
    query = query.order_by(Alert.created_at.desc()).limit(limit)
    result = await db.execute(query)
    return result.scalars().all()


@router.post("/thresholds", summary="Save alert threshold configuration")
async def set_thresholds(
    threshold_in: ThresholdConfig,
    db: AsyncSession = Depends(get_db)
):
    query = select(AlertThreshold).where(AlertThreshold.server_id == threshold_in.server_id)
    result = await db.execute(query)
    threshold = result.scalars().first()

    if not threshold:
        threshold = AlertThreshold(**threshold_in.model_dump())
        db.add(threshold)
    else:
        for k, v in threshold_in.model_dump().items():
            setattr(threshold, k, v)

    await db.commit()
    return {"message": "Thresholds updated successfully"}


@router.put("/{alert_id}/acknowledge", response_model=AlertRead, summary="Acknowledge an active alert")
async def acknowledge_alert(alert_id: int, db: AsyncSession = Depends(get_db)):
    alert = await db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")
    
    alert.status = AlertStatus.ACKNOWLEDGED
    await db.commit()
    await db.refresh(alert)
    return alert
