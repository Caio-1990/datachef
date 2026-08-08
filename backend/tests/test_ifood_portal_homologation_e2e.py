"""Story 9.1 — E2E sintético integrado iFood Portal (homologação).

Cobre: orders + financial + cancellations via orchestrator; completed_with_errors;
analytics cruzados; RBAC matrix básica.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import date, datetime
from decimal import Decimal
from pathlib import Path
from unittest.mock import AsyncMock, patch

import pytest
from openpyxl import Workbook
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, ROLE_PERMISSIONS, has_permission
from app.core.settings import Settings
from app.db.base import Base
from app.models.ifood_portal_cancellation import IfoodPortalCancellationORM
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
from app.schemas.ifood_portal import IfoodPortalHealthResponse
from app.services.ifood_portal_cancellation_analytics_service import (
    IfoodPortalCancellationAnalyticsService,
)
from app.services.ifood_portal_delivery_analytics_service import (
    IfoodPortalDeliveryAnalyticsService,
)
from app.services.ifood_portal_financial_analytics_service import (
    IfoodPortalFinancialAnalyticsService,
)
from app.services.ifood_portal_import_orchestrator import IfoodPortalImportOrchestrator
from app.services.ifood_portal_import_service import IfoodPortalImportService
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)
from app.services.ifood_portal_overview_formulas import month_ordered_bounds
from app.services.ifood_portal_overview_service import IfoodPortalOverviewService
from app.services.ifood_portal_promotion_analytics_service import (
    IfoodPortalPromotionAnalyticsService,
)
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
    "FORMA DE PAGAMENTO",
    "TIPO DE ENTREGA",
    "PRODUTO LOGISTICO",
    "CANAL DE VENDA",
    "INCENTIVO PROMOCIONAL DA LOJA (R$)",
    "INCENTIVO PROMOCIONAL DO IFOOD (R$)",
    "TEMPO DE PREPARO DO PEDIDO (MIN)",
    "TEMPO DA ENTREGA REALIZADA (MIN)",
    "TEMPO DE ATRASO DA ENTREGA (MIN)",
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


@pytest.fixture()
def mock_audit():
    targets = [
        "app.services.ifood_portal_mapping_service.AuditService",
        "app.services.ifood_portal_orders_process_service.AuditService",
        "app.services.ifood_portal_financial_process_service.AuditService",
        "app.services.ifood_portal_cancellations_process_service.AuditService",
        "app.services.ifood_portal_import_orchestrator.AuditService",
    ]
    patches = [patch(t) for t in targets]
    mocks = [p.start() for p in patches]
    for m in mocks:
        m.return_value.log_event = AsyncMock()
    try:
        yield
    finally:
        for p in patches:
            p.stop()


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


async def _seed(session: AsyncSession, *, slug: str) -> tuple[TenantORM, User, StoreORM]:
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
    store = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja Homolog",
        slug=f"{slug}-loja",
        is_active=True,
        timezone="America/Sao_Paulo",
    )
    session.add(store)
    await session.flush()
    session.add(
        StoreExternalIdentifierORM(
            tenant_id=tenant.id,
            store_id=store.id,
            provider=StoreExternalProvider.IFOOD.value,
            external_id="1001",
            is_active=True,
        )
    )
    await session.commit()
    actor = User(
        id=uid,
        email=f"{slug}@ex.com",
        full_name="A",
        tenant_id=tenant.id,
        role=UserRole.ADMIN_TENANT,
        role_id=2,
        is_active=True,
    )
    return tenant, actor, store


def _save(wb: Workbook, path: Path) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    wb.save(path)


async def _upload_and_run(
    session: AsyncSession,
    settings: Settings,
    actor: User,
    *,
    import_type: str,
    workbook: Workbook,
    filename: str,
) -> IfoodPortalImportORM:
    svc = IfoodPortalImportService(session)
    row = await svc.create_pending_import(
        tenant_id=actor.tenant_id,
        import_type=import_type,
        uploaded_by_user_id=actor.id,
    )
    key = build_storage_key(tenant_id=actor.tenant_id, import_id=row.id)
    path = resolve_storage_path(settings, key)
    _save(workbook, path)
    row.storage_key = key
    row.original_filename = filename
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
    assert refreshed.locked_at is None
    return refreshed


def _orders_wb(*, include_bad: bool = False) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Página 1"
    ws.append(ORDERS_HEADERS)
    oid = str(uuid.uuid4())
    ws.append(
        [
            oid,
            "HOM1",
            "1001",
            "Loja Homolog",
            "10/07/2026 12:00:00",
            "CONCLUIDO",
            "80,00",
            "90,00",
            "PIX",
            "ENTREGA",
            "ENTREGA PROPRIA",
            "iFood",
            "5,00",
            "2,00",
            "15",
            "35",
            "5",
        ]
    )
    ws.append(
        [
            str(uuid.uuid4()),
            "HOM2",
            "1001",
            "Loja Homolog",
            "11/07/2026 18:30:00",
            "CONCLUIDO",
            "50,00",
            "55,00",
            "CREDITO",
            "ENTREGA",
            "IFOOD ENTREGA",
            "iFood",
            "0,00",
            "0,00",
            "10",
            "40",
            "0",
        ]
    )
    if include_bad:
        ws.append(
            [
                "not-a-uuid",
                "BAD1",
                "1001",
                "Loja Homolog",
                "12/07/2026 10:00:00",
                "CONCLUIDO",
                "10,00",
                "10,00",
                "PIX",
                "ENTREGA",
                "ENTREGA PROPRIA",
                "iFood",
                "0,00",
                "0,00",
                "5",
                "20",
                "0",
            ]
        )
    return wb


def _financial_wb(order_uuid: str | None) -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório de Conciliação"
    ws.append(FINANCIAL_HEADERS)
    ws.append(
        [
            "2026-07",
            "Venda",
            "Entrada Financeira",
            "Repasse",
            100.0,
            "uuid-loja",
            "1001",
            order_uuid,
        ]
    )
    ws.append(
        [
            "2026-07",
            "Promocao",
            "Promocao Loja",
            "Subsidio loja",
            -10.0,
            "uuid-loja",
            "1001",
            None,
        ]
    )
    return wb


def _cancellations_wb() -> Workbook:
    wb = Workbook()
    ws = wb.active
    ws.title = "Relatório de cancelamentos"
    ws.append(CANCELLATIONS_HEADERS)
    ws.append(
        [
            "Marca",
            "Loja Homolog",
            "1001",
            "HOM1",
            "2026-07-10 12:00:00",
            "TOTAL",
            "Cliente desistiu",
            90,
        ]
    )
    return wb


def test_rbac_matrix_portal_permissions() -> None:
    analytics = (
        Permission.IFOOD_PORTAL_OVERVIEW,
        Permission.IFOOD_PORTAL_OPERATIONS,
        Permission.IFOOD_PORTAL_FINANCIAL,
        Permission.IFOOD_PORTAL_CANCELLATIONS,
        Permission.IFOOD_PORTAL_DELIVERIES,
        Permission.IFOOD_PORTAL_PROMOTIONS,
        Permission.IFOOD_PORTAL_READ,
    )
    for role in (
        UserRole.DEV_ADMIN_GLOBAL,
        UserRole.ADMIN_TENANT,
        UserRole.DIRETORIA,
        UserRole.GERENCIA,
    ):
        for perm in analytics:
            assert has_permission(role, perm), f"{role} missing {perm}"
        assert has_permission(role, Permission.IFOOD_PORTAL_IMPORT) is (
            role in {UserRole.DEV_ADMIN_GLOBAL, UserRole.ADMIN_TENANT}
        )
    for perm in analytics:
        assert not has_permission(UserRole.OPERACIONAL, perm)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_IMPORT)
    assert Permission.SYSTEM_ADMIN in ROLE_PERMISSIONS[UserRole.DEV_ADMIN_GLOBAL]
    assert Permission.SYSTEM_ADMIN not in ROLE_PERMISSIONS[UserRole.ADMIN_TENANT]


def test_health_imports_enabled() -> None:
    body = IfoodPortalHealthResponse()
    assert body.status == "ok"
    assert body.imports_enabled is True
    assert body.module == "ifood-portal"


def test_real_samples_scan_when_present() -> None:
    """Sanity: exports reais do Portal nao quebram mais no openpyxl read_only."""
    from app.integrations.ifood_portal.store_detector import scan_workbook

    samples = Path(__file__).resolve().parents[2] / "local-samples" / "ifood"
    pedidos = samples / "pedidos.xlsx"
    if not pedidos.is_file():
        pytest.skip("local-samples/ifood ausente")
    scan = scan_workbook(pedidos, declared_type=IfoodPortalImportType.ORDERS)
    assert scan.error_code is None
    assert scan.total_rows >= 1000
    assert len(scan.stores) >= 1


@pytest.mark.asyncio
async def test_e2e_three_imports_and_analytics_consistency(
    db_session, mock_audit
) -> None:
    session, settings = db_session
    _t, actor, _store = await _seed(session, slug="homo-e2e")

    orders_imp = await _upload_and_run(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.ORDERS.value,
        workbook=_orders_wb(),
        filename="orders.xlsx",
    )
    assert orders_imp.status == IfoodPortalImportStatus.COMPLETED.value
    assert orders_imp.valid_rows == 2
    orders = (
        await session.execute(
            select(IfoodPortalOrderORM).where(
                IfoodPortalOrderORM.tenant_id == actor.tenant_id
            )
        )
    ).scalars().all()
    assert len(orders) == 2
    promoted = [o for o in orders if (o.store_promotion_value or 0) > 0 or (o.ifood_promotion_value or 0) > 0]
    assert len(promoted) == 1
    linked_uuid = next(o.ifood_order_uuid for o in orders if o.ifood_order_short_id == "HOM1")

    fin_imp = await _upload_and_run(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.FINANCIAL_RECONCILIATION.value,
        workbook=_financial_wb(linked_uuid),
        filename="fin.xlsx",
    )
    assert fin_imp.status == IfoodPortalImportStatus.COMPLETED.value
    fin_n = (
        await session.execute(
            select(IfoodPortalFinancialEntryORM).where(
                IfoodPortalFinancialEntryORM.tenant_id == actor.tenant_id
            )
        )
    ).scalars().all()
    assert len(fin_n) >= 2

    canc_imp = await _upload_and_run(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.CANCELLATIONS.value,
        workbook=_cancellations_wb(),
        filename="canc.xlsx",
    )
    assert canc_imp.status == IfoodPortalImportStatus.COMPLETED.value

    o_from, o_to = month_ordered_bounds(date(2026, 7, 1), date(2026, 7, 1))
    ops = await IfoodPortalOperationsAnalyticsService(session).summary(
        actor, ordered_from=o_from, ordered_to=o_to, store_id=None
    )
    overview = await IfoodPortalOverviewService(session).summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    fin = await IfoodPortalFinancialAnalyticsService(session).summary(
        actor,
        competence_from=date(2026, 7, 1),
        competence_to=date(2026, 7, 1),
        store_id=None,
    )
    canc = await IfoodPortalCancellationAnalyticsService(session).summary(
        actor, ordered_from=o_from, ordered_to=o_to, store_id=None
    )
    deliveries = await IfoodPortalDeliveryAnalyticsService(session).summary(
        actor, ordered_from=o_from, ordered_to=o_to, store_id=None
    )
    promotions = await IfoodPortalPromotionAnalyticsService(session).summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )

    assert overview["operations"]["total_orders"] == ops["total_orders"]
    assert overview["operations"]["ticket_medio"] == ops["ticket_medio"]
    assert overview["financial"]["net_result"] == fin["net_result"]
    assert (
        overview["cancellations"]["cancellation_rate_percent"]
        == canc["cancellation_rate_percent"]
    )
    assert overview["cancellations"]["cancelled_value_total"] == canc["cancelled_value_total"]
    assert ops["promoted_orders"] == promotions["orders"]["promoted_orders"]
    assert deliveries["has_data"] is True
    assert promotions["orders"]["promoted_orders"] == 1
    assert promotions["causal_inference"] is False
    assert canc["has_data"] is True
    assert Decimal(str(ops["promoted_orders"])) >= 1


@pytest.mark.asyncio
async def test_orchestrator_completed_with_errors(db_session, mock_audit) -> None:
    session, settings = db_session
    _t, actor, _s = await _seed(session, slug="homo-partial")
    imp = await _upload_and_run(
        session,
        settings,
        actor,
        import_type=IfoodPortalImportType.ORDERS.value,
        workbook=_orders_wb(include_bad=True),
        filename="partial.xlsx",
    )
    assert imp.status == IfoodPortalImportStatus.COMPLETED_WITH_ERRORS.value
    assert (imp.valid_rows or 0) >= 1
    assert (imp.rejected_rows or 0) >= 1
    errors = (
        await session.execute(
            select(IfoodPortalImportErrorORM).where(
                IfoodPortalImportErrorORM.import_id == imp.id
            )
        )
    ).scalars().all()
    assert len(errors) >= 1
    persisted = (
        await session.execute(
            select(IfoodPortalOrderORM).where(IfoodPortalOrderORM.import_id == imp.id)
        )
    ).scalars().all()
    assert len(persisted) == imp.valid_rows
