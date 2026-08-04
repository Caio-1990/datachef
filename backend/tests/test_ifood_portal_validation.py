"""Testes Story 3.3 — validação de layout / lojas iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import date
from pathlib import Path

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.core.settings import Settings
from app.db.base import Base
from app.integrations.ifood_portal.column_normalizer import normalize_header
from app.integrations.ifood_portal.error_codes import IfoodPortalLayoutErrorCode
from app.integrations.ifood_portal.layout_detector import (
    detect_best_layout,
    detect_layout_for_declared_type,
)
from app.integrations.ifood_portal.layout_registry import get_layout, list_layouts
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
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

# --- helpers workbook ---

ORDERS_HEADERS = [
    "ID COMPLETO DO PEDIDO",
    "ID CURTO DO PEDIDO",
    "ID DA LOJA",
    "NOME DA LOJA",
    "DATA E HORA DO PEDIDO",
    "STATUS FINAL DO PEDIDO",
    "VALOR DOS ITENS (R$)",
    "TOTAL PAGO PELO CLIENTE (R$)",
    "FORMA DE PAGAMENTO",
    "TIPO DE ENTREGA",
    "PRODUTO LOGISTICO",
    "CANAL DE VENDA",
]

FINANCIAL_HEADERS = [
    "competencia",
    "fato_gerador",
    "tipo_lancamento",
    "descricao_lancamento",
    "valor",
    "loja_id",
    "loja_id_curto",
    "pedido_associado_ifood",
]

CANCELLATIONS_HEADERS = [
    "Nome da marca",
    "Nome da loja",
    "Id da loja",
    "Id do pedido",
    "Data e hora do pedido",
    "Status do pedido",
    "Motivo do cancelamento",
    "Valor total do cancelamento com entrega (R$)",
]


def _save_wb(wb: Workbook, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


def _orders_wb(
    *,
    rows: list[list] | None = None,
    headers: list[str] | None = None,
    sheet_name: str = "Página 1",
) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = sheet_name
    hdrs = headers or ORDERS_HEADERS
    ws.append(hdrs)
    if rows is None:
        rows = [
            [
                "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
                "ABC1",
                "1001",
                "Loja Centro",
                "01/07/2026 12:00:00",
                "CONCLUIDO",
                50,
                55,
                "PIX",
                "ENTREGA",
                "ENTREGA PROPRIA",
                "iFood",
            ]
        ]
    for r in rows:
        ws.append(r)
    return wb


def _financial_wb(*, rows: list[list] | None = None) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório de Conciliação"
    ws.append(FINANCIAL_HEADERS)
    if rows is None:
        rows = [
            [
                "2026-07",
                "Venda",
                "Entrada Financeira",
                "Repasse",
                -10.5,
                "uuid-loja-1",
                "1001",
                None,
            ]
        ]
    for r in rows:
        ws.append(r)
    return wb


def _cancellations_wb(*, rows: list[list] | None = None) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório de cancelamentos"
    ws.append(CANCELLATIONS_HEADERS)
    if rows is None:
        rows = [
            [
                "Marca X",
                "Loja Centro",
                "1001",
                "ABC1",
                "2026-07-01 12:00:00",
                "TOTAL",
                "Cliente desistiu",
                55,
            ]
        ]
    for r in rows:
        ws.append(r)
    return wb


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


async def _seed_tenant_and_user(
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
            full_name="Validator",
            password_hash="x",
            is_active=True,
        )
    )
    await session.commit()
    actor = User(
        id=user_id,
        email=f"{slug}@example.com",
        full_name="Validator",
        tenant_id=tenant.id,
        role=role,
        role_id=rid,
        is_active=True,
    )
    return tenant, actor


async def _create_uploaded(
    session: AsyncSession,
    settings: Settings,
    actor: User,
    *,
    import_type: str,
    workbook: Workbook,
) -> IfoodPortalImportORM:
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=import_type,
        uploaded_by_user_id=actor.id,
    )
    storage_key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, storage_key)
    _save_wb(workbook, path)
    row.storage_key = storage_key
    row.original_filename = "synthetic.xlsx"
    row.file_sha256 = "a" * 64
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()
    return row


async def _add_ifood_identifier(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    external_id: str,
    is_active: bool = True,
) -> StoreExternalIdentifierORM:
    ident = StoreExternalIdentifierORM(
        tenant_id=tenant_id,
        store_id=store_id,
        provider=StoreExternalProvider.IFOOD.value,
        external_id=external_id,
        external_name="ext",
        is_active=is_active,
    )
    session.add(ident)
    await session.commit()
    await session.refresh(ident)
    return ident


# --- unit: normalizer / registry / detector ---


def test_normalize_header() -> None:
    assert normalize_header("  ID  DA\nLOJA  ") == "id da loja"
    assert normalize_header("Competência") == "competencia"
    assert normalize_header("loja_id_curto") == "loja id curto"


def test_layouts_registered() -> None:
    versions = {L.version for L in list_layouts()}
    assert versions == {"orders_v1", "financial_reconciliation_v1", "cancellations_v1"}


def test_detect_orders_v1_out_of_order_and_alias() -> None:
    # colunas fora de ordem + alias PRODUTO LOGÍSTICO
    headers = list(reversed(ORDERS_HEADERS))
    headers[headers.index("PRODUTO LOGISTICO")] = "PRODUTO LOGÍSTICO"
    layout, missing, matched, total = detect_best_layout(headers)
    assert layout is not None
    assert layout.version == "orders_v1"
    assert matched == total
    assert missing == []


def test_orders_missing_required() -> None:
    headers = [h for h in ORDERS_HEADERS if h != "ID COMPLETO DO PEDIDO"]
    result = detect_layout_for_declared_type(
        declared_type=IfoodPortalImportType.ORDERS,
        original_headers=headers,
        sheet_name="Página 1",
        header_row_index=1,
    )
    assert result.error_code == IfoodPortalLayoutErrorCode.REQUIRED_COLUMNS_MISSING
    assert any("ID COMPLETO" in m for m in result.missing_required)


def test_type_mismatch_orders_vs_financial() -> None:
    result = detect_layout_for_declared_type(
        declared_type=IfoodPortalImportType.ORDERS,
        original_headers=FINANCIAL_HEADERS,
        sheet_name="x",
        header_row_index=1,
    )
    assert result.error_code == IfoodPortalLayoutErrorCode.IMPORT_TYPE_MISMATCH


# --- integration validation ---


@pytest.mark.asyncio
async def test_validate_orders_period_and_store(db_session) -> None:
    session, settings = db_session
    tenant, actor = await _seed_tenant_and_user(session, slug="ord-ok")
    store = StoreORM(tenant_id=tenant.id, name="Centro", slug="centro")
    session.add(store)
    await session.commit()
    await _add_ifood_identifier(
        session, tenant_id=tenant.id, store_id=store.id, external_id="1001"
    )

    wb = _orders_wb(
        rows=[
            [
                "u1",
                "A1",
                "1001",
                "Loja Centro",
                "01/07/2026 10:00:00",
                "CONCLUIDO",
                10,
                12,
                "PIX",
                "ENTREGA",
                "ENTREGA PROPRIA",
                "iFood",
            ],
            [
                "u2",
                "A2",
                "1001",
                "Loja Centro",
                "31/07/2026 22:00:00",
                "CONCLUIDO",
                20,
                22,
                "PIX",
                "ENTREGA",
                "ENTREGA PROPRIA",
                "iFood",
            ],
        ]
    )
    row = await _create_uploaded(
        session, settings, actor, import_type=IfoodPortalImportType.ORDERS.value, workbook=wb
    )
    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)

    assert result["status"] == IfoodPortalImportStatus.PROCESSING.value
    assert result["layout_version"] == "orders_v1"
    assert result["period_start"] == date(2026, 7, 1)
    assert result["period_end"] == date(2026, 7, 31)
    assert result["total_rows"] == 2
    assert result["detected_store_count"] == 1
    assert result["valid_rows"] == 0
    assert result["stores"][0]["mapping_status"] == IfoodPortalStoreMappingStatus.MAPPED.value
    assert result["stores"][0]["store_id"] == store.id


@pytest.mark.asyncio
async def test_validate_multiple_stores_mixed_mapping(db_session) -> None:
    session, settings = db_session
    tenant, actor = await _seed_tenant_and_user(session, slug="multi")
    store = StoreORM(tenant_id=tenant.id, name="A", slug="a")
    session.add(store)
    await session.commit()
    await _add_ifood_identifier(
        session, tenant_id=tenant.id, store_id=store.id, external_id="1001", is_active=True
    )
    await _add_ifood_identifier(
        session,
        tenant_id=tenant.id,
        store_id=store.id,
        external_id="1002",
        is_active=False,
    )
    # 1003 sem vínculo

    wb = _orders_wb(
        rows=[
            [
                "u1", "A1", "1001", "A", "01/07/2026 10:00:00",
                "CONCLUIDO", 1, 1, "PIX", "E", "P", "iFood",
            ],
            [
                "u2", "A2", "1002", "B", "02/07/2026 10:00:00",
                "CONCLUIDO", 1, 1, "PIX", "E", "P", "iFood",
            ],
            [
                "u3", "A3", "1003", "C", "03/07/2026 10:00:00",
                "CONCLUIDO", 1, 1, "PIX", "E", "P", "iFood",
            ],
        ]
    )
    row = await _create_uploaded(
        session, settings, actor, import_type=IfoodPortalImportType.ORDERS.value, workbook=wb
    )
    # segundo identifier na mesma store — ok pela constraint (external_id diferente)
    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)

    assert result["status"] == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value
    statuses = {s["external_store_id"]: s["mapping_status"] for s in result["stores"]}
    assert statuses["1001"] == IfoodPortalStoreMappingStatus.MAPPED.value
    assert statuses["1002"] == IfoodPortalStoreMappingStatus.INACTIVE_MAPPING.value
    assert statuses["1003"] == IfoodPortalStoreMappingStatus.UNMAPPED.value
    assert result["detected_store_count"] == 3

    # não criou stores extras
    from sqlalchemy import func, select

    store_count = await session.execute(
        select(func.count()).select_from(StoreORM).where(StoreORM.tenant_id == tenant.id)
    )
    assert int(store_count.scalar_one()) == 1
    ident_count = await session.execute(
        select(func.count())
        .select_from(StoreExternalIdentifierORM)
        .where(StoreExternalIdentifierORM.tenant_id == tenant.id)
    )
    assert int(ident_count.scalar_one()) == 2


@pytest.mark.asyncio
async def test_financial_competence_and_optional_order(db_session) -> None:
    session, settings = db_session
    _t, actor = await _seed_tenant_and_user(session, slug="fin")
    wb = _financial_wb(
        rows=[
            ["2026-07", "Venda", "Entrada", "x", -5, "uuid1", "1001", None],
            ["2026-07", "Venda", "Entrada", "y", 10, "uuid1", "1001", "pedido-uuid"],
        ]
    )
    row = await _create_uploaded(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION.value,
        workbook=wb,
    )
    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)
    assert result["layout_version"] == "financial_reconciliation_v1"
    assert result["period_start"] == date(2026, 7, 1)
    assert result["period_end"] == date(2026, 7, 31)
    assert result["status"] == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value
    # valores financeiros não interpretados — sem tabelas de facts
    assert result["valid_rows"] == 0


@pytest.mark.asyncio
async def test_cancellations_short_id_no_order_match(db_session) -> None:
    session, settings = db_session
    _t, actor = await _seed_tenant_and_user(session, slug="can")
    wb = _cancellations_wb()
    row = await _create_uploaded(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.CANCELLATIONS.value,
        workbook=wb,
    )
    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)
    assert result["layout_version"] == "cancellations_v1"
    assert result["period_start"] == date(2026, 7, 1)
    assert result["stores"][0]["external_store_id"] == "1001"
    # sem tabela de pedidos portal — apenas validação
    assert result["status"] == IfoodPortalImportStatus.AWAITING_STORE_MAPPING.value


@pytest.mark.asyncio
async def test_type_mismatch_fails(db_session) -> None:
    session, settings = db_session
    _t, actor = await _seed_tenant_and_user(session, slug="mm")
    row = await _create_uploaded(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.ORDERS.value,
        workbook=_financial_wb(),
    )
    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)
    assert result["status"] == IfoodPortalImportStatus.FAILED.value
    assert result["error_code"] == IfoodPortalLayoutErrorCode.IMPORT_TYPE_MISMATCH.value
    assert "Traceback" not in (result["error_message"] or "")


@pytest.mark.asyncio
async def test_missing_file_and_invalid_status(db_session) -> None:
    session, settings = db_session
    _t, actor = await _seed_tenant_and_user(session, slug="miss")
    row = await _create_uploaded(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.ORDERS.value,
        workbook=_orders_wb(),
    )
    path = resolve_storage_path(settings, row.storage_key)
    path.unlink()
    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)
    assert result["status"] == IfoodPortalImportStatus.FAILED.value
    assert result["error_code"] == IfoodPortalLayoutErrorCode.STORAGE_FILE_NOT_FOUND.value

    # revalidar failed → 409
    with pytest.raises(HTTPException) as exc:
        await IfoodPortalValidationService(
            IfoodPortalImportService(session), settings=settings
        ).validate(actor, row.id)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_tenant_isolation_validate_and_stores(db_session) -> None:
    session, settings = db_session
    t1, a1 = await _seed_tenant_and_user(session, slug="iso-a")
    _t2, a2 = await _seed_tenant_and_user(session, slug="iso-b")
    row = await _create_uploaded(
        session, settings, a1, import_type=IfoodPortalImportType.ORDERS.value, workbook=_orders_wb()
    )
    await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(a1, row.id)

    with pytest.raises(HTTPException) as exc:
        await IfoodPortalValidationService(
            IfoodPortalImportService(session), settings=settings
        ).validate(a2, row.id)
    assert exc.value.status_code == 404

    with pytest.raises(HTTPException) as exc2:
        await IfoodPortalValidationService(
            IfoodPortalImportService(session), settings=settings
        ).list_stores(a2, row.id)
    assert exc2.value.status_code == 404

    stores = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).list_stores(a1, row.id)
    assert stores["total"] >= 1


@pytest.mark.asyncio
async def test_corrupt_workbook_sanitized_error(db_session) -> None:
    session, settings = db_session
    _t, actor = await _seed_tenant_and_user(session, slug="badwb")
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        uploaded_by_user_id=actor.id,
    )
    storage_key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, storage_key)
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_bytes(b"not-an-xlsx")
    row.storage_key = storage_key
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()

    result = await IfoodPortalValidationService(
        IfoodPortalImportService(session), settings=settings
    ).validate(actor, row.id)
    assert result["status"] == IfoodPortalImportStatus.FAILED.value
    assert result["error_code"] == IfoodPortalLayoutErrorCode.WORKBOOK_READ_ERROR.value
    msg = result["error_message"] or ""
    assert "Traceback" not in msg
    assert "not-an-xlsx" not in msg


def test_permission_matrix_validate() -> None:
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_IMPORT)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_READ)
    assert not has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_IMPORT)


def test_get_layout_orders_required_not_all_56() -> None:
    layout = get_layout("orders_v1")
    assert layout is not None
    assert len(layout.required_columns) < 30
    assert any(c.key == "ifood_order_uuid" for c in layout.required_columns)
    required_keys = {c.key for c in layout.required_columns}
    assert required_keys == {
        "ifood_order_uuid",
        "ifood_order_short_id",
        "external_store_id",
        "ordered_at",
        "status_final",
        "items_value",
        "total_paid_by_customer",
    }
    assert "logistics_product" not in required_keys
    assert "sales_channel" not in required_keys


def test_financial_loja_id_optional_curto_required() -> None:
    layout = get_layout("financial_reconciliation_v1")
    assert layout is not None
    by_key = {c.key: c for c in layout.columns}
    assert by_key["external_store_id_short"].required is True
    assert by_key["external_store_id_uuid"].required is False
