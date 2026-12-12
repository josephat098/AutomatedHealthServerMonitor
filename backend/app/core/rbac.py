"""
Role-Based Access Control (RBAC) policy matrix for the 4 enterprise roles:
- Superadmin (`super_admin`)
- Admin (`admin`)
- Operator (`operator`)
- Viewer (`viewer`)
"""
import enum
from typing import Dict, FrozenSet, Iterable, List, Optional

from app.models.user import RoleEnum


class Permission(str, enum.Enum):
    # Server Fleet
    SERVERS_READ = "servers:read"
    SERVERS_CREATE = "servers:create"
    SERVERS_UPDATE = "servers:update"
    SERVERS_DELETE = "servers:delete"
    SERVERS_TEST = "servers:test_connection"

    # Monitoring & Telemetry
    MONITORING_READ = "monitoring:read"

    # Alerts & Thresholds
    ALERTS_READ = "alerts:read"
    ALERTS_ACKNOWLEDGE = "alerts:acknowledge"
    THRESHOLDS_CONFIGURE = "thresholds:configure"

    # Incidents
    INCIDENTS_READ = "incidents:read"
    INCIDENTS_MANAGE = "incidents:manage"

    # Notifications
    NOTIFICATIONS_READ = "notifications:read"
    NOTIFICATIONS_TEST = "notifications:test"
    NOTIFICATIONS_CONFIGURE = "notifications:configure"

    # Reports
    REPORTS_READ = "reports:read"
    REPORTS_EXPORT = "reports:export"

    # Users, Roles & Security Audit Logs
    USERS_READ = "users:read"
    USERS_CREATE = "users:create"
    USERS_UPDATE = "users:update"
    USERS_DELETE = "users:delete"
    ROLES_READ = "roles:read"
    AUDIT_LOGS_READ = "audit_logs:read"


ROLE_DESCRIPTIONS: Dict[RoleEnum, str] = {
    RoleEnum.SUPER_ADMIN: "Full unrestricted administrative access to all system resources, security settings, and admins",
    RoleEnum.ADMIN: "Server management, threshold configuration, and operator/viewer administration",
    RoleEnum.OPERATOR: "Incident acknowledgment, connection testing, and real-time monitoring",
    RoleEnum.VIEWER: "Read-only access to dashboards, reports, and server health status",
}

ROLE_HIERARCHY: Dict[RoleEnum, int] = {
    RoleEnum.SUPER_ADMIN: 4,
    RoleEnum.ADMIN: 3,
    RoleEnum.OPERATOR: 2,
    RoleEnum.VIEWER: 1,
}

_VIEWER_PERMISSIONS: FrozenSet[Permission] = frozenset({
    Permission.SERVERS_READ,
    Permission.MONITORING_READ,
    Permission.ALERTS_READ,
    Permission.INCIDENTS_READ,
    Permission.NOTIFICATIONS_READ,
    Permission.REPORTS_READ,
    Permission.REPORTS_EXPORT,
})

_OPERATOR_PERMISSIONS: FrozenSet[Permission] = _VIEWER_PERMISSIONS | frozenset({
    Permission.SERVERS_TEST,
    Permission.ALERTS_ACKNOWLEDGE,
    Permission.INCIDENTS_MANAGE,
    Permission.NOTIFICATIONS_TEST,
})

_ADMIN_PERMISSIONS: FrozenSet[Permission] = _OPERATOR_PERMISSIONS | frozenset({
    Permission.SERVERS_CREATE,
    Permission.SERVERS_UPDATE,
    Permission.SERVERS_DELETE,
    Permission.THRESHOLDS_CONFIGURE,
    Permission.NOTIFICATIONS_CONFIGURE,
    Permission.USERS_READ,
    Permission.USERS_CREATE,
    Permission.USERS_UPDATE,
    Permission.USERS_DELETE,
    Permission.ROLES_READ,
    Permission.AUDIT_LOGS_READ,
})

ROLE_PERMISSIONS: Dict[RoleEnum, FrozenSet[Permission]] = {
    RoleEnum.SUPER_ADMIN: frozenset(Permission),
    RoleEnum.ADMIN: _ADMIN_PERMISSIONS,
    RoleEnum.OPERATOR: _OPERATOR_PERMISSIONS,
    RoleEnum.VIEWER: _VIEWER_PERMISSIONS,
}


def resolve_role_enum(role_name: Optional[str] = None) -> Optional[RoleEnum]:
    if not role_name:
        return None
    try:
        return RoleEnum(role_name)
    except ValueError:
        return None


def get_permissions_for_role(role_name: Optional[str]) -> List[str]:
    role_enum = resolve_role_enum(role_name)
    if not role_enum:
        return []
    return sorted(p.value for p in ROLE_PERMISSIONS.get(role_enum, frozenset()))


def has_permission(role_name: Optional[str], permission: Permission) -> bool:
    role_enum = resolve_role_enum(role_name)
    if not role_enum:
        return False
    return permission in ROLE_PERMISSIONS.get(role_enum, frozenset())


def has_any_role(role_name: Optional[str], allowed_roles: Iterable[RoleEnum]) -> bool:
    role_enum = resolve_role_enum(role_name)
    if not role_enum:
        return False
    return role_enum in set(allowed_roles)


def can_manage_target_role(actor_role: Optional[str], target_role: Optional[str]) -> bool:
    """
    Prevents privilege escalation:
    - Superadmin can create/update/delete users of any role.
    - Admin can only create/update/delete Operator and Viewer accounts.
    - Operator and Viewer cannot manage user accounts.
    """
    actor = resolve_role_enum(actor_role)
    target = resolve_role_enum(target_role)
    if not actor or not target:
        return False
    if actor == RoleEnum.SUPER_ADMIN:
        return True
    if actor == RoleEnum.ADMIN:
        return target in {RoleEnum.OPERATOR, RoleEnum.VIEWER}
    return False
