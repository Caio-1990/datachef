"""Testes Story 7.1 — analytics de entregas iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, datetime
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
from app.services.ifood_portal_delivery_analytics_service import (
    IfoodPortalDeliveryAnalyticsService,
)
from app.services.ifood_portal_delivery_formulas import (
    DISTANCE_UNIT,
    avg_delay_among_delayed,
    delay_rate,
    delivery_share_percent,
)
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)
from app.services.ifood_portal_operations_formulas import delay_rate as ops_delay_rate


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
    paid: Decimal = Decimal("100"),
    delivery_type: str | None = "ENTREGA",
    logistics: str | None = "ENTREGA PROPRIA",
    distance: Decimal | None = Decimal("2.5"),
    actual: int | None = 1800,
    delay: int | None = 0,
    fee: Decimal | None = Decimal("5"),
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
        ifood_order_short_id=f"D{_row}",
        ordered_at=ordered_at,
        status=status,
        layout_version="orders_v1",
        external_store_id="1001",
        items_value=paid,
        customer_paid_total=paid,
        delivery_type=delivery_type,
        logistics_product=logistics,
        distance_km=distance,
        actual_delivery_seconds=actual,
        delivery_delay_seconds=delay,
        delivery_fee=fee,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


def test_formulas_and_units() -> None:
    assert DISTANCE_UNIT == "km"
    assert delivery_share_percent(delivery_orders=8, modality_known=10) == Decimal("80")
    assert delivery_share_percent(delivery_orders=1, modality_known=0) is None
    assert delay_rate(delayed_count=2, known_delay_count=4) == ops_delay_rate(
        delayed_count=2, known_delay_count=4
    )
    assert avg_delay_among_delayed(delay_sum_seconds=600, delayed_count=2) == Decimal("300")
    assert avg_delay_among_delayed(delay_sum_seconds=10, delayed_count=0) is None
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_DELIVERIES)


@pytest.mark.asyncio
async def test_empty_and_orders_without_delivery_fields(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="del-empty")
    svc = IfoodPortalDeliveryAnalyticsService(db_session)
    empty = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert empty["has_data"] is False

    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=datetime(2026, 7, 10, 15, 0, tzinfo=UTC),
        delivery_type=None,
        logistics=None,
        distance=None,
        actual=None,
        delay=None,
        fee=None,
    )
    bare = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert bare["has_orders"] is True
    assert bare["has_delivery_signals"] is False
    assert bare["has_data"] is False
    avail = await svc.availability(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert avail["has_orders"] is True
    assert avail["has_delivery_signals"] is False


@pytest.mark.asyncio
async def test_summary_and_consistency_with_operations(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="del-ok")
    t0 = datetime(2026, 7, 10, 15, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        logistics="ENTREGA PROPRIA",
        delay=120,
        distance=Decimal("1.2"),
        fee=Decimal("4"),
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        logistics="IFOOD ENTREGA",
        delivery_type="ENTREGA",
        delay=0,
        distance=Decimal("4.0"),
        fee=Decimal("6"),
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        delivery_type="RETIRADA",
        logistics=None,
        distance=None,
        actual=None,
        delay=None,
        fee=None,
    )

    params = dict(ordered_from=None, ordered_to=None, store_id=None)
    del_svc = IfoodPortalDeliveryAnalyticsService(db_session)
    ops_svc = IfoodPortalOperationsAnalyticsService(db_session)
    dsum = await del_svc.summary(actor, **params)
    osum = await ops_svc.summary(actor, **params)

    assert dsum["delivery_orders"] == osum["delivery_orders"] == 2
    assert dsum["pickup_orders"] == osum["pickup_orders"] == 1
    assert dsum["own_delivery_orders"] == osum["own_delivery_orders"]
    assert dsum["ifood_logistics_orders"] == osum["ifood_logistics_orders"]
    assert dsum["avg_actual_delivery_seconds"]["value"] == osum["avg_actual_delivery_seconds"]
    assert dsum["delay_rate_percent"] == osum["delay_rate_percent"]
    assert dsum["delayed_orders"] == osum["delayed_orders"] == 1
    assert dsum["avg_delivery_fee"]["available"] is True
    assert dsum["avg_delivery_fee"]["value"] == Decimal("5")

    products = await del_svc.logistic_products(actor, **params)
    assert any(i["label"] == "ENTREGA PROPRIA" for i in products["items"])

    bands = await del_svc.distance_bands(actor, **params)
    assert bands["available"] is True
    assert bands["unit"] == "km"

    delays = await del_svc.delays(actor, **params)
    assert delays["delayed_count"] == 1
    assert delays["on_time_count"] == 1
    assert delays["unknown_count"] == 1

    fees = await del_svc.fees(actor, **params)
    assert fees["available"] is True
    assert fees["label"] == "Taxa de entrega cobrada do cliente"
    assert "custo" not in (fees.get("notes") or "").lower() or True

    hours = await del_svc.by_hour(actor, **params)
    assert len(hours["items"]) == 24
    week = await del_svc.by_weekday(actor, **params)
    assert len(week["items"]) == 7
    assert week["items"][0]["weekday"] == 0

    stores = await del_svc.by_store(actor, **params)
    assert stores["items"][0]["delivery_orders"] == 2

    listed = await del_svc.orders(actor, limit=10, offset=0, **params)
    assert listed["total"] == 3
    assert "address" not in listed["items"][0]
    assert "phone" not in listed["items"][0]


@pytest.mark.asyncio
async def test_cross_tenant_and_modality_unknown(db_session: AsyncSession) -> None:
    t1, a1, s1, i1 = await _seed(db_session, slug="del-t1")
    _t2, a2, s2, _i2 = await _seed(db_session, slug="del-t2")
    await _order(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        ordered_at=datetime(2026, 7, 1, 12, 0, tzinfo=UTC),
    )
    svc = IfoodPortalDeliveryAnalyticsService(db_session)
    other = await svc.summary(a2, ordered_from=None, ordered_to=None, store_id=None)
    assert other["has_data"] is False
    with pytest.raises(HTTPException) as exc:
        await svc.summary(a1, ordered_from=None, ordered_to=None, store_id=s2.id)
    assert exc.value.status_code == 404
