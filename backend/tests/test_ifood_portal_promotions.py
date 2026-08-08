"""Testes Story 8.1 — analytics de promoções iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime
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
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.services.ifood_portal_financial_analytics_service import (
    IfoodPortalFinancialAnalyticsService,
)
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)
from app.services.ifood_portal_operations_formulas import is_promoted, ticket_medio
from app.services.ifood_portal_promotion_analytics_service import (
    IfoodPortalPromotionAnalyticsService,
)
from app.services.ifood_portal_promotion_formulas import (
    CAUSAL_INFERENCE,
    promotional_value_order_line,
    ticket_delta,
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
                    IfoodPortalOrderORM.__table__,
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
        import_type="orders",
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


_row = 0


async def _order(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    import_id: str,
    ordered_at: datetime,
    status: str = "CONCLUIDO",
    paid: Decimal = Decimal("100"),
    items: Decimal | None = None,
    store_promo: Decimal | None = None,
    ifood_promo: Decimal | None = None,
    network_promo: Decimal | None = None,
    prep: int | None = None,
    delay: int | None = None,
) -> IfoodPortalOrderORM:
    global _row
    _row += 1
    row = IfoodPortalOrderORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        first_import_id=import_id,
        last_import_id=import_id,
        source_row_number=_row,
        ifood_order_uuid=str(uuid.uuid4()),
        ifood_order_short_id=f"P{_row}",
        ordered_at=ordered_at,
        status=status,
        layout_version="orders_v1",
        external_store_id="1001",
        items_value=items if items is not None else paid,
        customer_paid_total=paid,
        store_promotion_value=store_promo,
        ifood_promotion_value=ifood_promo,
        network_promotion_value=network_promo,
        prep_time_seconds=prep,
        delivery_delay_seconds=delay,
        payment_method="PIX",
        delivery_type="ENTREGA",
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def _fin(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    import_id: str,
    category: str,
    amount: Decimal,
    competence: date = date(2026, 7, 1),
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
        order_link_status=IfoodPortalOrderLinkStatus.NO_ORDER_REFERENCE,
        external_store_id="1001",
        trigger_event="evt",
        entry_type="tipo",
        entry_description="desc",
        amount=amount,
        normalized_category=category,
        classification_rule_version="financial_classifier_v1",
    )
    session.add(row)
    await session.commit()
    return row


def test_routes_and_rbac() -> None:
    app = create_app()
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/ifood-portal/promotions/availability" in paths
    assert "/api/ifood-portal/promotions/summary" in paths
    assert "/api/ifood-portal/promotions/comparison" in paths
    assert "/api/ifood-portal/promotions/financial-composition" in paths
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_PROMOTIONS)
    assert CAUSAL_INFERENCE is False
    assert promotional_value_order_line(
        store_promotion_value=Decimal("10"), ifood_promotion_value=None
    ) == Decimal("10")
    abs_d, pct_d = ticket_delta(
        ticket_with=Decimal("80"), ticket_without=Decimal("100")
    )
    assert abs_d == Decimal("-20")
    assert pct_d == Decimal("-20")
    assert ticket_delta(ticket_with=Decimal("10"), ticket_without=Decimal("0"))[1] is None


@pytest.mark.asyncio
async def test_empty_and_orders_without_promo(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="promo-empty")
    svc = IfoodPortalPromotionAnalyticsService(db_session)
    empty = await svc.summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert empty["has_data"] is False
    assert empty["causal_inference"] is False

    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=datetime(2026, 7, 10, 15, 0, tzinfo=UTC),
        store_promo=None,
        ifood_promo=None,
        network_promo=None,
    )
    bare = await svc.summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert bare["has_orders"] is True
    assert bare["has_data"] is False
    avail = await svc.availability(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert avail["has_orders"] is True
    assert avail["has_order_promo_signals"] is False


@pytest.mark.asyncio
async def test_summary_promoted_variants_and_tickets(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="promo-sum")
    t0 = datetime(2026, 7, 10, 15, 0, tzinfo=UTC)
    # loja
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("80"),
        store_promo=Decimal("10"),
        ifood_promo=Decimal("0"),
        network_promo=Decimal("0"),
    )
    # ifood
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("90"),
        store_promo=Decimal("0"),
        ifood_promo=Decimal("15"),
        network_promo=Decimal("0"),
    )
    # ambos
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("70"),
        store_promo=Decimal("5"),
        ifood_promo=Decimal("5"),
        network_promo=Decimal("0"),
    )
    # sem promoção conhecida
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("100"),
        store_promo=Decimal("0"),
        ifood_promo=Decimal("0"),
        network_promo=Decimal("0"),
    )
    # desconhecido (todos null)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("120"),
        store_promo=None,
        ifood_promo=None,
        network_promo=None,
    )

    svc = IfoodPortalPromotionAnalyticsService(db_session)
    data = await svc.summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    o = data["orders"]
    assert data["has_data"] is True
    assert o["total_orders"] == 5
    assert o["promoted_orders"] == 3
    assert o["promo_known_orders"] == 4
    assert o["promo_unknown_orders"] == 1
    assert o["non_promoted_known_orders"] == 1
    assert o["promoted_share_percent"] == Decimal("75")
    assert o["store_promotion_value_total"] == Decimal("15")
    assert o["ifood_promotion_value_total"] == Decimal("20")
    assert o["observed_promotion_value_total"] == Decimal("35")
    assert o["ticket_medio_promoted"] == ticket_medio(
        sum_customer_paid=Decimal("240"), orders_with_paid=3
    )
    assert o["ticket_medio_non_promoted"] == Decimal("100")
    assert o["ticket_delta_absolute"] == Decimal("-20")
    assert data["causal_inference"] is False


@pytest.mark.asyncio
async def test_financial_separate_and_composition(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="promo-fin")
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=datetime(2026, 7, 5, 12, 0, tzinfo=UTC),
        store_promo=Decimal("10"),
        ifood_promo=Decimal("0"),
        network_promo=Decimal("0"),
        paid=Decimal("80"),
    )
    await _fin(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.STORE_PROMOTION,
        amount=Decimal("-50"),
        row_n=1,
    )
    await _fin(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
        amount=Decimal("20"),
        row_n=2,
    )

    promo = IfoodPortalPromotionAnalyticsService(db_session)
    summary = await promo.summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert summary["orders"]["store_promotion_value_total"] == Decimal("10")
    assert summary["financial"]["store_promotion_net"] == Decimal("-50")
    assert summary["financial"]["ifood_subsidy_net"] == Decimal("20")
    # não misturar: observed != store financial
    assert summary["orders"]["observed_promotion_value_total"] != summary["financial"][
        "store_promotion_net"
    ]

    comp = await promo.financial_composition(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert comp["has_data"] is True
    assert comp["financial_entries_link"] == "/ifood/financeiro"
    cats = {i["category"]: i for i in comp["items"]}
    assert cats["store_promotion"]["net_amount"] == Decimal("-50")
    assert cats["ifood_subsidy"]["net_amount"] == Decimal("20")

    fin = IfoodPortalFinancialAnalyticsService(db_session)
    fin_sum = await fin.summary(
        actor,
        competence_from=date(2026, 7, 1),
        competence_to=date(2026, 7, 1),
        store_id=None,
    )
    assert fin_sum["store_promotions"] == Decimal("-50")
    assert fin_sum["ifood_subsidies"] == Decimal("20")


@pytest.mark.asyncio
async def test_consistency_with_operations(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="promo-ops")
    t0 = datetime(2026, 7, 12, 18, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("80"),
        store_promo=Decimal("12"),
        ifood_promo=Decimal("0"),
        network_promo=Decimal("0"),
        status="CANCELADO",
        prep=600,
        delay=120,
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("100"),
        store_promo=Decimal("0"),
        ifood_promo=Decimal("0"),
        network_promo=Decimal("0"),
        prep=400,
        delay=0,
    )

    promo = IfoodPortalPromotionAnalyticsService(db_session)
    ops = IfoodPortalOperationsAnalyticsService(db_session)
    p_sum = await promo.summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    o_sum = await ops.summary(
        actor,
        ordered_from=datetime(2026, 7, 1, tzinfo=UTC),
        ordered_to=datetime(2026, 7, 31, 23, 59, 59, tzinfo=UTC),
        store_id=None,
    )
    assert p_sum["orders"]["promoted_orders"] == o_sum["promoted_orders"]
    assert p_sum["orders"]["ticket_medio_promoted"] == ticket_medio(
        sum_customer_paid=Decimal("80"), orders_with_paid=1
    )

    cmp = await promo.comparison(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert cmp["causal_inference"] is False
    assert cmp["with_promotion"]["orders_count"] == 1
    assert cmp["without_promotion"]["orders_count"] == 1
    assert cmp["with_promotion"]["cancelled_orders"] == 1
    assert is_promoted(
        store_promotion_value=Decimal("12"),
        ifood_promotion_value=Decimal("0"),
        network_promotion_value=Decimal("0"),
    )


@pytest.mark.asyncio
async def test_trend_stores_types_hour_weekday_orders(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="promo-trend")
    store_b = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja B",
        slug="promo-trend-b",
        is_active=False,
        timezone="America/Sao_Paulo",
    )
    db_session.add(store_b)
    await db_session.commit()

    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=datetime(2026, 7, 10, 15, 0, tzinfo=UTC),
        store_promo=Decimal("8"),
        ifood_promo=Decimal("0"),
        network_promo=Decimal("0"),
        paid=Decimal("80"),
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store_b.id,
        import_id=imp.id,
        ordered_at=datetime(2026, 8, 3, 20, 0, tzinfo=UTC),
        store_promo=Decimal("0"),
        ifood_promo=Decimal("5"),
        network_promo=Decimal("0"),
        paid=Decimal("90"),
    )
    await _fin(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        category=IfoodPortalFinancialCategory.STORE_PROMOTION,
        amount=Decimal("-30"),
        competence=date(2026, 7, 1),
        row_n=1,
    )

    svc = IfoodPortalPromotionAnalyticsService(db_session)
    trend = await svc.trend(
        actor, month_from="2026-07", month_to="2026-08", store_id=None
    )
    assert trend["has_data"] is True
    assert len(trend["points"]) == 2
    assert trend["points"][0]["promoted_orders"] == 1
    assert trend["points"][0]["financial_store_promotion_net"] == Decimal("-30")
    assert trend["points"][1]["promoted_orders"] == 1

    stores = await svc.by_store(
        actor, month_from="2026-07", month_to="2026-08", store_id=None
    )
    assert stores["has_data"] is True
    assert len(stores["items"]) >= 2
    inactive = next(i for i in stores["items"] if i["store_id"] == store_b.id)
    assert inactive["store_is_active"] is False

    types = await svc.types(
        actor, month_from="2026-07", month_to="2026-08", store_id=None
    )
    assert types["available"] is False
    assert types["items"] == []

    hours = await svc.by_hour(
        actor, month_from="2026-07", month_to="2026-07", store_id=store.id
    )
    assert hours["has_data"] is True
    assert sum(i["promoted_orders"] for i in hours["items"]) == 1

    weekdays = await svc.by_weekday(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert weekdays["has_data"] is True
    assert [i["weekday"] for i in weekdays["items"]] == list(range(7))

    page = await svc.orders(
        actor,
        month_from="2026-07",
        month_to="2026-08",
        store_id=None,
        is_promoted=True,
        limit=10,
        offset=0,
    )
    assert page["total"] == 2
    assert all(i["is_promoted"] for i in page["items"])
    for item in page["items"]:
        assert "email" not in item
        assert "phone" not in item
        assert "cpf" not in item
        assert "customer_name" not in item


@pytest.mark.asyncio
async def test_cross_tenant_store_404(db_session: AsyncSession) -> None:
    _t1, actor1, _s1, _i1 = await _seed(db_session, slug="promo-t1")
    _t2, _a2, store2, _i2 = await _seed(db_session, slug="promo-t2")
    svc = IfoodPortalPromotionAnalyticsService(db_session)
    with pytest.raises(HTTPException) as exc:
        await svc.summary(
            actor1, month_from="2026-07", month_to="2026-07", store_id=store2.id
        )
    assert exc.value.status_code == 404
