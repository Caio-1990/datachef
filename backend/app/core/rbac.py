from app.models.user import UserRole


class Permission:
    TENANT_CREATE = "tenant:create"
    USER_MANAGE = "user:manage"
    DASHBOARD_VIEW = "dashboard:view"
    OPERATIONS_VIEW = "operations:view"
    SYSTEM_ADMIN = "system:admin"
    # Domínio stores (Story 1.3) — sem permissão de importação iFood.
    STORE_READ = "store:read"
    STORE_WRITE = "store:write"
    STORE_MANAGE_EXTERNAL_IDENTIFIERS = "store:manage_external_identifiers"
    # Fundação iFood Portal (Épico 2) — leitura.
    IFOOD_PORTAL_READ = "ifood_portal:read"
    # Upload iFood Portal (Story 3.2) — Dev Global + Admin Tenant.
    IFOOD_PORTAL_IMPORT = "ifood_portal:import"
    # Analytics financeiros (Story 5.2) — Dev/Admin/Diretoria/Gerência.
    IFOOD_PORTAL_FINANCIAL = "ifood_portal:financial"
    # Analytics cancelamentos (Story 6.2) — Dev/Admin/Diretoria/Gerência; Operacional 403.
    IFOOD_PORTAL_CANCELLATIONS = "ifood_portal:cancellations"
    # Analytics operação/pedidos (Story 4.2) — Dev/Admin/Diretoria/Gerência; Operacional fora (matriz).
    IFOOD_PORTAL_OPERATIONS = "ifood_portal:operations"
    # Visão Geral consolidada (Story 4.3) — Dev/Admin/Diretoria/Gerência; Operacional fora.
    IFOOD_PORTAL_OVERVIEW = "ifood_portal:overview"
    # Analytics de entregas (Story 7.1) — Dev/Admin/Diretoria/Gerência; Operacional fora (matriz).
    IFOOD_PORTAL_DELIVERIES = "ifood_portal:deliveries"
    # Analytics de promoções (Story 8.1) — Dev/Admin/Diretoria/Gerência; Operacional fora (matriz).
    IFOOD_PORTAL_PROMOTIONS = "ifood_portal:promotions"


ROLE_PERMISSIONS: dict[UserRole, set[str]] = {
    UserRole.DEV_ADMIN_GLOBAL: {
        Permission.TENANT_CREATE,
        Permission.USER_MANAGE,
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
        Permission.SYSTEM_ADMIN,
        Permission.STORE_READ,
        Permission.STORE_WRITE,
        Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS,
        Permission.IFOOD_PORTAL_READ,
        Permission.IFOOD_PORTAL_IMPORT,
        Permission.IFOOD_PORTAL_FINANCIAL,
        Permission.IFOOD_PORTAL_CANCELLATIONS,
        Permission.IFOOD_PORTAL_OPERATIONS,
        Permission.IFOOD_PORTAL_OVERVIEW,
        Permission.IFOOD_PORTAL_DELIVERIES,
        Permission.IFOOD_PORTAL_PROMOTIONS,
    },
    UserRole.ADMIN_TENANT: {
        Permission.USER_MANAGE,
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
        Permission.STORE_READ,
        Permission.STORE_WRITE,
        Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS,
        Permission.IFOOD_PORTAL_READ,
        Permission.IFOOD_PORTAL_IMPORT,
        Permission.IFOOD_PORTAL_FINANCIAL,
        Permission.IFOOD_PORTAL_CANCELLATIONS,
        Permission.IFOOD_PORTAL_OPERATIONS,
        Permission.IFOOD_PORTAL_OVERVIEW,
        Permission.IFOOD_PORTAL_DELIVERIES,
        Permission.IFOOD_PORTAL_PROMOTIONS,
    },
    UserRole.DIRETORIA: {
        Permission.DASHBOARD_VIEW,
        Permission.STORE_READ,
        Permission.IFOOD_PORTAL_READ,
        Permission.IFOOD_PORTAL_FINANCIAL,
        Permission.IFOOD_PORTAL_CANCELLATIONS,
        Permission.IFOOD_PORTAL_OPERATIONS,
        Permission.IFOOD_PORTAL_OVERVIEW,
        Permission.IFOOD_PORTAL_DELIVERIES,
        Permission.IFOOD_PORTAL_PROMOTIONS,
    },
    UserRole.GERENCIA: {
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
        Permission.STORE_READ,
        Permission.IFOOD_PORTAL_READ,
        Permission.IFOOD_PORTAL_FINANCIAL,
        Permission.IFOOD_PORTAL_CANCELLATIONS,
        Permission.IFOOD_PORTAL_OPERATIONS,
        Permission.IFOOD_PORTAL_OVERVIEW,
        Permission.IFOOD_PORTAL_DELIVERIES,
        Permission.IFOOD_PORTAL_PROMOTIONS,
    },
    UserRole.OPERACIONAL: {
        Permission.DASHBOARD_VIEW,
        Permission.OPERATIONS_VIEW,
    },
}


# Perfis que o administrador do tenant pode cadastrar
TENANT_ASSIGNABLE_ROLES: frozenset[UserRole] = frozenset(
    {UserRole.DIRETORIA, UserRole.GERENCIA, UserRole.OPERACIONAL}
)


def has_permission(role: UserRole, permission: str) -> bool:
    return permission in ROLE_PERMISSIONS.get(role, set())
