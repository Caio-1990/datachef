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
    assert "/api/ifood-portal/overview/summary" in paths
    assert "/api/ifood-portal/deliveries/summary" in paths
    assert "/api/ifood-portal/promotions/summary" in paths


def test_ifood_portal_overview_rbac() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_OVERVIEW)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_OVERVIEW)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_OVERVIEW)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_OVERVIEW)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_OVERVIEW)


def test_ifood_portal_deliveries_rbac() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_DELIVERIES)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_DELIVERIES)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_DELIVERIES)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_DELIVERIES)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_DELIVERIES)


def test_ifood_portal_promotions_rbac() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_PROMOTIONS)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_PROMOTIONS)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_PROMOTIONS)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_PROMOTIONS)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_PROMOTIONS)


def test_ifood_portal_modules_have_no_fake_metrics() -> None:
    from app.api.routes.ifood_portal import _base_modules

    empty = _base_modules(
        overview_available=False,
        financial_available=False,
        operations_available=False,
        cancellations_available=False,
        deliveries_available=False,
        promotions_available=False,
        imports_available=False,
    )
    assert len(empty) == 7
    assert all(m.data_available is False for m in empty)

    with_data = _base_modules(
        overview_available=True,
        financial_available=True,
        operations_available=True,
        cancellations_available=True,
        deliveries_available=True,
        promotions_available=True,
        imports_available=True,
    )
    by_id = {m.id: m for m in with_data}
    assert by_id["visao-geral"].data_available is True
    assert by_id["financeiro"].data_available is True
    assert by_id["operacao"].data_available is True
    assert by_id["cancelamentos"].data_available is True
    assert by_id["entregas"].data_available is True
    assert by_id["promocoes"].data_available is True
    assert by_id["importacoes"].data_available is True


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
        assert "/ifood/promocoes" in routes

    operacional = get_user_permissions(ROLE_OPERACIONAL)["routes"]
    assert "/ifood" not in operacional
    assert not any(r.startswith("/ifood") for r in operacional)
