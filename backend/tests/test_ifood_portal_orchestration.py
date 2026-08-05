"""Testes Story 3.5 — orquestração async iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import Settings
from app.db.base import Base
from app.integrations.ifood_portal.error_codes import IfoodPortalOrchestrationErrorCode
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
)
from app.models.ifood_portal_financial_entry import IfoodPortalFinancialEntryORM
from app.models.ifood_portal_import import IfoodPortalImportErrorORM, IfoodPortalImportORM
from app.models.ifood_portal_import_store import IfoodPortalImportStoreORM
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.store_external_identifier import StoreExternalIdentifierORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.services.ifood_portal_import_orchestrator import IfoodPortalImportOrchestrator
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path

ORDERS_HEADERS = [
    "ID COMPLETO DO PEDIDO",
    "ID CURTO DO PEDIDO",
    "ID DA LOJA",
    "NOME DA LOJA",
    "DATA E HORA DO PEDIDO",
    "STATUS FINAL DO PEDIDO",
    "VALOR DOS ITENS (R$)",
    "TOTAL PAGO PELO CLIENTE (R$)",
]


@pytest.fixture()
def mock_audit():
    with (
        patch("app.services.ifood_portal_mapping_service.AuditService") as a1,
        patch("app.services.ifood_portal_orders_process_service.AuditService") as a2,
        patch("app.services.ifood_portal_import_orchestrator.AuditService") as a3,
        patch("app.services.ifood_portal_validation_service.AuditService", create=True),
    ):
        for a in (a1, a2, a3):
            a.return_value.log_event = AsyncMock()
        yield


@pytest.fixture()
async def db_session(
    tmp_path: Path,
) -> AsyncGenerator[tuple[AsyncSession, Settings], None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn,
                tables=[
                    TenantORM.__table__,
                    UserRoleORM.__table__,
                    UserAccountORM.__table__,
                    StoreORM.__table__,
                    StoreExternalIdentifierORM.__table__,
                    IfoodPortalImportORM.__table__,
                    IfoodPortalImportErrorORM.__table__,
                    IfoodPortalImportStoreORM.__table__,
                    IfoodPortalOrderORM.__table__,
                    IfoodPortalFinancialEntryORM.__table__,
                ],
            )
        )
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    session = factory()
    settings = Settings(
        ifood_portal_upload_root=str(tmp_path / "uploads"),
        ifood_portal_max_upload_bytes=50 * 1024 * 1024,
    )
    try:
        yield session, settings
    finally:
        await session.close()
        await engine.dispose()


async def _seed(session: AsyncSession, *, slug: str) -> tuple[TenantORM, User]:
    tenant = TenantORM(id=str(uuid.uuid4()), name=slug, slug=slug, is_active=True)
    session.add(tenant)
    if await session.get(UserRoleORM, 2) is None:
        session.add(UserRoleORM(id=2, code=UserRole.ADMIN_TENANT.value, name="Admin"))
    uid = str(uuid.uuid4())
    session.add(
        UserAccountORM(
            id=uid,
            tenant_id=tenant.id,
            role_id=2,
            email=f"{slug}@ex.com",
            full_name="A",
            password_hash="x",
            is_active=True,
        )
    )
    await session.commit()
    return tenant, User(
        id=uid,
        email=f"{slug}@ex.com",
        full_name="A",
        tenant_id=tenant.id,
        role=UserRole.ADMIN_TENANT,
        role_id=2,
        is_active=True,
    )


def _orders_wb(*, store_id: str = "1001") -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Página 1"
    ws.append(ORDERS_HEADERS)
    ws.append(
        [
            str(uuid.uuid4()),
            "0123",
            store_id,
            "Loja",
            "01/07/2026 10:00:00",
            "CONCLUIDO",
            "10,00",
            "12,00",
        ]
    )
    return wb


async def _ensure_store(session: AsyncSession, actor: User, eid: str) -> StoreORM:
    existing = (
        await session.execute(
            select(StoreExternalIdentifierORM).where(
                StoreExternalIdentifierORM.tenant_id == actor.tenant_id,
                StoreExternalIdentifierORM.provider == StoreExternalProvider.IFOOD.value,
                StoreExternalIdentifierORM.external_id == eid,
            )
        )
    ).scalar_one_or_none()
    if existing:
        store = await session.get(StoreORM, existing.store_id)
        assert store is not None
        return store
    store = StoreORM(
        tenant_id=actor.tenant_id,
        name=f"S{eid}",
        slug=f"s-{eid}-{uuid.uuid4().hex[:6]}",
    )
    session.add(store)
    await session.flush()
    session.add(
        StoreExternalIdentifierORM(
            tenant_id=actor.tenant_id,
            store_id=store.id,
            provider=StoreExternalProvider.IFOOD.value,
            external_id=eid,
            is_active=True,
        )
    )
    await session.commit()
    return store


async def _uploaded_orders(
    session: AsyncSession,
    settings: Settings,
    actor: User,
    *,
    with_store: bool = True,
    store_id: str = "1001",
) -> IfoodPortalImportORM:
    if with_store:
        await _ensure_store(session, actor, store_id)
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        uploaded_by_user_id=actor.id,
    )
    key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    _orders_wb(store_id=store_id).save(path)
    row.storage_key = key
    row.original_filename = "o.xlsx"
    row.file_sha256 = uuid.uuid4().hex
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()
    refreshed = await svc.repository.get_by_id_and_tenant(row.id, actor.tenant_id)
    assert refreshed is not None
    return refreshed


@pytest.mark.asyncio
async def test_orchestrate_orders_completed(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="orch-ok")
    imp = await _uploaded_orders(session, settings, actor)
    orch = IfoodPortalImportOrchestrator(
        IfoodPortalImportService(session), settings=settings
    )
    prepared = await orch.prepare_start(actor, imp.id)
    assert prepared["run_id"]
    result = await orch.run(
        tenant_id=actor.tenant_id,
        import_id=imp.id,
        user_id=actor.id,
        run_id=prepared["run_id"],
    )
    assert result["status"] == IfoodPortalImportStatus.COMPLETED.value
    row = await IfoodPortalImportService(session).repository.get_by_id_and_tenant(
        imp.id, actor.tenant_id
    )
    assert row is not None
    assert row.locked_at is None
    assert row.valid_rows == 1
    orders = (
        await session.execute(
            select(IfoodPortalOrderORM).where(IfoodPortalOrderORM.import_id == imp.id)
        )
    ).scalars().all()
    assert len(orders) == 1


@pytest.mark.asyncio
async def test_awaiting_mapping_then_resume(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="orch-map")
    # Sem store prévia → awaiting
    imp = await _uploaded_orders(session, settings, actor, with_store=False)
    orch = IfoodPortalImportOrchestrator(
        IfoodPortalImportService(session), settings=settings
    )
    prepared = await orch.prepare_start(actor, imp.id)
    result = await orch.run(
        tenant_id=actor.tenant_id,
        import_id=imp.id,
        user_id=actor.id,
        run_id=prepared["run_id"],
    )
    assert result["status"] == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value
    row = await IfoodPortalImportService(session).repository.get_by_id_and_tenant(
        imp.id, actor.tenant_id
    )
    assert row is not None
    assert row.locked_at is None

    store = await _ensure_store(session, actor, "1001")
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    listed = await mapping.list_stores(actor, imp.id)
    await mapping.map_store(actor, imp.id, listed["stores"][0]["id"], store_id=store.id)

    resumed = await orch.resume_from_awaiting(actor, imp.id)
    assert resumed["orchestration_scheduled"] is True
    result2 = await orch.run(
        tenant_id=actor.tenant_id,
        import_id=imp.id,
        user_id=actor.id,
        run_id=resumed["run_id"],
    )
    assert result2["status"] == IfoodPortalImportStatus.COMPLETED.value


@pytest.mark.asyncio
async def test_concurrent_lock_and_terminal(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="orch-lock")
    imp = await _uploaded_orders(session, settings, actor)
    orch = IfoodPortalImportOrchestrator(
        IfoodPortalImportService(session), settings=settings
    )
    p1 = await orch.prepare_start(actor, imp.id)
    with pytest.raises(HTTPException) as exc:
        await orch.prepare_start(actor, imp.id)
    assert exc.value.status_code == 409
    assert (
        exc.value.detail["error_code"]
        == IfoodPortalOrchestrationErrorCode.JOB_ALREADY_ACTIVE.value
    )

    await orch.run(
        tenant_id=actor.tenant_id,
        import_id=imp.id,
        user_id=actor.id,
        run_id=p1["run_id"],
    )
    with pytest.raises(HTTPException) as exc2:
        await orch.prepare_start(actor, imp.id)
    assert (
        exc2.value.detail["error_code"]
        == IfoodPortalOrchestrationErrorCode.IMPORT_NOT_ELIGIBLE.value
    )


@pytest.mark.asyncio
async def test_tenant_isolation_start(db_session, mock_audit) -> None:
    session, settings = db_session
    _ta, actor_a = await _seed(session, slug="orch-a")
    _tb, actor_b = await _seed(session, slug="orch-b")
    imp = await _uploaded_orders(session, settings, actor_a)
    orch = IfoodPortalImportOrchestrator(
        IfoodPortalImportService(session), settings=settings
    )
    with pytest.raises(HTTPException) as exc:
        await orch.prepare_start(actor_b, imp.id)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_lock_released_on_validation_failure(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="orch-fail")
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        uploaded_by_user_id=actor.id,
    )
    key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    # workbook inválido (sem colunas)
    wb = Workbook()
    wb.active.append(["foo"])
    wb.save(path)
    row.storage_key = key
    row.original_filename = "bad.xlsx"
    row.file_sha256 = uuid.uuid4().hex
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()

    orch = IfoodPortalImportOrchestrator(svc, settings=settings)
    prepared = await orch.prepare_start(actor, row.id)
    await orch.run(
        tenant_id=actor.tenant_id,
        import_id=row.id,
        user_id=actor.id,
        run_id=prepared["run_id"],
    )
    refreshed = await svc.repository.get_by_id_and_tenant(row.id, actor.tenant_id)
    assert refreshed is not None
    assert refreshed.status == IfoodPortalImportStatus.FAILED.value
    assert refreshed.locked_at is None
