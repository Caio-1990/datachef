"""Testes Story 5.1 — parser de conciliação financeira iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime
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
from app.integrations.ifood_portal.datetime_normalizer import parse_competence
from app.integrations.ifood_portal.error_codes import IfoodPortalFinancialErrorCode
from app.integrations.ifood_portal.financial_classifier import classify_financial_entry
from app.integrations.ifood_portal.value_normalizer import mask_cnpj, parse_money
from app.models.ifood_portal_enums import (
    IfoodPortalImportStatus,
    IfoodPortalImportType,
)
from app.models.ifood_portal_financial_entry import (
    CLASSIFIER_VERSION,
    IfoodPortalFinancialCategory,
    IfoodPortalFinancialEntryORM,
    IfoodPortalOrderLinkStatus,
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
from app.services.ifood_portal_financial_process_service import (
    IfoodPortalFinancialProcessService,
)
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

HEADERS = [
    "competencia",
    "fato_gerador",
    "tipo_lancamento",
    "descricao_lancamento",
    "valor",
    "loja_id",
    "loja_id_curto",
    "pedido_associado_ifood",
    "cnpj",
]


@pytest.fixture()
def mock_audit():
    with (
        patch("app.services.ifood_portal_mapping_service.AuditService") as a1,
        patch("app.services.ifood_portal_financial_process_service.AuditService") as a2,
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


def _wb(rows: list[list], *, shuffle_headers: bool = False) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório de Conciliação"
    headers = list(HEADERS)
    if shuffle_headers:
        headers = list(reversed(headers))
    ws.append(headers)
    if shuffle_headers:
        index_map = [HEADERS.index(h) for h in headers]
        for r in rows:
            padded = list(r) + [None] * (len(HEADERS) - len(r))
            ws.append([padded[i] for i in index_map])
    else:
        for r in rows:
            ws.append(r)
    return wb


def _row(
    *,
    competence: str = "2026-07",
    fact: str = "Venda",
    entry_type: str = "Entrada Financeira",
    description: str = "Repasse de venda",
    amount: object = "10,50",
    store_uuid: str = "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
    store_short: str = "1001",
    order_uuid: str | None = None,
    cnpj: str = "12.345.678/0001-99",
) -> list:
    return [
        competence,
        fact,
        entry_type,
        description,
        amount,
        store_uuid,
        store_short,
        order_uuid,
        cnpj,
    ]


async def _ready_financial(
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
        import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION.value,
        uploaded_by_user_id=actor.id,
    )
    key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    row.storage_key = key
    row.original_filename = "f.xlsx"
    row.file_sha256 = uuid.uuid4().hex
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()

    val = await IfoodPortalValidationService(svc, settings=settings).validate(actor, row.id)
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


def test_competence_and_money_and_mask() -> None:
    assert parse_competence("2026-07") == date(2026, 7, 1)
    assert parse_competence("07/2026") == date(2026, 7, 1)
    assert parse_money("R$ 12,50") == Decimal("12.50")
    assert parse_money("(10,00)") == Decimal("-10.00")
    assert parse_money(-5) == Decimal("-5")
    masked = mask_cnpj("12.345.678/0001-99")
    assert masked is not None
    assert "12345678" not in masked
    assert masked.endswith("99")


@pytest.mark.parametrize(
    ("fact", "etype", "desc", "expected"),
    [
        (
            "Venda",
            "Entrada Financeira",
            "Repasse",
            IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        ),
        (
            "Venda",
            "Subsídio",
            "Promoção custeada pelo iFood",
            IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
        ),
        (
            "Venda",
            "Desconto",
            "Promoção custeada pela loja",
            IfoodPortalFinancialCategory.STORE_PROMOTION,
        ),
        (
            "Venda",
            "Cobrança",
            "Taxa de transação",
            IfoodPortalFinancialCategory.TRANSACTION_FEE,
        ),
        (
            "Venda",
            "Cobrança",
            "Taxa de serviço",
            IfoodPortalFinancialCategory.SERVICE_FEE,
        ),
        (
            "Solicitação frete",
            "Cobrança",
            "Frete",
            IfoodPortalFinancialCategory.LOGISTICS,
        ),
        (
            "Venda",
            "Cobrança",
            "Pacote de anúncios",
            IfoodPortalFinancialCategory.ADVERTISING,
        ),
        (
            "Venda",
            "Retenção",
            "Retenção",
            IfoodPortalFinancialCategory.RETENTION,
        ),
        (
            "Venda",
            "Reembolso",
            "Reembolso cliente",
            IfoodPortalFinancialCategory.REFUND,
        ),
        (
            "Ressarcimento",
            "Ressarcimento",
            "Indenização",
            IfoodPortalFinancialCategory.REIMBURSEMENT,
        ),
        (
            "Venda",
            "Correção",
            "Ajuste manual",
            IfoodPortalFinancialCategory.ADJUSTMENT,
        ),
        (
            "Cancelamento Total",
            "Cobrança",
            "Cancelamento",
            IfoodPortalFinancialCategory.CANCELLATION,
        ),
        (
            "X",
            "Y",
            "Algo desconhecido xyz",
            IfoodPortalFinancialCategory.UNCLASSIFIED,
        ),
    ],
)
def test_classifier_rules(fact: str, etype: str, desc: str, expected: str) -> None:
    cat, ver = classify_financial_entry(
        trigger_event=fact, entry_type=etype, entry_description=desc
    )
    assert cat == expected
    assert ver == CLASSIFIER_VERSION


def test_permission_financial() -> None:
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_IMPORT)
    assert not has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_IMPORT)


@pytest.mark.asyncio
async def test_process_valid_financial_completed(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="fin-ok")
    order_uuid = str(uuid.uuid4())
    wb = _wb(
        [
            _row(amount="10,50", order_uuid=order_uuid),
            [],
            _row(
                amount=-3.5,
                description="Taxa de transação",
                entry_type="Cobrança",
                order_uuid=order_uuid,
            ),
            _row(amount="1,00", order_uuid=None, description="Ocorrencia avulsa xyz"),
        ]
    )
    imp = await _ready_financial(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )

    # Pedido portal pré-existente para link
    store = (
        await session.execute(
            select(StoreORM).where(StoreORM.tenant_id == actor.tenant_id)
        )
    ).scalar_one()
    session.add(
        IfoodPortalOrderORM(
            tenant_id=actor.tenant_id,
            store_id=store.id,
            import_id=imp.id,
            first_import_id=imp.id,
            last_import_id=imp.id,
            source_row_number=1,
            ifood_order_uuid=order_uuid,
            ifood_order_short_id="0123",
            ordered_at=datetime(2026, 7, 1, 12, 0, tzinfo=UTC),
            status="CONCLUIDO",
            layout_version="orders_v1",
            external_store_id="1001",
            items_value=Decimal("10"),
            customer_paid_total=Decimal("12"),
        )
    )
    await session.commit()

    result = await IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_financial_reconciliation(actor, imp.id)

    assert result["status"] == IfoodPortalImportStatus.COMPLETED.value
    assert result["valid_rows"] == 3
    assert result["rejected_rows"] == 0
    assert result["linked_orders"] == 2
    assert result["no_order_reference"] == 1

    entries = (
        await session.execute(
            select(IfoodPortalFinancialEntryORM).where(
                IfoodPortalFinancialEntryORM.import_id == imp.id
            )
        )
    ).scalars().all()
    assert len(entries) == 3
    assert all(e.store_cnpj_masked and "12345678" not in e.store_cnpj_masked for e in entries)
    cats = {e.normalized_category for e in entries}
    assert IfoodPortalFinancialCategory.FINANCIAL_INFLOW in cats
    assert IfoodPortalFinancialCategory.TRANSACTION_FEE in cats
    linked = [e for e in entries if e.order_link_status == IfoodPortalOrderLinkStatus.LINKED]
    assert len(linked) == 2
    assert all(e.ifood_portal_order_id for e in linked)


@pytest.mark.asyncio
async def test_orphan_order_and_shuffle_and_negative(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="fin-orph")
    missing_uuid = str(uuid.uuid4())
    wb = _wb(
        [_row(order_uuid=missing_uuid, amount="-10,00")],
        shuffle_headers=True,
    )
    imp = await _ready_financial(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_financial_reconciliation(actor, imp.id)
    assert result["status"] == IfoodPortalImportStatus.COMPLETED.value
    assert result["order_not_found"] == 1
    entry = (
        await session.execute(
            select(IfoodPortalFinancialEntryORM).where(
                IfoodPortalFinancialEntryORM.import_id == imp.id
            )
        )
    ).scalar_one()
    assert entry.ifood_order_uuid == missing_uuid
    assert entry.ifood_portal_order_id is None
    assert entry.amount == Decimal("-10.00")
    assert entry.competence == date(2026, 7, 1)


@pytest.mark.asyncio
async def test_duplicate_fingerprint_preserves_both(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="fin-dup")
    same = _row(amount="5,00", description="Repasse")
    wb = _wb([same, list(same)])
    imp = await _ready_financial(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_financial_reconciliation(actor, imp.id)
    assert result["valid_rows"] == 2
    assert result["duplicate_rows"] == 1
    entries = (
        await session.execute(
            select(IfoodPortalFinancialEntryORM).where(
                IfoodPortalFinancialEntryORM.import_id == imp.id
            )
        )
    ).scalars().all()
    assert len(entries) == 2
    assert entries[0].financial_fingerprint == entries[1].financial_fingerprint
    warns = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id,
                IfoodPortalImportErrorORM.error_code
                == IfoodPortalFinancialErrorCode.FINANCIAL_POSSIBLE_DUPLICATE.value,
            )
        )
    ).scalars().all()
    assert len(warns) == 1


@pytest.mark.asyncio
async def test_rejections_and_partial(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="fin-rej")
    # workbook com linhas inválidas (loja 9999 testada via parser unitário)
    wb2 = _wb(
        [
            _row(amount="10,00"),
            _row(competence="", amount="1"),
            _row(competence="not-a-date", amount="1"),
            _row(fact="", amount="1"),
            _row(entry_type="", amount="1"),
            _row(description="", amount="1"),
            _row(amount="abc"),
            _row(store_short="", amount="1"),
            _row(order_uuid="not-a-uuid", amount="1"),
        ]
    )
    imp = await _ready_financial(
        session, settings, actor, workbook=wb2, external_ids=["1001"]
    )
    result = await IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_financial_reconciliation(actor, imp.id)
    assert result["status"] == IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value
    assert result["valid_rows"] == 1
    assert result["rejected_rows"] >= 7

    errs = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id
            )
        )
    ).scalars().all()
    codes = {e.error_code for e in errs}
    assert IfoodPortalFinancialErrorCode.FINANCIAL_COMPETENCE_MISSING.value in codes
    assert IfoodPortalFinancialErrorCode.FINANCIAL_COMPETENCE_INVALID.value in codes
    assert IfoodPortalFinancialErrorCode.FINANCIAL_AMOUNT_INVALID.value in codes
    assert IfoodPortalFinancialErrorCode.FINANCIAL_ORDER_UUID_INVALID.value in codes
    for e in errs:
        assert e.raw_value_preview is None or len(e.raw_value_preview) <= 200
        assert "Traceback" not in (e.message or "")


@pytest.mark.asyncio
async def test_store_not_mapped_via_parser(tmp_path: Path) -> None:
    from app.integrations.ifood_portal.financial_reconciliation_parser import (
        parse_financial_workbook,
    )

    path = tmp_path / "f.xlsx"
    _wb([_row(store_short="9999", amount="1")]).save(path)
    parsed = parse_financial_workbook(
        path,
        tenant_id="t1",
        store_by_external_id={},
        store_timezone_by_id={},
    )
    assert parsed.rejected_rows == 1
    assert parsed.issues[0].error.code == IfoodPortalFinancialErrorCode.FINANCIAL_STORE_NOT_MAPPED


@pytest.mark.asyncio
async def test_zero_valid_failed_and_409(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="fin-fail")
    wb = _wb([_row(amount="xyz")])
    imp = await _ready_financial(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    svc = IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    )
    result = await svc.process_financial_reconciliation(actor, imp.id)
    assert result["status"] == IfoodPortalImportStatus.FAILED.value
    assert result["valid_rows"] == 0

    with pytest.raises(HTTPException) as exc:
        await svc.process_financial_reconciliation(actor, imp.id)
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_wrong_type_and_tenant_isolation(db_session, mock_audit) -> None:
    session, settings = db_session
    _ta, actor_a = await _seed(session, slug="fin-a")
    _tb, actor_b = await _seed(session, slug="fin-b")
    wb = _wb([_row()])
    imp = await _ready_financial(
        session, settings, actor_a, workbook=wb, external_ids=["1001"]
    )
    svc = IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    )
    with pytest.raises(HTTPException) as exc:
        await svc.process_financial_reconciliation(actor_b, imp.id)
    assert exc.value.status_code == 404

    # tipo orders no endpoint financeiro
    svc_imp = IfoodPortalImportService(session)
    orders_imp = await svc_imp.create_pending_import(
        tenant_id=actor_a.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        uploaded_by_user_id=actor_a.id,
    )
    await svc_imp.transition_status(orders_imp, IfoodPortalImportStatus.UPLOADED)
    await svc_imp.transition_status(orders_imp, IfoodPortalImportStatus.VALIDATING)
    await svc_imp.transition_status(
        orders_imp, IfoodPortalImportStatus.AWAITING_STORE_MAPPING
    )
    await svc_imp.transition_status(orders_imp, IfoodPortalImportStatus.PROCESSING)
    orders_imp.layout_version = "orders_v1"
    await session.commit()
    with pytest.raises(HTTPException) as exc2:
        await svc.process_financial_reconciliation(actor_a, orders_imp.id)
    assert exc2.value.status_code == 409
    assert (
        exc2.value.detail["error_code"]
        == IfoodPortalFinancialErrorCode.IMPORT_TYPE_NOT_FINANCIAL.value
    )


@pytest.mark.asyncio
async def test_missing_file_fails(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="fin-nofile")
    wb = _wb([_row()])
    imp = await _ready_financial(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    path = resolve_storage_path(settings, imp.storage_key)
    path.unlink()
    result = await IfoodPortalFinancialProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_financial_reconciliation(actor, imp.id)
    assert result["status"] == IfoodPortalImportStatus.FAILED.value
    assert result["error_code"] == IfoodPortalFinancialErrorCode.STORAGE_FILE_NOT_FOUND.value
