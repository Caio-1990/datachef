"""Testes Story 6.1 — parser e matching de cancelamentos iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from fastapi import HTTPException
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import Settings
from app.db.base import Base
from app.integrations.ifood_portal.cancellations_mapper import (
    normalize_cancellation_type,
)
from app.integrations.ifood_portal.error_codes import IfoodPortalCancellationsErrorCode
from app.models.ifood_portal_cancellation import (
    IfoodPortalCancellationMatchMethod,
    IfoodPortalCancellationORM,
)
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
from app.services.ifood_portal_cancellations_process_service import (
    IfoodPortalCancellationsProcessService,
)
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_mapping_service import IfoodPortalMappingService
from app.services.ifood_portal_upload_service import build_storage_key, resolve_storage_path
from app.services.ifood_portal_validation_service import IfoodPortalValidationService

HEADERS = [
    "Nome da marca",
    "Nome da loja",
    "Id da loja",
    "Id do pedido",
    "Data e hora do pedido",
    "Status do pedido",
    "Motivo do cancelamento",
    "Valor total do cancelamento com entrega (R$)",
    "Valor do pedido (R$)",
    "Itens cancelados",
    "Origem do cancelamento",
    "Cancelamento é contestável?",
    "Data limite para contestação",
    "Status da contestação",
]


@pytest.fixture()
def mock_audit():
    with (
        patch("app.services.ifood_portal_mapping_service.AuditService") as a1,
        patch(
            "app.services.ifood_portal_cancellations_process_service.AuditService"
        ) as a2,
    ):
        a1.return_value.log_event = AsyncMock()
        a2.return_value.log_event = AsyncMock()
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
                    IfoodPortalCancellationORM.__table__,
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


def _wb(rows: list[list], *, shuffle: bool = False) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório de cancelamentos"
    headers = list(HEADERS)
    if shuffle:
        headers = list(reversed(headers))
    ws.append(headers)
    if shuffle:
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
    store: str = "1001",
    short_id: str = "0123",
    ordered_at: object = "01/07/2026 12:00:00",
    status: str = "TOTAL",
    reason: str = "Cliente pediu cancelamento",
    value: object = "25,50",
    order_value: object = 30,
    items: str | None = "Burger x1",
    contestable: str | None = "Sim",
    deadline: object = "15/07/2026",
    contest_status: str | None = "Pendente",
    origin: str = "CLIENTE",
) -> list:
    return [
        "Marca",
        "Loja Centro",
        store,
        short_id,
        ordered_at,
        status,
        reason,
        value,
        order_value,
        items,
        origin,
        contestable,
        deadline,
        contest_status,
    ]


async def _ready_cancel(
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
        existing = (
            await session.execute(
                select(StoreExternalIdentifierORM).where(
                    StoreExternalIdentifierORM.tenant_id == actor.tenant_id,
                    StoreExternalIdentifierORM.provider
                    == StoreExternalProvider.IFOOD.value,
                    StoreExternalIdentifierORM.external_id == eid,
                )
            )
        ).scalar_one_or_none()
        if existing is not None:
            store = await session.get(StoreORM, existing.store_id)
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
        import_type=IfoodPortalImportType.CANCELLATIONS.value,
        uploaded_by_user_id=actor.id,
    )
    key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, key)
    path.parent.mkdir(parents=True, exist_ok=True)
    workbook.save(path)
    row.storage_key = key
    row.original_filename = "c.xlsx"
    row.file_sha256 = uuid.uuid4().hex
    row.file_size_bytes = path.stat().st_size
    await svc.transition_status(row, IfoodPortalImportStatus.UPLOADED)
    await session.commit()

    val = await IfoodPortalValidationService(svc, settings=settings).validate(
        actor, row.id
    )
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


async def _add_portal_order(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    import_id: str,
    short_id: str,
    ordered_at: datetime,
    order_uuid: str | None = None,
) -> IfoodPortalOrderORM:
    row = IfoodPortalOrderORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        first_import_id=import_id,
        last_import_id=import_id,
        source_row_number=1,
        ifood_order_uuid=order_uuid or str(uuid.uuid4()),
        ifood_order_short_id=short_id,
        ordered_at=ordered_at,
        status="CONCLUIDO",
        layout_version="orders_v1",
        external_store_id="1001",
        items_value=Decimal("10"),
        customer_paid_total=Decimal("12"),
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


def test_normalize_type() -> None:
    assert normalize_cancellation_type("TOTAL") == ("total", True, False)
    assert normalize_cancellation_type("PARCIAL") == ("partial", False, True)
    assert normalize_cancellation_type("CANCELADO") == ("total", True, False)
    assert normalize_cancellation_type("CANCELAMENTO PARCIAL") == (
        "partial",
        False,
        True,
    )
    assert normalize_cancellation_type("Cancelamento total") == ("total", True, False)
    assert normalize_cancellation_type("  cancelado  ") == ("total", True, False)
    assert normalize_cancellation_type("cancelamento   parcial") == (
        "partial",
        False,
        True,
    )
    assert normalize_cancellation_type("xyz") == ("unknown", False, False)


@pytest.mark.asyncio
async def test_real_portal_status_aliases_and_unknown(db_session, mock_audit) -> None:
    """Aliases reais da amostra Portal (CANCELADO / CANCELAMENTO PARCIAL) + unknown."""
    session, settings = db_session
    _t, actor = await _seed(session, slug="can-alias")
    ordered_local = "01/07/2026 12:00:00"
    from app.integrations.ifood_portal.datetime_normalizer import parse_ordered_at

    ordered_utc = parse_ordered_at(ordered_local)
    wb = _wb(
        [
            _row(short_id="A100", ordered_at=ordered_local, status="CANCELADO"),
            _row(
                short_id="A200",
                ordered_at=ordered_local,
                status="CANCELAMENTO PARCIAL",
                value="10,00",
            ),
            _row(short_id="A300", ordered_at=ordered_local, status="STATUS X"),
        ]
    )
    imp = await _ready_cancel(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    store = (
        await session.execute(
            select(StoreORM).where(StoreORM.tenant_id == actor.tenant_id)
        )
    ).scalar_one()
    await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="A100",
        ordered_at=ordered_utc,
    )
    await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="A200",
        ordered_at=ordered_utc,
    )

    result = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor, imp.id)

    assert result["valid_rows"] == 3
    assert result["rejected_rows"] == 0
    assert result["matched_exact"] == 2
    assert result["unresolved"] == 1

    rows = (
        await session.execute(
            select(IfoodPortalCancellationORM).where(
                IfoodPortalCancellationORM.import_id == imp.id
            )
        )
    ).scalars().all()
    by_short = {r.ifood_order_short_id: r for r in rows}
    assert by_short["A100"].cancellation_type == "total"
    assert by_short["A100"].is_total_cancellation is True
    assert by_short["A100"].match_method == IfoodPortalCancellationMatchMethod.EXACT
    assert by_short["A200"].cancellation_type == "partial"
    assert by_short["A200"].is_partial_cancellation is True
    assert by_short["A300"].cancellation_type == "unknown"
    assert by_short["A300"].is_total_cancellation is False
    assert by_short["A300"].is_partial_cancellation is False
    assert by_short["A300"].match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED

    warns = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id,
                IfoodPortalImportErrorORM.severity == "warning",
                IfoodPortalImportErrorORM.error_code
                == IfoodPortalCancellationsErrorCode.CANCELLATION_TYPE_INVALID.value,
            )
        )
    ).scalars().all()
    assert len(warns) == 1


@pytest.mark.asyncio
async def test_exact_match_total_and_partial(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="can-ok")
    # ordered_at string → UTC via America/Sao_Paulo (UTC-3 in July = -03:00)
    ordered_local = "01/07/2026 12:00:00"
    from app.integrations.ifood_portal.datetime_normalizer import parse_ordered_at

    ordered_utc = parse_ordered_at(ordered_local)

    wb = _wb(
        [
            _row(short_id="0123", ordered_at=ordered_local, status="TOTAL"),
            [],
            _row(
                short_id="0456",
                ordered_at=ordered_local,
                status="PARCIAL",
                value="10,00",
            ),
        ]
    )
    imp = await _ready_cancel(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    store = (
        await session.execute(
            select(StoreORM).where(StoreORM.tenant_id == actor.tenant_id)
        )
    ).scalar_one()
    o1 = await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="0123",
        ordered_at=ordered_utc,
    )
    o2 = await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="0456",
        ordered_at=ordered_utc,
    )

    result = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor, imp.id)

    assert result["status"] == IfoodPortalImportStatus.COMPLETED.value
    assert result["valid_rows"] == 2
    assert result["matched_exact"] == 2
    assert result["unresolved"] == 0

    rows = (
        await session.execute(
            select(IfoodPortalCancellationORM).where(
                IfoodPortalCancellationORM.import_id == imp.id
            )
        )
    ).scalars().all()
    assert len(rows) == 2
    by_short = {r.ifood_order_short_id: r for r in rows}
    assert by_short["0123"].match_method == IfoodPortalCancellationMatchMethod.EXACT
    assert by_short["0123"].match_time_difference_seconds == 0
    assert by_short["0123"].ifood_order_uuid == o1.ifood_order_uuid
    assert by_short["0123"].is_total_cancellation is True
    assert by_short["0456"].is_partial_cancellation is True
    assert by_short["0456"].ifood_portal_order_id == o2.id
    assert by_short["0123"].ifood_order_short_id == "0123"  # zero preservado
    assert by_short["0123"].is_contestable is True


@pytest.mark.asyncio
async def test_time_window_and_ambiguous_and_unresolved(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="can-win")
    from app.integrations.ifood_portal.datetime_normalizer import parse_ordered_at

    base_str = "01/07/2026 12:00:00"
    base_utc = parse_ordered_at(base_str)

    wb = _wb(
        [
            # window: order 2 min earlier
            _row(short_id="W001", ordered_at=base_str, status="TOTAL"),
            # outside window (+10 min order vs cancel)
            _row(short_id="W002", ordered_at=base_str, status="TOTAL", reason="fora"),
            # ambiguous: two orders in window
            _row(short_id="W003", ordered_at=base_str, status="PARCIAL"),
            # not found
            _row(short_id="W999", ordered_at=base_str, status="TOTAL", reason="sumiu"),
        ]
    )
    imp = await _ready_cancel(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    store = (
        await session.execute(
            select(StoreORM).where(StoreORM.tenant_id == actor.tenant_id)
        )
    ).scalar_one()

    await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="W001",
        ordered_at=base_utc - timedelta(minutes=2),
    )
    await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="W002",
        ordered_at=base_utc + timedelta(minutes=10),
    )
    await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="W003",
        ordered_at=base_utc - timedelta(minutes=1),
    )
    await _add_portal_order(
        session,
        tenant_id=actor.tenant_id,
        store_id=store.id,
        import_id=imp.id,
        short_id="W003",
        ordered_at=base_utc + timedelta(minutes=1),
    )

    result = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor, imp.id)

    assert result["valid_rows"] == 4
    assert result["matched_time_window"] == 1
    assert result["unresolved"] == 3

    rows = {
        r.ifood_order_short_id: r
        for r in (
            await session.execute(
                select(IfoodPortalCancellationORM).where(
                    IfoodPortalCancellationORM.import_id == imp.id
                )
            )
        ).scalars().all()
    }
    assert rows["W001"].match_method == IfoodPortalCancellationMatchMethod.TIME_WINDOW
    assert rows["W001"].match_time_difference_seconds == 120
    assert rows["W001"].ifood_order_uuid is not None
    assert rows["W002"].match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED
    assert rows["W002"].ifood_portal_order_id is None
    assert rows["W003"].match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED
    assert rows["W999"].match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED

    warns = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id,
                IfoodPortalImportErrorORM.severity == "warning",
            )
        )
    ).scalars().all()
    codes = {w.error_code for w in warns}
    assert IfoodPortalCancellationsErrorCode.CANCELLATION_ORDER_NOT_FOUND.value in codes
    assert (
        IfoodPortalCancellationsErrorCode.CANCELLATION_ORDER_MATCH_AMBIGUOUS.value
        in codes
    )


@pytest.mark.asyncio
async def test_duplicates_and_rejections(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="can-dup")
    same = _row(short_id="D1", reason="mesmo")
    wb = _wb(
        [
            same,
            list(same),
            _row(short_id="", reason="x"),
            _row(ordered_at="nao-data", short_id="D2"),
            _row(status="", short_id="D3"),
            _row(reason="", short_id="D4"),
            _row(value="abc", short_id="D5"),
            _row(status="INEXISTENTE", short_id="D6"),
            _row(store="", short_id="D7"),
            _row(
                short_id="D8",
                deadline="prazo-ruim",
                contestable="Nao",
                contest_status="Negado",
            ),
        ],
        shuffle=True,
    )
    imp = await _ready_cancel(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor, imp.id)

    assert result["status"] == IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value
    # 2 dups + 1 prazo inválido (warning) + 1 status unknown (warning, persistido)
    assert result["valid_rows"] == 4
    assert result["duplicate_rows"] == 1
    assert result["rejected_rows"] >= 5

    d6 = (
        await session.execute(
            select(IfoodPortalCancellationORM).where(
                IfoodPortalCancellationORM.import_id == imp.id,
                IfoodPortalCancellationORM.ifood_order_short_id == "D6",
            )
        )
    ).scalar_one()
    assert d6.cancellation_type == "unknown"
    assert d6.is_total_cancellation is False
    assert d6.is_partial_cancellation is False

    d8 = (
        await session.execute(
            select(IfoodPortalCancellationORM).where(
                IfoodPortalCancellationORM.import_id == imp.id,
                IfoodPortalCancellationORM.ifood_order_short_id == "D8",
            )
        )
    ).scalar_one()
    assert d8.is_contestable is False
    assert d8.contest_deadline is None
    assert d8.contest_status == "Negado"

    errs = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id
            )
        )
    ).scalars().all()
    for e in errs:
        assert e.raw_value_preview is None or len(e.raw_value_preview) <= 200
        assert "Traceback" not in (e.message or "")


@pytest.mark.asyncio
async def test_store_not_mapped_parser(tmp_path: Path) -> None:
    from app.integrations.ifood_portal.cancellations_parser import (
        parse_cancellations_workbook,
    )

    path = tmp_path / "c.xlsx"
    _wb([_row(store="9999")]).save(path)
    parsed = parse_cancellations_workbook(
        path,
        tenant_id="t1",
        store_by_external_id={},
        store_timezone_by_id={},
    )
    assert parsed.rejected_rows == 1
    assert (
        parsed.issues[0].error.code
        == IfoodPortalCancellationsErrorCode.CANCELLATION_STORE_NOT_MAPPED
    )


@pytest.mark.asyncio
async def test_failed_409_isolation_wrong_type(db_session, mock_audit) -> None:
    session, settings = db_session
    _ta, actor_a = await _seed(session, slug="can-a")
    _tb, actor_b = await _seed(session, slug="can-b")
    wb = _wb([_row(value="xyz")])
    imp = await _ready_cancel(
        session, settings, actor_a, workbook=wb, external_ids=["1001"]
    )
    svc = IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    )
    result = await svc.process_cancellations(actor_a, imp.id)
    assert result["status"] == IfoodPortalImportStatus.FAILED.value

    with pytest.raises(HTTPException) as exc:
        await svc.process_cancellations(actor_a, imp.id)
    assert exc.value.status_code == 409

    with pytest.raises(HTTPException) as exc2:
        await svc.process_cancellations(actor_b, imp.id)
    assert exc2.value.status_code == 404

    # tipo incorreto
    fin = await IfoodPortalImportService(session).create_pending_import(
        tenant_id=actor_a.tenant_id,
        import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION.value,
        uploaded_by_user_id=actor_a.id,
    )
    await IfoodPortalImportService(session).transition_status(
        fin, IfoodPortalImportStatus.UPLOADED
    )
    await IfoodPortalImportService(session).transition_status(
        fin, IfoodPortalImportStatus.VALIDATING
    )
    await IfoodPortalImportService(session).transition_status(
        fin, IfoodPortalImportStatus.AWAITING_STORE_MAPPING
    )
    await IfoodPortalImportService(session).transition_status(
        fin, IfoodPortalImportStatus.PROCESSING
    )
    fin.layout_version = "financial_reconciliation_v1"
    await session.commit()
    with pytest.raises(HTTPException) as exc3:
        await svc.process_cancellations(actor_a, fin.id)
    assert exc3.value.status_code == 409
    assert (
        exc3.value.detail["error_code"]
        == IfoodPortalCancellationsErrorCode.IMPORT_TYPE_NOT_CANCELLATIONS.value
    )


@pytest.mark.asyncio
async def test_missing_file_and_datetime_excel(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor = await _seed(session, slug="can-file")
    wb = _wb(
        [
            _row(
                short_id="E1",
                ordered_at=datetime(2026, 7, 1, 15, 30, 0),
                value=12.5,
            )
        ]
    )
    imp = await _ready_cancel(
        session, settings, actor, workbook=wb, external_ids=["1001"]
    )
    result = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor, imp.id)
    assert result["valid_rows"] == 1
    row = (
        await session.execute(
            select(IfoodPortalCancellationORM).where(
                IfoodPortalCancellationORM.import_id == imp.id
            )
        )
    ).scalar_one()
    assert row.cancellation_value_with_delivery == Decimal("12.5")
    # SQLite pode devolver naive; valor deve ser 15:30 BRT → 18:30 UTC
    assert row.ordered_at.replace(tzinfo=UTC) == datetime(2026, 7, 1, 18, 30, tzinfo=UTC)

    # missing file on second import
    wb2 = _wb([_row()])
    imp2 = await _ready_cancel(
        session, settings, actor, workbook=wb2, external_ids=["1001"]
    )
    path = resolve_storage_path(settings, imp2.storage_key)
    path.unlink()
    fail = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor, imp2.id)
    assert fail["status"] == IfoodPortalImportStatus.FAILED.value
    assert (
        fail["error_code"]
        == IfoodPortalCancellationsErrorCode.STORAGE_FILE_NOT_FOUND.value
    )


@pytest.mark.asyncio
async def test_tenant_isolation_matching(db_session, mock_audit) -> None:
    session, settings = db_session
    _ta, actor_a = await _seed(session, slug="can-iso-a")
    _tb, actor_b = await _seed(session, slug="can-iso-b")
    from app.integrations.ifood_portal.datetime_normalizer import parse_ordered_at

    ordered = "01/07/2026 12:00:00"
    ordered_utc = parse_ordered_at(ordered)

    wb = _wb([_row(short_id="SAME", ordered_at=ordered)])
    imp_a = await _ready_cancel(
        session, settings, actor_a, workbook=wb, external_ids=["1001"]
    )
    # pedido só no tenant B
    store_b = StoreORM(
        tenant_id=actor_b.tenant_id,
        name="B",
        slug=f"b-{uuid.uuid4().hex[:6]}",
    )
    session.add(store_b)
    await session.flush()
    # fake import for FK on orders for tenant B
    imp_b = IfoodPortalImportORM(
        tenant_id=actor_b.tenant_id,
        import_type=IfoodPortalImportType.ORDERS.value,
        status=IfoodPortalImportStatus.PROCESSING.value,
    )
    session.add(imp_b)
    await session.flush()
    await _add_portal_order(
        session,
        tenant_id=actor_b.tenant_id,
        store_id=store_b.id,
        import_id=imp_b.id,
        short_id="SAME",
        ordered_at=ordered_utc,
    )

    result = await IfoodPortalCancellationsProcessService(
        IfoodPortalImportService(session), settings=settings
    ).process_cancellations(actor_a, imp_a.id)
    assert result["unresolved"] == 1
    row = (
        await session.execute(
            select(IfoodPortalCancellationORM).where(
                IfoodPortalCancellationORM.import_id == imp_a.id
            )
        )
    ).scalar_one()
    assert row.ifood_portal_order_id is None
    assert row.tenant_id == actor_a.tenant_id
