"""Testes Story 5.2 — analytics financeiros iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import date
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.db.base import Base
from app.main import create_app
from app.models.ifood_portal_financial_entry import (
    IfoodPortalFinancialCategory,
    IfoodPortalFinancialEntryORM,
    IfoodPortalOrderLinkStatus,
)
from app.models.ifood_portal_import import IfoodPortalImportORM
from app.models.store import StoreORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.services.ifood_portal_financial_analytics_service import (
    IfoodPortalFinancialAnalyticsService,
)
from app.services.ifood_portal_financial_kpi_formulas import (
    CHANNEL_COST_CATEGORIES,
    channel_cost_percent,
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
                    UserRoleORM.__table__,
                    UserAccountORM.__table__,
                    StoreORM.__table__,
                    IfoodPortalImportORM.__table__,
                    IfoodPortalFinancialEntryORM.__table__,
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


async def _seed(session: AsyncSession, *, slug: str, role: UserRole = UserRole.ADMIN_TENANT):
    tenant = TenantORM(id=str(uuid.uuid4()), name=slug, slug=slug, is_active=True)
    session.add(tenant)
    await session.flush()
    role_id = {
        UserRole.DEV_ADMIN_GLOBAL: 1,
        UserRole.ADMIN_TENANT: 2,
        UserRole.DIRETORIA: 3,
        UserRole.GERENCIA: 4,
        UserRole.OPERACIONAL: 5,
    }[role]
    if await session.get(UserRoleORM, role_id) is None:
        session.add(UserRoleORM(id=role_id, code=role.value, name=role.value))
        await session.flush()
    uid = str(uuid.uuid4())
    session.add(
        UserAccountORM(
            id=uid,
            tenant_id=tenant.id,
            role_id=role_id,
            email=f"{slug}@example.com",
            full_name="T",
            password_hash="x",
            is_active=True,
        )
    )
    store = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja A",
        slug=f"{slug}-a",
        is_active=True,
        timezone="America/Sao_Paulo",
    )
    session.add(store)
    imp = IfoodPortalImportORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        uploaded_by_user_id=uid,
        import_type="financial_reconciliation",
        status="completed",
    )
    session.add(imp)
    await session.commit()
    actor = User(
        id=uid,
        email=f"{slug}@example.com",
        full_name="T",
        tenant_id=tenant.id,
        role=role,
        role_id=role_id,
        is_active=True,
    )
    return tenant, actor, store, imp


async def _entry(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    import_id: str,
    category: str,
    amount: Decimal,
    competence: date = date(2026, 7, 1),
    order_link_status: str = IfoodPortalOrderLinkStatus.NO_ORDER_REFERENCE,
    description: str = "desc",
    entry_type: str = "tipo",
    row_n: int = 1,
) -> IfoodPortalFinancialEntryORM:
    row = IfoodPortalFinancialEntryORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        source_row_number=row_n,
        layout_version="financial_reconciliation_v1",
        financial_fingerprint=str(uuid.uuid4()).replace("-", ""),
        competence=competence,
        order_link_status=order_link_status,
        external_store_id="1001",
        trigger_event="evt",
        entry_type=entry_type,
        entry_description=description,
        amount=amount,
        normalized_category=category,
        classification_rule_version="financial_classifier_v1",
    )
    session.add(row)
    await session.commit()
    return row


@pytest.mark.asyncio
async def test_summary_empty(db_session: AsyncSession) -> None:
    _t, actor, _s, _i = await _seed(db_session, slug="fin-empty")
    svc = IfoodPortalFinancialAnalyticsService(db_session)
    data = await svc.summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert data["has_data"] is False
    assert data["entries_count"] == 0
    assert data["net_result"] == 0
    assert data["channel_cost_percent"] is None
    assert "nao substituem" in data["disclaimer"].lower() or "não substituem" in data["disclaimer"].lower()


@pytest.mark.asyncio
async def test_summary_kpis_and_signals(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="fin-kpi")
    n = 0

    async def add(cat: str, amt: Decimal):
        nonlocal n
        n += 1
        await _entry(
            db_session,
            tenant_id=tenant.id,
            store_id=store.id,
            import_id=imp.id,
            category=cat,
            amount=amt,
            row_n=n,
        )

    await add(IfoodPortalFinancialCategory.FINANCIAL_INFLOW, Decimal("1000.00"))
    await add(IfoodPortalFinancialCategory.STORE_PROMOTION, Decimal("-50.00"))
    await add(IfoodPortalFinancialCategory.IFOOD_SUBSIDY, Decimal("20.00"))
    await add(IfoodPortalFinancialCategory.IFOOD_FEE, Decimal("-80.00"))
    await add(IfoodPortalFinancialCategory.ADVERTISING, Decimal("-30.00"))
    await add(IfoodPortalFinancialCategory.RETENTION, Decimal("-10.00"))
    await add(IfoodPortalFinancialCategory.REFUND, Decimal("-5.00"))
    await add(IfoodPortalFinancialCategory.REIMBURSEMENT, Decimal("15.00"))
    await add(IfoodPortalFinancialCategory.UNCLASSIFIED, Decimal("-7.00"))

    svc = IfoodPortalFinancialAnalyticsService(db_session)
    data = await svc.summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert data["has_data"] is True
    assert data["financial_inflows"] == Decimal("1000.00")
    assert data["store_promotions"] == Decimal("-50.00")
    assert data["ifood_subsidies"] == Decimal("20.00")
    assert data["ifood_fees"] == Decimal("-80.00")
    assert data["advertising"] == Decimal("-30.00")
    assert data["retentions"] == Decimal("-10.00")
    assert data["refunds"] == Decimal("-5.00")
    assert data["reimbursements"] == Decimal("15.00")
    assert data["unclassified"] == Decimal("-7.00")
    # líquido = soma com sinal
    assert data["net_result"] == Decimal("853.00")
    # custos abs: 50+80+30+10 = 170 (sem subsidy/refund/reimburse/unclassified)
    assert data["channel_costs_abs"] == Decimal("170.00")
    assert data["channel_cost_percent"] == Decimal("17.0000") or data[
        "channel_cost_percent"
    ] == Decimal("17")
    assert float(data["channel_cost_percent"]) == pytest.approx(17.0)
    assert data["unclassified_entries_count"] == 1


@pytest.mark.asyncio
async def test_cost_percent_denominator_zero(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="fin-zero")
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.IFOOD_FEE,
        amount=Decimal("-10"),
        row_n=1,
    )
    data = await IfoodPortalFinancialAnalyticsService(db_session).summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert data["channel_cost_percent"] is None
    assert channel_cost_percent(
        channel_costs_abs=Decimal("10"), financial_inflows_positive=Decimal("0")
    ) is None


@pytest.mark.asyncio
async def test_filter_store_and_competence(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="fin-filt")
    store_b = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja B",
        slug="fin-filt-b",
        is_active=True,
        timezone="America/Sao_Paulo",
    )
    db_session.add(store_b)
    await db_session.commit()
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        amount=Decimal("100"),
        competence=date(2026, 7, 1),
        row_n=1,
    )
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store_b.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        amount=Decimal("200"),
        competence=date(2026, 8, 1),
        row_n=2,
    )
    svc = IfoodPortalFinancialAnalyticsService(db_session)
    only_a = await svc.summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 8, 1), store_id=store.id
    )
    assert only_a["financial_inflows"] == Decimal("100")
    jul = await svc.summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert jul["financial_inflows"] == Decimal("100")
    all_stores = await svc.summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 8, 1), store_id=None
    )
    assert all_stores["financial_inflows"] == Decimal("300")


@pytest.mark.asyncio
async def test_cross_tenant_store_404(db_session: AsyncSession) -> None:
    _t1, actor1, _s1, _i1 = await _seed(db_session, slug="fin-t1")
    _t2, _a2, store2, _i2 = await _seed(db_session, slug="fin-t2")
    with pytest.raises(HTTPException) as exc:
        await IfoodPortalFinancialAnalyticsService(db_session).summary(
            actor1,
            competence_from=None,
            competence_to=None,
            store_id=store2.id,
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_entries_pagination_and_orphans(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="fin-list")
    for i in range(5):
        await _entry(
            db_session,
            tenant_id=tenant.id,
            store_id=store.id,
            import_id=imp.id,
            category=IfoodPortalFinancialCategory.OTHER,
            amount=Decimal("1"),
            order_link_status=IfoodPortalOrderLinkStatus.ORDER_NOT_FOUND,
            row_n=i + 1,
        )
    svc = IfoodPortalFinancialAnalyticsService(db_session)
    page = await svc.list_entries(
        actor,
        competence_from=date(2026, 7, 1),
        competence_to=date(2026, 7, 1),
        store_id=None,
        category=None,
        order_link_status=None,
        entry_type=None,
        limit=2,
        offset=0,
    )
    assert page["total"] == 5
    assert len(page["entries"]) == 2
    summary = await svc.summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert summary["orphan_entries_count"] == 5
    # sem PII / path
    for e in page["entries"]:
        assert "storage_key" not in e
        assert "store_cnpj" not in e


@pytest.mark.asyncio
async def test_unclassified_and_composition(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="fin-unc")
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.UNCLASSIFIED,
        amount=Decimal("-3"),
        description="XYZ desconhecido",
        entry_type="tipoX",
        row_n=1,
    )
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        amount=Decimal("50"),
        row_n=2,
    )
    svc = IfoodPortalFinancialAnalyticsService(db_session)
    unc = await svc.unclassified_summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert unc["total_entries"] == 1
    assert unc["groups"][0]["entry_description"] == "XYZ desconhecido"
    comp = await svc.composition(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    assert comp["has_data"] is True
    cats = {i["category"] for i in comp["items"]}
    assert IfoodPortalFinancialCategory.UNCLASSIFIED in cats


@pytest.mark.asyncio
async def test_trend_monthly(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="fin-trend")
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        amount=Decimal("10"),
        competence=date(2026, 6, 1),
        row_n=1,
    )
    await _entry(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        amount=Decimal("20"),
        competence=date(2026, 7, 1),
        row_n=2,
    )
    trend = await IfoodPortalFinancialAnalyticsService(db_session).trend(
        actor,
        competence_from=date(2026, 6, 1),
        competence_to=date(2026, 7, 1),
        store_id=None,
        group_by="competence",
    )
    assert len(trend["points"]) == 2
    assert trend["points"][0]["competence"] == date(2026, 6, 1)


def test_permissions_matrix() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_FINANCIAL)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_FINANCIAL)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_FINANCIAL)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_FINANCIAL)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_FINANCIAL)


def test_routes_and_cost_categories() -> None:
    app = create_app()
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/ifood-portal/financial/summary" in paths
    assert "/api/ifood-portal/financial/composition" in paths
    assert "/api/ifood-portal/financial/trend" in paths
    assert "/api/ifood-portal/financial/entries" in paths
    assert "/api/ifood-portal/financial/unclassified-summary" in paths
    assert IfoodPortalFinancialCategory.ADJUSTMENT not in CHANNEL_COST_CATEGORIES
    assert IfoodPortalFinancialCategory.IFOOD_SUBSIDY not in CHANNEL_COST_CATEGORIES
    assert IfoodPortalFinancialCategory.UNCLASSIFIED not in CHANNEL_COST_CATEGORIES
