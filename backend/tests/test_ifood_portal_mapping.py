"""Testes Story 3.4 — mapping de lojas e continue."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from pydantic import ValidationError
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.core.settings import Settings
from app.db.base import Base
from app.integrations.ifood_portal.error_codes import IfoodPortalMappingErrorCode
from app.integrations.ifood_portal.layout_registry import get_layout
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
    IfoodPortalStoreMappingStatus,
)
from app.models.ifood_portal_import import IfoodPortalImportErrorORM, IfoodPortalImportORM
from app.models.ifood_portal_import_store import IfoodPortalImportStoreORM
from app.models.store import StoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.store_external_identifier import StoreExternalIdentifierORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.schemas.ifood_portal_import import IfoodPortalMapStoreRequest
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

ORDERS_HEADERS = [
    "ID COMPLETO DO PEDIDO",
    "ID CURTO DO PEDIDO",
    "ID DA LOJA",
    "DATA E HORA DO PEDIDO",
    "STATUS FINAL DO PEDIDO",
    "VALOR DOS ITENS (R$)",
    "TOTAL PAGO PELO CLIENTE (R$)",
]


@pytest.fixture()
def mock_audit():
    with patch("app.services.ifood_portal_mapping_service.AuditService") as audit_cls:
        audit_cls.return_value.log_event = AsyncMock()
        yield audit_cls


@pytest.fixture()
async def db_session(tmp_path: Path) -> AsyncGenerator[tuple[AsyncSession, Settings], None]:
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


async def _seed(
    session: AsyncSession, *, slug: str, role: UserRole = UserRole.ADMIN_TENANT
) -> tuple[TenantORM, User]:
    tenant = TenantORM(id=str(uuid.uuid4()), name=f"T {slug}", slug=slug, is_active=True)
    session.add(tenant)
    role_ids = {
        UserRole.DEV_ADMIN_GLOBAL: 1,
        UserRole.ADMIN_TENANT: 2,
        UserRole.DIRETORIA: 3,
        UserRole.GERENCIA: 4,
        UserRole.OPERACIONAL: 5,
    }
    rid = role_ids[role]
    if await session.get(UserRoleORM, rid) is None:
        session.add(UserRoleORM(id=rid, code=role.value, name=role.value))
    user_id = str(uuid.uuid4())
    session.add(
        UserAccountORM(
            id=user_id,
            tenant_id=tenant.id,
            role_id=rid,
            email=f"{slug}-{user_id[:8]}@example.com",
            full_name="Mapper",
            password_hash="x",
            is_active=True,
        )
    )
    await session.commit()
    return tenant, User(
        id=user_id,
        email=f"{slug}@example.com",
        full_name="Mapper",
        tenant_id=tenant.id,
        role=role,
        role_id=rid,
        is_active=True,
    )


def _orders_wb(store_ids: list[str]) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Página 1"
    ws.append(ORDERS_HEADERS)
    for i, sid in enumerate(store_ids):
        ws.append(
            [
                f"uuid-{i}",
                f"S{i}",
                sid,
                f"0{i+1}/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
            ]
        )
    return wb


async def _awaiting_import(
    session: AsyncSession,
    settings: Settings,
    actor: User,
    *,
    store_external_ids: list[str],
) -> IfoodPortalImportORM:
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        uploaded_by_user_id=actor.id,
    )
    storage_key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, storage_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    _orders_wb(store_external_ids).save(path)
    row.storage_key = storage_key
    row.original_filename = "synthetic.xlsx"
    row.file_sha256 = "b" * 64
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()
    result = await IfoodPortalValidationService(svc, settings=settings).validate(
        actor, row.id
    )
    assert result["status"] == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value
    refreshed = await svc.repository.get_by_id_and_tenant(row.id, actor.tenant_id)
    assert refreshed is not None
    return refreshed


async def _make_store(
    session: AsyncSession, tenant_id: str, *, slug: str, active: bool = True
) -> StoreORM:
    store = StoreORM(
        tenant_id=tenant_id, name=slug, slug=slug, is_active=active
    )
    session.add(store)
    await session.commit()
    await session.refresh(store)
    return store


def test_permission_matrix_mapping() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_IMPORT)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_IMPORT)
    for role in (UserRole.DIRETORIA, UserRole.GERENCIA, UserRole.OPERACIONAL):
        assert not has_permission(role, Permission.IFOOD_PORTAL_IMPORT)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_READ)


def test_map_payload_rejects_extra_fields() -> None:
    with pytest.raises(ValidationError):
        IfoodPortalMapStoreRequest.model_validate(
            {
                "store_id": "x",
                "tenant_id": "evil",
                "provider": "saipos",
                "external_store_id": "hack",
            }
        )


@pytest.mark.asyncio
async def test_map_creates_identifier_and_continue(
    db_session, mock_audit
) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="map-ok")
    store = await _make_store(session, tenant.id, slug="centro")
    imp = await _awaiting_import(
        session, settings, actor, store_external_ids=["1001"]
    )
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    listed = await mapping.list_stores(actor, imp.id)
    detected_id = listed["stores"][0]["id"]

    mapped = await mapping.map_store(
        actor, imp.id, detected_id, store_id=store.id
    )
    assert mapped["identifier_action"] == "created"
    assert mapped["store"]["mapping_status"] == IfoodPortalStoreMappingStatus.MAPPED.value
    assert mapped["store"]["provider"] == StoreExternalProvider.IFOOD.value
    assert mapped["pending_count"] == 0

    idents = await session.execute(
        select(StoreExternalIdentifierORM).where(
            StoreExternalIdentifierORM.tenant_id == tenant.id
        )
    )
    ident = idents.scalar_one()
    assert ident.provider == "ifood"
    assert ident.external_id == "1001"
    assert ident.store_id == store.id

    cont = await mapping.continue_import(actor, imp.id)
    assert cont["status"] == IfoodPortalImportStatus.PROCESSING.value
    assert cont["detected_store_count"] == 1

    # idempotente
    cont2 = await mapping.continue_import(actor, imp.id)
    assert cont2["status"] == IfoodPortalImportStatus.PROCESSING.value

    # sem criar store extra
    sc = await session.execute(
        select(func.count()).select_from(StoreORM).where(StoreORM.tenant_id == tenant.id)
    )
    assert int(sc.scalar_one()) == 1


@pytest.mark.asyncio
async def test_map_reuse_active_and_conflict_other_store(
    db_session, mock_audit
) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="reuse")
    store_a = await _make_store(session, tenant.id, slug="a")
    store_b = await _make_store(session, tenant.id, slug="b")

    imp2 = await _awaiting_import(
        session, settings, actor, store_external_ids=["2002"]
    )
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    detected = (await mapping.list_stores(actor, imp2.id))["stores"][0]

    r1 = await mapping.map_store(actor, imp2.id, detected["id"], store_id=store_a.id)
    assert r1["identifier_action"] == "created"
    r2 = await mapping.map_store(actor, imp2.id, detected["id"], store_id=store_a.id)
    assert r2["identifier_action"] == "reused"

    with pytest.raises(HTTPException) as exc:
        await mapping.map_store(actor, imp2.id, detected["id"], store_id=store_b.id)
    assert exc.value.status_code == 409
    assert (
        exc.value.detail["error_code"]
        == IfoodPortalMappingErrorCode.MAPPING_ALREADY_POINTS_TO_OTHER_STORE.value
    )


@pytest.mark.asyncio
async def test_inactive_requires_reactivate(db_session, mock_audit) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="inact")
    store = await _make_store(session, tenant.id, slug="s")
    session.add(
        StoreExternalIdentifierORM(
            tenant_id=tenant.id,
            store_id=store.id,
            provider="ifood",
            external_id="1001",
            is_active=False,
        )
    )
    await session.commit()
    imp = await _awaiting_import(
        session, settings, actor, store_external_ids=["1001"]
    )
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    detected = (await mapping.list_stores(actor, imp.id))["stores"][0]
    assert detected["mapping_status"] == IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value

    with pytest.raises(HTTPException) as exc:
        await mapping.map_store(actor, imp.id, detected["id"], store_id=store.id)
    assert (
        exc.value.detail["error_code"]
        == IfoodPortalMappingErrorCode.EXTERNAL_IDENTIFIER_INACTIVE.value
    )

    ok = await mapping.map_store(
        actor,
        imp.id,
        detected["id"],
        store_id=store.id,
        reactivate_existing=True,
    )
    assert ok["identifier_action"] == "reactivated"
    assert ok["store"]["mapping_status"] == IfoodPortalStoreMappingStatus.MAPPED.value


@pytest.mark.asyncio
async def test_inactive_store_and_tenant_isolation(db_session, mock_audit) -> None:
    session, settings = db_session
    t1, a1 = await _seed(session, slug="iso1")
    t2, a2 = await _seed(session, slug="iso2")
    store1 = await _make_store(session, t1.id, slug="s1")
    store2 = await _make_store(session, t2.id, slug="s2")
    inactive = await _make_store(session, t1.id, slug="dead", active=False)

    imp = await _awaiting_import(
        session, settings, a1, store_external_ids=["1001"]
    )
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    detected = (await mapping.list_stores(a1, imp.id))["stores"][0]

    with pytest.raises(HTTPException) as e404:
        await mapping.map_store(a2, imp.id, detected["id"], store_id=store2.id)
    assert e404.value.status_code == 404

    with pytest.raises(HTTPException) as e404b:
        await mapping.map_store(a1, imp.id, detected["id"], store_id=store2.id)
    assert e404b.value.status_code == 404

    with pytest.raises(HTTPException) as e409:
        await mapping.map_store(a1, imp.id, detected["id"], store_id=inactive.id)
    assert e409.value.detail["error_code"] == IfoodPortalMappingErrorCode.STORE_INACTIVE.value

    # store de outra importação
    imp_b = await _awaiting_import(
        session, settings, a1, store_external_ids=["3003"]
    )
    other = (await mapping.list_stores(a1, imp_b.id))["stores"][0]
    with pytest.raises(HTTPException) as e404c:
        await mapping.map_store(a1, imp.id, other["id"], store_id=store1.id)
    assert e404c.value.status_code == 404


@pytest.mark.asyncio
async def test_partial_mapping_continue_409_and_unmap(
    db_session, mock_audit
) -> None:
    session, settings = db_session
    tenant, actor = await _seed(session, slug="partial")
    store = await _make_store(session, tenant.id, slug="only")
    imp = await _awaiting_import(
        session, settings, actor, store_external_ids=["1001", "1002"]
    )
    mapping = IfoodPortalMappingService(IfoodPortalImportService(session))
    stores = (await mapping.list_stores(actor, imp.id))["stores"]
    await mapping.map_store(actor, imp.id, stores[0]["id"], store_id=store.id)

    with pytest.raises(HTTPException) as exc:
        await mapping.continue_import(actor, imp.id)
    assert exc.value.status_code == 409
    assert (
        exc.value.detail["error_code"]
        == IfoodPortalMappingErrorCode.MAPPING_STILL_PENDING.value
    )
    assert len(exc.value.detail["pending_detected_store_ids"]) == 1

    # map second, then unmap first → still pending
    await mapping.map_store(actor, imp.id, stores[1]["id"], store_id=store.id)
    un = await mapping.unmap_store(actor, imp.id, stores[0]["id"] if False else stores[0]["id"])
    # refresh stores[0] id still valid
    assert un["store"]["mapping_status"] != IfoodPortalStoreMappingStatus.MAPPED.value
    # identifier global still exists for first external if we mapped stores[0]
    idents = await session.execute(
        select(func.count())
        .select_from(StoreExternalIdentifierORM)
        .where(StoreExternalIdentifierORM.tenant_id == tenant.id)
    )
    assert int(idents.scalar_one()) >= 1

    # remap both and continue
    listed = await mapping.list_stores(actor, imp.id)
    for s in listed["stores"]:
        if s["mapping_status"] != IfoodPortalStoreMappingStatus.MAPPED.value:
            await mapping.map_store(actor, imp.id, s["id"], store_id=store.id)
    cont = await mapping.continue_import(actor, imp.id)
    assert cont["status"] == IfoodPortalImportStatus.PROCESSING.value

    with pytest.raises(HTTPException) as e_map:
        await mapping.map_store(
            actor, imp.id, listed["stores"][0]["id"], store_id=store.id
        )
    assert (
        e_map.value.detail["error_code"]
        == IfoodPortalMappingErrorCode.IMPORT_NOT_AWAITING_STORE_MAPPING.value
    )


@pytest.mark.asyncio
async def test_layout_minima_still_detects(db_session, mock_audit) -> None:
    """Workbook só com colunas mínimas de pedidos (sem logístico/canal)."""
    session, settings = db_session
    _t, actor = await _seed(session, slug="minlay")
    layout = get_layout("orders_v1")
    assert layout is not None
    assert "logistics_product" not in {c.key for c in layout.required_columns}

    imp = await _awaiting_import(
        session, settings, actor, store_external_ids=["9001"]
    )
    assert imp.status == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value
    assert imp.layout_version == "orders_v1"
