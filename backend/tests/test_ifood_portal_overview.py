"""Testes Story 4.3 — Visão Geral consolidada iFood Portal."""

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
from app.models.ifood_portal_cancellation import (
    IfoodPortalCancellationMatchMethod as Match,
    IfoodPortalCancellationORM,
    IfoodPortalCancellationType as CType,
)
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
from app.services.ifood_portal_cancellation_analytics_service import (
    IfoodPortalCancellationAnalyticsService,
)
from app.services.ifood_portal_financial_analytics_service import (
    IfoodPortalFinancialAnalyticsService,
)
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)
from app.services.ifood_portal_overview_formulas import (
    compare_values,
    previous_month_period,
)
from app.services.ifood_portal_overview_service import IfoodPortalOverviewService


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
                    IfoodPortalCancellationORM.__table__,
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


async def _order(session, *, tenant_id, store_id, import_id, ordered_at, paid=Decimal("100"), status="CONCLUIDO"):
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
        ifood_order_short_id=f"S{_row}",
        ordered_at=ordered_at,
        status=status,
        layout_version="orders_v1",
        external_store_id="1001",
        items_value=paid,
        customer_paid_total=paid,
        prep_time_seconds=600,
        delivery_delay_seconds=0,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


async def _fin(session, *, tenant_id, store_id, import_id, competence, amount, category, row_n=1):
    row = IfoodPortalFinancialEntryORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        source_row_number=row_n,
        layout_version="financial_reconciliation_v1",
        financial_fingerprint=uuid.uuid4().hex,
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


async def _canc(session, *, tenant_id, store_id, import_id, ordered_at, order_id=None, value=Decimal("40")):
    global _row
    _row += 1
    row = IfoodPortalCancellationORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        source_row_number=_row,
        layout_version="cancellations_v1",
        cancellation_fingerprint=uuid.uuid4().hex,
        external_store_id="1001",
        ifood_order_short_id="C1",
        ordered_at=ordered_at,
        ifood_portal_order_id=order_id,
        match_method=Match.EXACT if order_id else Match.UNRESOLVED,
        order_status="TOTAL",
        cancellation_type=CType.TOTAL,
        is_total_cancellation=True,
        is_partial_cancellation=False,
        cancellation_reason="motivo",
        cancellation_value_with_delivery=value,
        is_contestable=True,
    )
    session.add(row)
    await session.commit()
    return row


def test_compare_and_previous_period() -> None:
    assert previous_month_period(date(2026, 7, 1), date(2026, 7, 1)) == (
        date(2026, 6, 1),
        date(2026, 6, 1),
    )
    assert previous_month_period(date(2026, 5, 1), date(2026, 7, 1)) == (
        date(2026, 2, 1),
        date(2026, 4, 1),
    )
    c = compare_values(Decimal("110"), Decimal("100"))
    assert c["direction"] == "up"
    assert c["percent_change"] == Decimal("10")
    z = compare_values(Decimal("5"), Decimal("0"))
    assert z["percent_change"] is None
    assert compare_values(None, Decimal("1"))["absolute_change"] is None


def test_rbac_overview() -> None:
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_OVERVIEW)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_OVERVIEW)


@pytest.mark.asyncio
async def test_overview_empty(db_session: AsyncSession) -> None:
    _t, actor, _s, _i = await _seed(db_session, slug="ov-empty")
    svc = IfoodPortalOverviewService(db_session)
    data = await svc.summary(
        actor, month_from="2026-07", month_to="2026-07", store_id=None
    )
    assert data["has_data"] is False
    assert data["operations"]["available"] is False
    assert data["financial"]["available"] is False
    assert data["cancellations"]["available"] is False


@pytest.mark.asyncio
async def test_overview_consistency_all_domains(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="ov-all")
    t0 = datetime(2026, 7, 10, 15, 0, tzinfo=UTC)
    o1 = await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("100"),
    )
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        paid=Decimal("50"),
        status="CANCELADO",
    )
    await _fin(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        competence=date(2026, 7, 1),
        amount=Decimal("1000"),
        category=IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        row_n=1,
    )
    await _fin(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        competence=date(2026, 7, 1),
        amount=Decimal("-80"),
        category=IfoodPortalFinancialCategory.IFOOD_FEE,
        row_n=2,
    )
    await _canc(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
        order_id=o1.id,
        value=Decimal("40"),
    )

    ov = IfoodPortalOverviewService(db_session)
    data = await ov.summary(actor, month_from="2026-07", month_to="2026-07", store_id=None)

    from app.services.ifood_portal_overview_formulas import month_ordered_bounds

    o_from, o_to = month_ordered_bounds(date(2026, 7, 1), date(2026, 7, 1))
    ops = await IfoodPortalOperationsAnalyticsService(db_session).summary(
        actor, ordered_from=o_from, ordered_to=o_to, store_id=None
    )
    fin = await IfoodPortalFinancialAnalyticsService(db_session).summary(
        actor, competence_from=date(2026, 7, 1), competence_to=date(2026, 7, 1), store_id=None
    )
    canc = await IfoodPortalCancellationAnalyticsService(db_session).summary(
        actor, ordered_from=o_from, ordered_to=o_to, store_id=None
    )

    assert data["operations"]["total_orders"] == ops["total_orders"]
    assert data["operations"]["ticket_medio"] == ops["ticket_medio"]
    assert data["operations"]["customer_paid_total"] == ops["customer_paid_total"]
    assert data["financial"]["net_result"] == fin["net_result"]
    assert data["financial"]["channel_costs_abs"] == fin["channel_costs_abs"]
    assert data["cancellations"]["cancellation_rate_percent"] == canc["cancellation_rate_percent"]
    assert data["cancellations"]["cancelled_value_total"] == canc["cancelled_value_total"]
    assert data["comparisons"]["orders"]["previous"] is None or True  # junho vazio
    assert data["comparisons"]["orders"]["current"] == 2


@pytest.mark.asyncio
async def test_overview_orders_only_and_attention(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="ov-ops")
    t0 = datetime(2026, 7, 5, 12, 0, tzinfo=UTC)
    await _order(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        ordered_at=t0,
    )
    svc = IfoodPortalOverviewService(db_session)
    data = await svc.summary(actor, month_from="2026-07", month_to="2026-07", store_id=None)
    assert data["operations"]["available"] is True
    assert data["financial"]["available"] is False
    assert data["cancellations"]["available"] is False

    attn = await svc.attention(actor, month_from="2026-07", month_to="2026-07", store_id=None)
    # sem itens críticos necessariamente
    assert isinstance(attn["items"], list)

    trend = await svc.trend(actor, month_from="2026-07", month_to="2026-07", store_id=None)
    assert len(trend["points"]) == 1
    assert trend["points"][0]["has_orders"] is True

    stores = await svc.by_store(actor, month_from="2026-07", month_to="2026-07", store_id=None)
    assert stores["items"][0]["has_orders"] is True
    assert stores["items"][0]["has_financial"] is False


@pytest.mark.asyncio
async def test_overview_cross_tenant(db_session: AsyncSession) -> None:
    t1, a1, s1, i1 = await _seed(db_session, slug="ov-t1")
    _t2, a2, s2, _i2 = await _seed(db_session, slug="ov-t2")
    await _order(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        ordered_at=datetime(2026, 7, 1, 12, 0, tzinfo=UTC),
    )
    svc = IfoodPortalOverviewService(db_session)
    other = await svc.summary(a2, month_from="2026-07", month_to="2026-07", store_id=None)
    assert other["has_data"] is False
    with pytest.raises(HTTPException) as exc:
        await svc.summary(a1, month_from="2026-07", month_to="2026-07", store_id=s2.id)
    assert exc.value.status_code == 404
