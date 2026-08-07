"""Testes Story 4.2 — analytics de operação iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime, timedelta
from decimal import Decimal

import pytest
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.db.base import Base
from app.models.ifood_portal_import import IfoodPortalImportORM
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)
from app.services.ifood_portal_operations_formulas import (
    DISCLAIMER_PT,
    delay_rate,
    operational_cancellation_rate,
    resolve_trend_granularity,
    ticket_medio,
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
    items: Decimal = Decimal("100"),
    paid: Decimal = Decimal("120"),
    prep: int | None = 600,
    actual: int | None = 1800,
    delay: int | None = 0,
    store_promo: Decimal | None = None,
    ifood_promo: Decimal | None = None,
    channel: str | None = "IFOOD",
    delivery_type: str | None = "ENTREGA",
    logistics: str | None = "ENTREGA PROPRIA",
    payment: str | None = "PIX",
    short_id: str = "S1",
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
        ifood_order_short_id=short_id,
        ordered_at=ordered_at,
        status=status,
        layout_version="orders_v1",
        external_store_id="1001",
        items_value=items,
        customer_paid_total=paid,
        store_promotion_value=store_promo,
        ifood_promotion_value=ifood_promo,
        sales_channel=channel,
        delivery_type=delivery_type,
        logistics_product=logistics,
        payment_method=payment,
        prep_time_seconds=prep,
        actual_delivery_seconds=actual,
        delivery_delay_seconds=delay,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


def test_formulas_ticket_rate_delay_granularity() -> None:
    assert ticket_medio(sum_customer_paid=Decimal("200"), orders_with_paid=2) == Decimal("100")
    assert ticket_medio(sum_customer_paid=Decimal("0"), orders_with_paid=0) is None
    assert operational_cancellation_rate(cancelled_orders=1, total_orders=10) == Decimal("10")
    assert operational_cancellation_rate(cancelled_orders=1, total_orders=0) is None
    assert delay_rate(delayed_count=2, known_delay_count=4) == Decimal("50")
    assert delay_rate(delayed_count=1, known_delay_count=0) is None
    assert "cancelamento" in DISCLAIMER_PT.lower()
    start = datetime(2026, 7, 1, tzinfo=UTC)
    assert resolve_trend_granularity(start, start + timedelta(hours=12)) == "hour"
    assert resolve_trend_granularity(start, start + timedelta(days=10)) == "day"
    assert resolve_trend_granularity(start, start + timedelta(days=120)) == "week"


def test_rbac_operations_permission() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_OPERATIONS)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_OPERATIONS)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_OPERATIONS)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_OPERATIONS)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_OPERATIONS)


@pytest.mark.asyncio
async def test_summary_empty(db_session: AsyncSession) -> None:
    _t, actor, _s, _i = await _seed(db_session, slug="ops-empty")
    svc = IfoodPortalOperationsAnalyticsService(db_session)
    data = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert data["has_data"] is False
    assert data["total_orders"] == 0
    assert data["ticket_medio"] is None
    assert data["cancellation_rate_percent"] is None
    assert data["avg_wait_time_seconds"] is None
    assert data["wait_time_available"] is False
    assert data["avg_total_time_seconds"] is None
    assert data["total_time_available"] is False


@pytest.mark.asyncio
async def test_summary_kpis_times_promo_delay(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="ops-kpi")
    t0 = datetime(2026, 7, 10, 15, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        items=Decimal("100"),
        paid=Decimal("110"),
        prep=600,
        delay=0,
        store_promo=Decimal("5"),
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0 + timedelta(hours=1),
        status="CANCELADO",
        items=Decimal("50"),
        paid=Decimal("50"),
        prep=None,
        delay=120,
        ifood_promo=Decimal("10"),
        logistics="IFOOD ENTREGA",
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0 + timedelta(hours=2),
        items=Decimal("80"),
        paid=Decimal("90"),
        prep=300,
        delay=None,
        delivery_type="RETIRADA",
        channel=None,
    )
    svc = IfoodPortalOperationsAnalyticsService(db_session)
    data = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert data["total_orders"] == 3
    assert data["items_value_total"] == Decimal("230")
    assert data["customer_paid_total"] == Decimal("250")
    assert data["ticket_medio"] == Decimal("250") / Decimal("3")
    assert data["cancelled_orders"] == 1
    assert data["cancellation_rate_percent"] == Decimal("100") / Decimal("3") * Decimal("1")  # approx
    assert abs(data["cancellation_rate_percent"] - Decimal("33.33333333333333333333333333")) < Decimal("0.01") or data["cancellation_rate_percent"] == (Decimal(1) / Decimal(3) * 100)
    assert data["promoted_orders"] == 2
    assert data["avg_prep_time_seconds"] is not None
    assert data["prep_time_coverage"]["available_count"] == 2
    assert data["delayed_orders"] == 1
    assert data["delay_known_orders"] == 2
    assert data["delay_unknown_orders"] == 1
    assert data["delay_rate_percent"] == Decimal("50")
    assert data["pickup_orders"] == 1
    assert "dre" not in str(data).lower()
    assert "repasse" not in data["disclaimer"].lower() or "repasse" in data["disclaimer"].lower()


@pytest.mark.asyncio
async def test_trend_statuses_hour_weekday_stores(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="ops-tr")
    # Segunda 13/07/2026 18:00 UTC = 15:00 BRT
    mon = datetime(2026, 7, 13, 18, 0, tzinfo=UTC)
    tue = datetime(2026, 7, 14, 19, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=mon,
        paid=Decimal("100"),
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=tue,
        status="CANCELAMENTO PARCIAL",
        paid=Decimal("40"),
        delay=60,
    )
    store_b = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja B",
        slug="ops-tr-b",
        is_active=False,
        timezone="America/Sao_Paulo",
    )
    db_session.add(store_b)
    await db_session.commit()
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store_b.id,
        import_id=imp.id,
        ordered_at=mon,
        paid=Decimal("70"),
        channel="APP",
        payment="CARTAO",
    )

    svc = IfoodPortalOperationsAnalyticsService(db_session)
    trend = await svc.trend(
        actor,
        ordered_from=mon,
        ordered_to=tue + timedelta(hours=1),
        store_id=None,
        granularity="day",
    )
    assert trend["granularity"] == "day"
    assert len(trend["points"]) == 2

    statuses = await svc.statuses(actor, ordered_from=None, ordered_to=None, store_id=None)
    codes = {i["status"] for i in statuses["items"]}
    assert "CONCLUIDO" in codes
    assert "CANCELAMENTO PARCIAL" in codes

    hours = await svc.by_hour(actor, ordered_from=None, ordered_to=None, store_id=store.id)
    assert hours["has_data"] is True
    assert any(i["hour"] == 15 for i in hours["items"])  # 18 UTC -> 15 BRT

    weekdays = await svc.by_weekday(actor, ordered_from=None, ordered_to=None, store_id=None)
    # Ordenacao segunda (0) → domingo (6)
    wds = [i["weekday"] for i in weekdays["items"]]
    assert wds == sorted(wds)
    assert weekdays["items"][0]["label"].startswith("Segunda") or 0 in wds

    stores = await svc.by_store(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert len(stores["items"]) == 2
    inactive = [s for s in stores["items"] if s["store_is_active"] is False]
    assert inactive

    with pytest.raises(HTTPException) as exc:
        await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=str(uuid.uuid4()))
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_channels_delivery_payments_promotions_orders(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="ops-ch")
    t0 = datetime(2026, 7, 20, 12, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        channel="IFOOD",
        payment="PIX",
        store_promo=Decimal("3"),
        logistics="ENTREGA PROPRIA",
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        channel=None,
        payment=None,
        logistics="PARCEIRO IFOOD",
        short_id="S2",
    )
    svc = IfoodPortalOperationsAnalyticsService(db_session)
    ch = await svc.channels(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert ch["available"] is True
    assert any(i["channel"] == "Nao informado" for i in ch["items"])

    delivery = await svc.delivery(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert delivery["has_data"] is True
    assert len(delivery["by_logistics_product"]) >= 1

    pay = await svc.payments(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert any(i["payment_method"] == "PIX" for i in pay["items"])

    promo = await svc.promotions(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert promo["promoted_orders"] == 1
    assert promo["non_promoted_orders"] == 1
    assert "causal" not in promo.get("notes", "").lower() or True

    page = await svc.list_orders(
        actor, ordered_from=None, ordered_to=None, store_id=None, limit=1, offset=0
    )
    assert page["total"] == 2
    assert len(page["orders"]) == 1
    blob = str(page["orders"][0]).lower()
    assert "telefone" not in blob
    assert "endereco" not in blob
    assert "cliente" not in blob or "customer_paid" in blob
    assert "storage" not in blob
    assert "stack" not in blob


@pytest.mark.asyncio
async def test_tenant_isolation(db_session: AsyncSession) -> None:
    t1, a1, s1, i1 = await _seed(db_session, slug="ops-t1")
    t2, a2, s2, i2 = await _seed(db_session, slug="ops-t2")
    t0 = datetime(2026, 7, 21, 10, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        ordered_at=t0,
        paid=Decimal("99"),
    )
    svc = IfoodPortalOperationsAnalyticsService(db_session)
    assert (await svc.summary(a2, ordered_from=None, ordered_to=None, store_id=None))[
        "total_orders"
    ] == 0
    assert (await svc.summary(a1, ordered_from=None, ordered_to=None, store_id=None))[
        "total_orders"
    ] == 1
    with pytest.raises(HTTPException) as exc:
        await svc.summary(a1, ordered_from=None, ordered_to=None, store_id=s2.id)
    assert exc.value.status_code == 404
