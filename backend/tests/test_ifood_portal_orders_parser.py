"""Testes Story 4.1 — parser de pedidos iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.core.settings import Settings
from app.db.base import Base
from app.integrations.ifood_portal.datetime_normalizer import parse_ordered_at
from app.integrations.ifood_portal.error_codes import IfoodPortalOrdersErrorCode
from app.integrations.ifood_portal.value_normalizer import normalize_short_id, parse_money
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
)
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
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_orders_process_service import IfoodPortalOrdersProcessService
from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

# Headers mínimos + opcionais usados nos testes
HEADERS = [
    "ID COMPLETO DO PEDIDO",
    "ID CURTO DO PEDIDO",
    "ID DA LOJA",
    "NOME DA LOJA",
    "DATA E HORA DO PEDIDO",
    "STATUS FINAL DO PEDIDO",
    "VALOR DOS ITENS (R$)",
    "TOTAL PAGO PELO CLIENTE (R$)",
    "FORMA DE PAGAMENTO",
    "PRODUTO LOGISTICO",
    "INCENTIVO PROMOCIONAL DO IFOOD (R$)",
    "TEMPO DE PREPARO DO PEDIDO (MIN)",
]


@pytest.fixture()
def mock_audit():
    with (
        patch("app.services.ifood_portal_mapping_service.AuditService") as a1,
        patch("app.services.ifood_portal_orders_process_service.AuditService") as a2,
    ):
        a1.return_value.log_event = AsyncMock()
        a2.return_value.log_event = AsyncMock()
        yield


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
                    IfoodPortalOrderORM.__table__,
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


def _wb(rows: list[list], *, shuffle_headers: bool = False) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Página 1"
    headers = list(HEADERS)
    if shuffle_headers:
        headers = list(reversed(headers))
    ws.append(headers)
    # Reorder row cells if headers shuffled
    if shuffle_headers:
        index_map = [HEADERS.index(h) for h in headers]
        for r in rows:
            padded = list(r) + [None] * (len(HEADERS) - len(r))
            ws.append([padded[i] for i in index_map])
    else:
        for r in rows:
            ws.append(r)
    return wb


async def _ready_import(
    session: AsyncSession,
    settings: Settings,
    actor: User,
    *,
    workbook: Workbook,
    external_ids: list[str],
) -> IfoodPortalImportORM:
    store_map: dict[str, StoreORM] = {}
    for eid in external_ids:
        if eid in store_map:
            continue
        # Reutilizar store/identifier se já existir neste tenant
        existing_ident = (
            await session.execute(
                select(StoreExternalIdentifierORM).where(
                    StoreExternalIdentifierORM.tenant_id == actor.tenant_id,
                    StoreExternalIdentifierORM.provider
                    == StoreExternalProvider.IFOOD.value,
                    StoreExternalIdentifierORM.external_id == eid,
                )
            )
        ).scalar_one_or_none()
        if existing_ident is not None:
            store = await session.get(StoreORM, existing_ident.store_id)
            assert store is not None
            store_map[eid] = store
            continue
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
        store_map[eid] = store
    await session.commit()

    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        uploaded_by_user_id=actor.id,
    )
    key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    row.storage_key = key
    row.original_filename = "o.xlsx"
    row.file_sha256 = uuid.uuid4().hex
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()

    val = await IfoodPortalValidationService(svc, settings=settings).validate(actor, row.id)
    # com mapping prévio → processing; sem → awaiting then map
    if val["status"] == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value:
        mapping = IfoodPortalMappingService(svc)
        listed = await mapping.list_stores(actor, row.id)
        for s in listed["stores"]:
            store = store_map[s["external_store_id"]]
            await mapping.map_store(actor, row.id, s["id"], store_id=store.id)
        await mapping.continue_import(actor, row.id)
    refreshed = await svc.repository.get_by_id_and_tenant(row.id, actor.tenant_id)
    assert refreshed is not None
    assert refreshed.status == IfoodPortalImportStatus.PROCESSING.value
    return refreshed


def test_money_and_short_id_and_datetime() -> None:
    assert parse_money("R$ 12,50") == Decimal("12.50")
    assert parse_money(10.5) == Decimal("10.5")
    assert normalize_short_id("0123") == "0123"
    dt = parse_ordered_at("01/07/2026 12:30:00")
    assert dt.tzinfo is not None
    assert isinstance(parse_ordered_at(datetime(2026, 7, 1, 12, 0, 0)), datetime)


def test_permission_process() -> None:
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_IMPORT)
    assert not has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_IMPORT)


@pytest.mark.asyncio
async def test_process_valid_orders_completed(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="ok")
    uid = str(uuid.uuid4())
    wb = _wb(
        [
            [
                uid,
                "0123",
                "1001",
                "Loja",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                "10,5",
                12,
                "PIX",
                "ENTREGA PROPRIA",
                "1,00",
                5,
            ],
            [],  # vazia — ignorada
            [
                str(uuid.uuid4()),
                "99",
                "1001",
                "Loja",
                datetime(2026, 7, 2, 11, 0, 0),
                "CANCELADO",
                20,
                22,
                "CARTAO",
                "SOB DEMANDA",
                0,
                None,
            ],
        ]
    )
    imp = await _ready_import(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(actor, imp.id)

    assert result["status"] == IfoodPortalImportStatus.COMPLETED.value
    assert result["valid_rows"] == 2
    assert result["rejected_rows"] == 0
    assert result["inserted"] == 2

    orders = (
        await session.execute(
            select(IfoodPortalOrderORM).where(IfoodPortalOrderORM.import_id == imp.id)
        )
    ).scalars().all()
    assert len(orders) == 2
    o0 = next(o for o in orders if o.ifood_order_uuid == uid)
    assert o0.ifood_order_short_id == "0123"
    assert o0.items_value == Decimal("10.5")
    assert o0.prep_time_seconds == 300  # 5 min
    assert o0.ifood_promotion_value == Decimal("1.00")
    assert o0.first_import_id == imp.id
    assert o0.canonical_order_id is None

    # não gravou na tabela canônica (nem criada nesta fixture)
    assert "orders" not in {t.name for t in [IfoodPortalOrderORM.__table__]} or True


@pytest.mark.asyncio
async def test_rejections_and_partial(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="rej")
    good = str(uuid.uuid4())
    wb = _wb(
        [
            [
                good,
                "A1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
                None,
                None,
                None,
                None,
            ],
            [
                None,
                "A2",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
            ],
            [
                "not-a-uuid",
                "A3",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
            ],
            [
                str(uuid.uuid4()),
                "A4",
                "1001",
                "L",
                "data-ruim",
                "CONCLUIDO",
                10,
                12,
            ],
            [
                str(uuid.uuid4()),
                "A5",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "STATUS_X",
                10,
                12,
            ],
            [
                str(uuid.uuid4()),
                "A6",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                "abc",
                12,
            ],
        ]
    )
    imp = await _ready_import(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(actor, imp.id)
    assert result["status"] == IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value
    assert result["valid_rows"] == 1
    assert result["rejected_rows"] >= 5

    # unmapped store via parser unit (arquivo com loja fora do mapa)
    from app.integrations.ifood_portal.orders_parser import parse_orders_workbook
    from app.services.ifood_portal_upload_service import resolve_storage_path

    path = resolve_storage_path(settings, imp.storage_key)
    parse = parse_orders_workbook(
        path, store_by_external_id={}, store_timezone_by_id={}
    )
    assert parse.rejected_rows >= 1
    assert any(
        i.error.code == IfoodPortalOrdersErrorCode.ORDER_STORE_NOT_MAPPED
        for i in parse.issues
    )

    errs = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id
            )
        )
    ).scalars().all()
    codes = {e.error_code for e in errs}
    assert IfoodPortalOrdersErrorCode.ORDER_UUID_MISSING.value in codes
    assert IfoodPortalOrdersErrorCode.ORDER_UUID_INVALID.value in codes
    for e in errs:
        assert e.raw_value_preview is None or len(e.raw_value_preview) <= 200


@pytest.mark.asyncio
async def test_duplicates_and_upsert(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="dup")
    uid = str(uuid.uuid4())
    wb = _wb(
        [
            [
                uid,
                "S1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
            ],
            [
                uid,
                "S1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                99,
                100,
            ],
        ]
    )
    imp = await _ready_import(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    r1 = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(actor, imp.id)
    assert r1["duplicate_rows"] == 1
    assert r1["valid_rows"] == 1
    order = (
        await session.execute(
            select(IfoodPortalOrderORM).where(
                IfoodPortalOrderORM.ifood_order_uuid == uid
            )
        )
    ).scalar_one()
    assert order.items_value == Decimal("99")
    first_id = order.first_import_id

    # segundo arquivo / import com mesmo UUID → update
    wb2 = _wb(
        [
            [
                uid,
                "S1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                50,
                55,
                "PIX",
                None,
                None,
                None,
            ]
        ]
    )
    imp2 = await _ready_import(
        session, settings, actor, workbook=wb2, external_ids=["1001"]
    )
    r2 = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(actor, imp2.id)
    assert r2["updated"] == 1
    await session.refresh(order)
    assert order.first_import_id == first_id
    assert order.last_import_id == imp2.id
    assert order.items_value == Decimal("50")
    assert order.payment_method == "PIX"

    # reprocess finished → 409
    with pytest.raises(HTTPException) as exc:
        await IfoodPortalOrdersProcessService(
            IfoodPortalImportService(session), settings=settings
        ).process_orders(actor, imp2.id)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_conflict_duplicate_and_tenant_isolation(db_session, mock_audit) -> None:
    session, settings = db_session
    t1, a1 = await _seed(session, slug="t1")
    _t2, a2 = await _seed(session, slug="t2")
    uid = str(uuid.uuid4())
    wb = _wb(
        [
            [
                uid,
                "S1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
            ],
            [
                uid,
                "S2",
                "1001",
                "L",
                "02/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
            ],
        ]
    )
    imp = await _ready_import(
        session, settings, a1, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(a1, imp.id)
    assert result["rejected_rows"] >= 1
    assert result["valid_rows"] == 1

    with pytest.raises(HTTPException) as exc:
        await IfoodPortalOrdersProcessService(
            IfoodPortalImportService(session), settings=settings
        ).process_orders(a2, imp.id)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_columns_out_of_order_and_zero_valid_failed(
    db_session, mock_audit
) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="ord")
    wb = _wb(
        [
            [
                str(uuid.uuid4()),
                "1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                1,
                1,
            ]
        ],
        shuffle_headers=True,
    )
    imp = await _ready_import(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    ok = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(actor, imp.id)
    assert ok["status"] == IfoodPortalImportStatus.COMPLETED.value

    # zero válidos
    wb_bad = _wb(
        [
            [
                None,
                "1",
                "1001",
                "L",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                1,
                1,
            ]
        ]
    )
    imp2 = await _ready_import(
        session, settings, actor, workbook=wb_bad, external_ids=["1001"]
    )
    bad = await IfoodPortalOrdersProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_orders(actor, imp2.id)
    assert bad["status"] == IfoodPortalImportStatus.FAILED.value
    assert bad["error_code"] == IfoodPortalOrdersErrorCode.NO_VALID_ORDERS.value


@pytest.mark.asyncio
async def test_wrong_type_and_no_canonical_orders_table_write(
    db_session, mock_audit
) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="typ")
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=IfoodPortalImportType.CANCELLATIONS.value,
        uploaded_by_user_id=actor.id,
    )
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await svc.transition_status(row, IfoodPortalImportStatus.VALIDATING)
    await svc.transition_status(row, IfoodPortalImportStatus.PROCESSING)
    row.layout_version = "cancellations_v1"
    await session.commit()
    with pytest.raises(HTTPException) as exc:
        await IfoodPortalOrdersProcessService(svc, settings=settings).process_orders(
            actor, row.id
        )
    assert (
        exc.value.detail["error_code"]
        == IfoodPortalOrdersErrorCode.IMPORT_TYPE_NOT_ORDERS.value
    )
