"""Testes Story 3.1 — fundação persistente de importações iFood Portal."""

from __future__ import annotations

import importlib.util
import uuid
from collections.abc import AsyncGenerator
from pathlib import Path

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.db.base import Base
from app.main import create_app
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
)
from app.models.ifood_portal_import import (
    IfoodPortalImportErrorORM,
    IfoodPortalImportORM,
    sanitize_raw_value_preview,
)
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.services.ifood_portal_import_service import (
    IfoodPortalImportService,
    InvalidImportStatusTransitionError,
    assert_status_transition,
)

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20260802_03_create_ifood_portal_imports.py"
)


@pytest.fixture()
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn,
                tables=[
                    TenantORM.__table__,
                    IfoodPortalImportORM.__table__,
                    IfoodPortalImportErrorORM.__table__,
                ],
            )
        )
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


async def _add_tenant(session: AsyncSession, *, slug: str) -> TenantORM:
    tenant = TenantORM(
        id=str(uuid.uuid4()),
        name=f"Tenant {slug}",
        slug=slug,
        is_active=True,
    )
    session.add(tenant)
    await session.commit()
    return tenant


def _actor(tenant_id: str, role: UserRole = UserRole.ADMIN_TENANT) -> User:
    return User(
        id=str(uuid.uuid4()),
        email=f"{role.value}@example.com",
        full_name="Tester",
        tenant_id=tenant_id,
        role=role,
        is_active=True,
    )


def test_sanitize_preview() -> None:
    assert sanitize_raw_value_preview("  ok  ") == "ok"
    assert sanitize_raw_value_preview("x" * 250).endswith("…")
    assert len(sanitize_raw_value_preview("x" * 250) or "") == 200


def test_status_transitions() -> None:
    assert_status_transition("pending", "uploaded")
    assert_status_transition("validating", "awaiting_store_mapping")
    assert_status_transition("processing", "completed")
    assert_status_transition("processing", "completed_with_errors")
    assert_status_transition("processing", "failed")
    with pytest.raises(InvalidImportStatusTransitionError):
        assert_status_transition("completed", "processing")
    with pytest.raises(InvalidImportStatusTransitionError):
        assert_status_transition("pending", "completed")


def test_ifood_portal_import_permission_roles() -> None:
    assert Permission.IFOOD_PORTAL_IMPORT == "ifood_portal:import"
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_IMPORT)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_IMPORT)
    assert not has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_IMPORT)
    assert not has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_IMPORT)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_IMPORT)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_READ)


@pytest.mark.asyncio
async def test_create_pending_defaults_and_errors(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="imp-a")
    svc = IfoodPortalImportService(db_session)
    row = await svc.create_pending_import(
        tenant_id=tenant.id,
        import_type=IfoodPortalImportType.ORDERS,
    )
    await db_session.commit()
    assert row.status == IfoodPortalImportStatus.PENDING.value
    assert row.total_rows == 0
    assert row.valid_rows == 0
    assert row.file_sha256 is None

    await svc.register_error(
        tenant_id=tenant.id,
        import_id=row.id,
        error_code="LAYOUT_MISSING_COLUMN",
        message="Coluna ausente",
        raw_value_preview="secreto\x00valor",
    )
    await db_session.commit()

    actor = _actor(tenant.id)
    detail = await svc.get_import(actor, row.id)
    assert detail["status"] == "pending"
    errors, total = await svc.list_errors(actor, row.id)
    assert total == 1
    assert errors[0]["raw_value_preview"] is not None
    assert "\x00" not in (errors[0]["raw_value_preview"] or "")


@pytest.mark.asyncio
async def test_transition_and_finalize(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="imp-tr")
    svc = IfoodPortalImportService(db_session)
    row = await svc.create_pending_import(
        tenant_id=tenant.id, import_type=IfoodPortalImportType.CANCELLATIONS
    )
    row = await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    row = await svc.transition_status(row, IfoodPortalImportStatus.VALIDATING)
    row = await svc.transition_status(row, IfoodPortalImportStatus.AWAITING_STORE_MAPPING)
    row = await svc.transition_status(row, IfoodPortalImportStatus.PROCESSING)
    row = await svc.finalize_import(row, with_errors=True)
    assert row.status == IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value
    assert row.completed_at is not None

    with pytest.raises(HTTPException) as exc:
        await svc.transition_status(row, IfoodPortalImportStatus.PROCESSING)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_tenant_isolation(db_session: AsyncSession) -> None:
    t_a = await _add_tenant(db_session, slug="iso-a")
    t_b = await _add_tenant(db_session, slug="iso-b")
    svc = IfoodPortalImportService(db_session)
    row_b = await svc.create_pending_import(
        tenant_id=t_b.id, import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION
    )
    await svc.register_error(
        tenant_id=t_b.id,
        import_id=row_b.id,
        error_code="X",
        message="erro b",
    )
    await db_session.commit()

    actor_a = _actor(t_a.id)
    listed, total = await svc.list_imports(actor_a)
    assert total == 0
    assert listed == []

    with pytest.raises(HTTPException) as exc:
        await svc.get_import(actor_a, row_b.id)
    assert exc.value.status_code == 404

    with pytest.raises(HTTPException) as exc2:
        await svc.list_errors(actor_a, row_b.id)
    assert exc2.value.status_code == 404


@pytest.mark.asyncio
async def test_list_filters_and_summary(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="filt")
    svc = IfoodPortalImportService(db_session)
    await svc.create_pending_import(
        tenant_id=tenant.id, import_type=IfoodPortalImportType.ORDERS
    )
    fin = await svc.create_pending_import(
        tenant_id=tenant.id, import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION
    )
    await svc.transition_status(fin, IfoodPortalImportStatus.UPLOADED)
    await db_session.commit()

    actor = _actor(tenant.id)
    rows, total = await svc.list_imports(
        actor, import_type=IfoodPortalImportType.ORDERS.value
    )
    assert total == 1
    assert rows[0]["import_type"] == "orders"

    uploaded, total_u = await svc.list_imports(actor, status_filter="uploaded")
    assert total_u == 1
    assert uploaded[0]["id"] == fin.id

    summary = await svc.summary_by_status(actor)
    assert summary.get("pending", 0) == 1
    assert summary.get("uploaded", 0) == 1


def test_migration_module_callable() -> None:
    spec = importlib.util.spec_from_file_location("imp_mig", _MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "20260802_03"
    assert module.down_revision == "20260802_02"
    assert callable(module.upgrade)
    assert callable(module.downgrade)


def test_fastapi_registers_import_routes() -> None:
    app = create_app()
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/ifood-portal/imports" in paths
    assert "/api/ifood-portal/imports/summary" in paths
    assert "/api/ifood-portal/imports/{import_id}" in paths
    assert "/api/ifood-portal/imports/{import_id}/errors" in paths
    assert "/api/ifood-portal/imports/{import_id}/validate" in paths
    assert "/api/ifood-portal/imports/{import_id}/stores" in paths
    assert "/api/ifood-portal/imports/{import_id}/stores/{detected_store_id}/map" in paths
    assert "/api/ifood-portal/imports/{import_id}/stores/{detected_store_id}/unmap" in paths
    assert "/api/ifood-portal/imports/{import_id}/continue" in paths
    assert "/api/ifood-portal/imports/{import_id}/process-orders" in paths
    assert "ifood_portal_imports" in Base.metadata.tables
    assert "ifood_portal_import_errors" in Base.metadata.tables
    assert "ifood_portal_import_stores" in Base.metadata.tables
    assert "ifood_portal_orders" in Base.metadata.tables
    assert "ifood_portal_financial_entries" in Base.metadata.tables
    assert "ifood_portal_cancellations" in Base.metadata.tables
    assert (
        "/api/ifood-portal/imports/{import_id}/process-financial-reconciliation"
        in paths
    )
    assert "/api/ifood-portal/imports/{import_id}/process-cancellations" in paths
    assert "/api/ifood-portal/imports/{import_id}/start" in paths


def test_no_public_status_mutation_routes() -> None:
    app = create_app()
    allowed_post_suffixes = (
        "/map",
        "/unmap",
        "/continue",
        "/start",
        "/process-orders",
        "/process-financial-reconciliation",
        "/process-cancellations",
    )
    for route in app.routes:
        path = getattr(route, "path", "") or ""
        methods = getattr(route, "methods", set()) or set()
        if "ifood-portal/imports" not in path:
            continue
        if path.rstrip("/").endswith("/imports") and "POST" in methods:
            continue  # upload Story 3.2
        if path.rstrip("/").endswith("/validate") and "POST" in methods:
            continue  # validate Story 3.3 (não muta status arbitrário via body)
        if path.rstrip("/").endswith(allowed_post_suffixes) and "POST" in methods:
            continue  # mapping/process Stories 3.4–5.1
        assert "PATCH" not in methods
        assert "PUT" not in methods
        assert "DELETE" not in methods
        if "{import_id}" in path:
            assert "POST" not in methods
