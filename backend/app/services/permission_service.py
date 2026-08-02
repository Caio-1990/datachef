"""
Permissoes fixas por perfil (role_id).

role_id 1 = dev_admin_global  -> acesso total
role_id 2 = admin_tenant      -> tudo exceto integracoes
role_id 3 = diretoria         -> mesmo escopo de gerencia (executivo)
role_id 4 = gerencia          -> sem configuracoes/integracoes
role_id 5 = operacional       -> pedidos + OnePage apenas
"""

from typing import TypedDict

from app.core.role_ids import (
    ROLE_ADMIN_TENANT,
    ROLE_DEV_ADMIN_GLOBAL,
    ROLE_DIRETORIA,
    ROLE_GERENCIA,
    ROLE_OPERACIONAL,
)
from app.models.user import UserRole

_ANALYTICS_ROUTES = ["/analise-vendas", "/cancelamentos"]
_IFOOD_ROUTES = [
    "/ifood",
    "/ifood/visao-geral",
    "/ifood/financeiro",
    "/ifood/operacao",
    "/ifood/cancelamentos",
    "/ifood/entregas",
    "/ifood/promocoes",
    "/ifood/importacoes",
]
_MANAGEMENT_ROUTES = [
    "/dashboard",
    "/pedidos",
    "/logistica",
    *_ANALYTICS_ROUTES,
    *_IFOOD_ROUTES,
]
_ADMIN_TENANT_ROUTES = [*_MANAGEMENT_ROUTES, "/configuracoes"]
_DEV_ADMIN_ROUTES = [*_ADMIN_TENANT_ROUTES, "/integracoes"]

PERMISSIONS: dict[int, dict[str, list[str]]] = {
    ROLE_DEV_ADMIN_GLOBAL: {
        "pages": ["dashboard", "pedidos", "entregas", "analises", "configuracoes"],
        "routes": _DEV_ADMIN_ROUTES,
    },
    ROLE_ADMIN_TENANT: {
        "pages": ["dashboard", "pedidos", "entregas", "analises", "configuracoes"],
        "routes": _ADMIN_TENANT_ROUTES,
    },
    ROLE_DIRETORIA: {
        "pages": ["dashboard", "pedidos", "entregas", "analises"],
        "routes": _MANAGEMENT_ROUTES,
    },
    ROLE_GERENCIA: {
        "pages": ["dashboard", "pedidos", "entregas", "analises"],
        "routes": _MANAGEMENT_ROUTES,
    },
    ROLE_OPERACIONAL: {
        "pages": ["pedidos", "dashboard"],
        "routes": ["/pedidos", "/dashboard"],
    },
}

ROLE_CODE_TO_ID: dict[str, int] = {
    UserRole.DEV_ADMIN_GLOBAL.value: ROLE_DEV_ADMIN_GLOBAL,
    UserRole.ADMIN_TENANT.value: ROLE_ADMIN_TENANT,
    UserRole.DIRETORIA.value: ROLE_DIRETORIA,
    UserRole.GERENCIA.value: ROLE_GERENCIA,
    UserRole.OPERACIONAL.value: ROLE_OPERACIONAL,
}


class UserPermissions(TypedDict):
    pages: list[str]
    routes: list[str]


def get_user_permissions(role_id: int) -> UserPermissions:
    """Retorna permissoes fixas para o role_id."""
    default: UserPermissions = {"pages": [], "routes": []}
    entry = PERMISSIONS.get(role_id, default)
    return {"pages": list(entry["pages"]), "routes": list(entry["routes"])}


def resolve_role_id(*, role_id: int | None, role: UserRole) -> int:
    if role_id is not None:
        return int(role_id)
    code = role.value if isinstance(role, UserRole) else str(role)
    resolved = ROLE_CODE_TO_ID.get(code)
    if resolved is None:
        return ROLE_OPERACIONAL
    return resolved
