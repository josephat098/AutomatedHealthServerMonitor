from fastapi import APIRouter
from app.api.v1.endpoints import (
    health,
    auth,
    users,
    audit_logs,
    servers,
    monitoring,
    alerts,
    incidents,
    notifications,
    reports,
    assistant,
)

api_router = APIRouter()

api_router.include_router(health.router, prefix="/health", tags=["System Health"])
api_router.include_router(auth.router, prefix="/auth", tags=["Authentication"])
api_router.include_router(users.router, prefix="/users", tags=["User Management & RBAC"])
api_router.include_router(audit_logs.router, prefix="/audit-logs", tags=["Security Audit Logs"])
api_router.include_router(servers.router, prefix="/servers", tags=["Servers Management"])
api_router.include_router(monitoring.router, prefix="/monitoring", tags=["Metrics & Monitoring"])
api_router.include_router(alerts.router, prefix="/alerts", tags=["Alerts & Thresholds"])
api_router.include_router(incidents.router, prefix="/incidents", tags=["Incident Management"])
api_router.include_router(notifications.router, prefix="/notifications", tags=["Notification Channels"])
api_router.include_router(reports.router, prefix="/reports", tags=["Reports & Analytics"])
api_router.include_router(assistant.router, prefix="/assistant", tags=["AI System Assistant"])
