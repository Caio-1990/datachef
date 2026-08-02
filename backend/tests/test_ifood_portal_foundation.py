"""Testes da fundação iFood Portal (Épico 2)."""

from app.core.role_ids import (
    ROLE_ADMIN_TENANT,
    ROLE_DEV_ADMIN_GLOBAL,
    ROLE_DIRETORIA,
    ROLE_GERENCIA,
    ROLE_OPERACIONAL,
)
from app.core.rbac import Permission, has_permission
from app.main import create_app
from app.models.user import UserRole
from app.services.permission_service import get_user_permissions


def test_ifood_portal_routes_registered() -> None:
    app = create_app()
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/ifood-portal/modules" in paths
    assert "/api/ifood-portal/health" in paths


def test_ifood_portal_modules_have_no_fake_metrics() -> None:
    from app.api.routes.ifood_portal import _MODULES

    assert len(_MODULES) == 7
    assert all(m.data_available is False for m in _MODULES)


def test_ifood_portal_rbac_roles() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_READ)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_READ)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_READ)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_READ)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_READ)


def test_permission_service_exposes_ifood_routes() -> None:
    for role_id in (ROLE_DEV_ADMIN_GLOBAL, ROLE_ADMIN_TENANT, ROLE_DIRETORIA, ROLE_GERENCIA):
        routes = get_user_permissions(role_id)["routes"]
        assert "/ifood" in routes
        assert "/ifood/visao-geral" in routes
        assert "/ifood/importacoes" in routes

    operacional = get_user_permissions(ROLE_OPERACIONAL)["routes"]
    assert "/ifood" not in operacional
    assert not any(r.startswith("/ifood") for r in operacional)
