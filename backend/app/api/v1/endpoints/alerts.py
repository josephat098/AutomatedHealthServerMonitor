from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import require_permissions
from app.core.rbac import Permission
from app.database.session import get_db
from app.models.alert import Alert, AlertSeverity, AlertStatus, AlertThreshold
from app.models.server import Server
from app.models.user import User
from app.schemas.alert import AlertRead, ThresholdConfig
from app.services.alert_service import AlertService
from app.services.audit_service import AuditService

router = APIRouter()


@router.get("", response_model=List[AlertRead], summary="List system alerts")
async def list_alerts(
    status: Optional[AlertStatus] = None,
    severity: Optional[AlertSeverity] = None,
    server_id: Optional[int] = None,
    limit: int = Query(50, ge=1, le=200),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.ALERTS_READ)),
):
    query = select(Alert, Server.name).join(Server, Alert.server_id == Server.id)
    if status:
        query = query.where(Alert.status == status)
    if severity:
        query = query.where(Alert.severity == severity)
    if server_id is not None:
        query = query.where(Alert.server_id == server_id)
    query = query.order_by(Alert.created_at.desc(), Alert.id.desc()).limit(limit)
    result = await db.execute(query)

    alerts_out: List[AlertRead] = []
    for alert, server_name in result.all():
        item = AlertRead.model_validate(alert)
        item.server_name = server_name
        alerts_out.append(item)
    return alerts_out


@router.get("/thresholds", response_model=ThresholdConfig, summary="Get effective alert threshold configuration")
async def get_thresholds(
    server_id: Optional[int] = Query(default=None),
    db: AsyncSession = Depends(get_db),
    _: User = Depends(require_permissions(Permission.ALERTS_READ)),
):
    rule = await AlertService.get_effective_threshold(db, server_id=server_id)
    return ThresholdConfig(
        server_id=rule.server_id,
        cpu_warning_percent=rule.cpu_warning_percent,
        cpu_critical_percent=rule.cpu_critical_percent,
        memory_warning_percent=rule.memory_warning_percent,
        memory_critical_percent=rule.memory_critical_percent,
        disk_warning_percent=rule.disk_warning_percent,
        disk_critical_percent=rule.disk_critical_percent,
        cooldown_minutes=rule.cooldown_minutes,
        is_enabled=rule.is_enabled,
    )


@router.post("/thresholds", summary="Save alert threshold configuration")
async def set_thresholds(
    request: Request,
    threshold_in: ThresholdConfig,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.THRESHOLDS_CONFIGURE)),
):
    if threshold_in.server_id is not None:
        server = await db.get(Server, threshold_in.server_id)
        if not server:
            raise HTTPException(status_code=404, detail="Target server not found")
        query = select(AlertThreshold).where(AlertThreshold.server_id == threshold_in.server_id)
    else:
        query = select(AlertThreshold).where(AlertThreshold.server_id.is_(None))

    result = await db.execute(query)
    threshold = result.scalars().first()

    if not threshold:
        threshold = AlertThreshold(**threshold_in.model_dump())
        db.add(threshold)
    else:
        for k, v in threshold_in.model_dump().items():
            setattr(threshold, k, v)

    await AuditService.log_event(
        db,
        action="THRESHOLDS_UPDATED",
        resource_type="alert_threshold",
        resource_id=str(threshold_in.server_id or "global"),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=(
            f"Updated {'server #' + str(threshold_in.server_id) if threshold_in.server_id else 'global'} "
            f"thresholds (CPU {threshold_in.cpu_warning_percent}/{threshold_in.cpu_critical_percent}%, "
            f"cooldown {threshold_in.cooldown_minutes}m)"
        ),
    )
    await db.commit()
    return {"message": "Thresholds updated successfully"}


@router.delete("/thresholds/{server_id}", status_code=status.HTTP_204_NO_CONTENT, summary="Reset server threshold override to global defaults")
async def delete_server_threshold(
    server_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.THRESHOLDS_CONFIGURE)),
):
    rule = (
        await db.execute(select(AlertThreshold).where(AlertThreshold.server_id == server_id))
    ).scalars().first()
    if not rule:
        raise HTTPException(status_code=404, detail="No server-specific threshold override configured")

    await db.delete(rule)
    await AuditService.log_event(
        db,
        action="THRESHOLDS_RESET",
        resource_type="alert_threshold",
        resource_id=str(server_id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Removed custom threshold override for server #{server_id}",
    )
    await db.commit()
    return None


@router.put("/{alert_id}/acknowledge", response_model=AlertRead, summary="Acknowledge an active alert")
async def acknowledge_alert(
    alert_id: int,
    request: Request,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(require_permissions(Permission.ALERTS_ACKNOWLEDGE)),
):
    alert = await db.get(Alert, alert_id)
    if not alert:
        raise HTTPException(status_code=404, detail="Alert not found")

    alert.status = AlertStatus.ACKNOWLEDGED
    alert.acknowledged_by_user_id = current_user.id
    await AuditService.log_event(
        db,
        action="ALERT_ACKNOWLEDGED",
        resource_type="alert",
        resource_id=str(alert.id),
        user_id=current_user.id,
        ip_address=AuditService.extract_client_ip(request),
        details=f"Acknowledged {alert.severity.value} alert for {alert.metric_name} on server #{alert.server_id}",
    )
    await db.commit()
    await db.refresh(alert)

    server = await db.get(Server, alert.server_id)
    item = AlertRead.model_validate(alert)
    item.server_name = server.name if server else None
    return item
