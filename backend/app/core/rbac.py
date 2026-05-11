from app.models.user import UserRole


class Permission:
    TENANT_CREATE = "tenant:create"
    DASHBOARD_VIEW = "dashboard:view"
    OPERATIONS_VIEW = "operations:view"
    SYSTEM_ADMIN = "system:admin"


ROLE_PERMISSIONS: dict[UserRole, set[str]] = {
    UserRole.DEV_ADMIN_GLOBAL: {
        Permission.TENANT_CREATE,
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
        Permission.SYSTEM_ADMIN,
    },
    UserRole.ADMIN_TENANT: {
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
    },
    UserRole.DIRETORIA: {
        Permission.DASHBOARD_VIEW,
    },
    UserRole.GERENCIA: {
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
    },
    UserRole.OPERACIONAL: {
        Permission.OPERATIONS_VIEW,
    },
}


def has_permission(role: UserRole, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())
