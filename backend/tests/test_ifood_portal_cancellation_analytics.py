"""Testes Story 6.2 — analytics de cancelamentos iFood Portal."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator
from datetime import UTC, date, datetime, timedelta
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
from app.models.ifood_portal_import import IfoodPortalImportORM
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.models.user_account import UserAccountORM
from app.models.user_role import UserRoleORM
from app.schemas.ifood_portal_cancellation_analytics import (
    IfoodPortalCancellationContestabilityResponse,
)
from app.services.ifood_portal_cancellation_analytics_service import (
    IfoodPortalCancellationAnalyticsService,
)
from app.services.ifood_portal_cancellation_formulas import (
    CONTEST_DUE_SOON_DAYS,
    DISCLAIMER_PT,
    PROJECT_TZ,
    cancellation_rate,
    contest_deadline_bucket,
    contestable_rate,
    official_cancellation_amount,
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
        import_type="cancellations",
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


async def _order(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    import_id: str,
    short_id: str,
    ordered_at: datetime,
    row_n: int = 1,
) -> IfoodPortalOrderORM:
    row = IfoodPortalOrderORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        first_import_id=import_id,
        last_import_id=import_id,
        source_row_number=row_n,
        ifood_order_uuid=str(uuid.uuid4()),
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


_row_counter = 0


async def _cancel(
    session: AsyncSession,
    *,
    tenant_id: str,
    store_id: str,
    import_id: str,
    short_id: str,
    ordered_at: datetime,
    value: Decimal = Decimal("50.00"),
    match_method: str = Match.EXACT,
    cancellation_type: str = CType.TOTAL,
    order_id: str | None = None,
    order_uuid: str | None = None,
    is_contestable: bool | None = None,
    contest_deadline: date | None = None,
    contest_status: str | None = None,
    reason: str = "Cliente desistiu",
    origin: str | None = None,
    time_diff: int | None = None,
) -> IfoodPortalCancellationORM:
    global _row_counter
    _row_counter += 1
    is_total = cancellation_type == CType.TOTAL
    is_partial = cancellation_type == CType.PARTIAL
    row = IfoodPortalCancellationORM(
        tenant_id=tenant_id,
        store_id=store_id,
        import_id=import_id,
        source_row_number=_row_counter,
        layout_version="cancellations_v1",
        cancellation_fingerprint=uuid.uuid4().hex,
        external_store_id="1001",
        ifood_order_short_id=short_id,
        ordered_at=ordered_at,
        ifood_portal_order_id=order_id,
        ifood_order_uuid=order_uuid,
        match_method=match_method,
        match_time_difference_seconds=time_diff,
        order_status="TOTAL" if is_total else ("PARCIAL" if is_partial else "UNKNOWN"),
        cancellation_type=cancellation_type,
        is_total_cancellation=is_total,
        is_partial_cancellation=is_partial,
        cancellation_reason=reason,
        cancellation_origin=origin,
        cancellation_value_with_delivery=value,
        is_contestable=is_contestable,
        contest_deadline=contest_deadline,
        contest_status=contest_status,
    )
    session.add(row)
    await session.commit()
    await session.refresh(row)
    return row


def _day(d: int = 10) -> datetime:
    return datetime(2026, 7, d, 15, 0, tzinfo=UTC)


# --- formulas ---


def test_formulas_official_value_and_rate() -> None:
    assert official_cancellation_amount(
        cancellation_value_with_delivery=Decimal("10"),
        cancellation_value=Decimal("99"),
    ) == Decimal("10")
    assert cancellation_rate(distinct_linked_affected_orders=1, total_orders=10) == Decimal("10")
    assert cancellation_rate(distinct_linked_affected_orders=1, total_orders=0) is None
    assert contestable_rate(contestable_count=2, known_contestability_count=4) == Decimal("50")
    assert contestable_rate(contestable_count=1, known_contestability_count=0) is None
    assert "perda financeira líquida" in DISCLAIMER_PT.lower() or "perda financeira liquida" in DISCLAIMER_PT.lower() or "perda" in DISCLAIMER_PT.lower()


def test_contest_deadline_buckets_timezone() -> None:
    today = date(2026, 7, 15)
    assert contest_deadline_bucket(None, today=today) == "no_deadline"
    assert contest_deadline_bucket(date(2026, 7, 14), today=today) == "expired"
    assert contest_deadline_bucket(today, today=today) == "due_soon"
    assert contest_deadline_bucket(today + timedelta(days=CONTEST_DUE_SOON_DAYS), today=today) == "due_soon"
    assert contest_deadline_bucket(today + timedelta(days=CONTEST_DUE_SOON_DAYS + 1), today=today) == "future"
    assert PROJECT_TZ.key == "America/Sao_Paulo"


def test_rbac_cancellations_permission() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.IFOOD_PORTAL_CANCELLATIONS)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.IFOOD_PORTAL_CANCELLATIONS)
    assert has_permission(UserRole.DIRETORIA, Permission.IFOOD_PORTAL_CANCELLATIONS)
    assert has_permission(UserRole.GERENCIA, Permission.IFOOD_PORTAL_CANCELLATIONS)
    assert not has_permission(UserRole.OPERACIONAL, Permission.IFOOD_PORTAL_CANCELLATIONS)


# --- summary / rate / matching / contest ---


@pytest.mark.asyncio
async def test_summary_empty(db_session: AsyncSession) -> None:
    _t, actor, _s, _i = await _seed(db_session, slug="can-empty")
    svc = IfoodPortalCancellationAnalyticsService(db_session)
    data = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert data["has_data"] is False
    assert data["occurrences_count"] == 0
    assert data["average_value_per_occurrence"] is None
    assert data["cancellation_rate_percent"] is None or data["total_orders"] == 0
    assert "perda" in data["disclaimer"].lower() or "líquida" in data["disclaimer"].lower() or "liquida" in data["disclaimer"].lower()


@pytest.mark.asyncio
async def test_summary_occurrences_vs_orders_and_types(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="can-kpi")
    t0 = _day(10)
    o1 = await _order(
        db_session, tenant_id=tenant.id, store_id=store.id, import_id=imp.id, short_id="A1", ordered_at=t0, row_n=1
    )
    o2 = await _order(
        db_session, tenant_id=tenant.id, store_id=store.id, import_id=imp.id, short_id="A2", ordered_at=t0, row_n=2
    )
    for i in range(8):
        await _order(
            db_session,
            tenant_id=tenant.id,
            store_id=store.id,
            import_id=imp.id,
            short_id=f"X{i}",
            ordered_at=t0,
            row_n=10 + i,
        )
    # duas ocorrencias no mesmo pedido
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="A1",
        ordered_at=t0,
        value=Decimal("30"),
        order_id=o1.id,
        match_method=Match.EXACT,
        cancellation_type=CType.TOTAL,
        is_contestable=True,
        contest_deadline=datetime.now(PROJECT_TZ).date() + timedelta(days=1),
        reason="Motivo A",
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="A1",
        ordered_at=t0,
        value=Decimal("20"),
        order_id=o1.id,
        match_method=Match.TIME_WINDOW,
        cancellation_type=CType.PARTIAL,
        is_contestable=False,
        time_diff=120,
        reason="Motivo B",
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="A2",
        ordered_at=t0,
        value=Decimal("40"),
        order_id=o2.id,
        match_method=Match.EXACT,
        cancellation_type=CType.TOTAL,
        is_contestable=None,
        reason="Motivo A",
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="U9",
        ordered_at=t0,
        value=Decimal("15"),
        match_method=Match.UNRESOLVED,
        cancellation_type="unknown",
        reason="Motivo U",
    )

    svc = IfoodPortalCancellationAnalyticsService(db_session)
    data = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)

    assert data["occurrences_count"] == 4
    assert data["distinct_linked_affected_orders"] == 2  # o1 + o2; unresolved fora
    assert data["cancelled_value_total"] == Decimal("105.00")
    assert data["average_value_per_occurrence"] == Decimal("26.25")
    assert data["total_cancellations"] == 2
    assert data["partial_cancellations"] == 1
    assert data["unknown_type_cancellations"] == 1
    assert data["total_orders"] == 10
    assert data["cancellation_rate_percent"] == Decimal("20")  # 2/10
    assert data["exact_count"] == 2
    assert data["time_window_count"] == 1
    assert data["unresolved_count"] == 1
    assert data["linked_count"] == 3
    assert data["linked_percent"] == Decimal("75")
    assert data["contestable_count"] == 1
    assert data["non_contestable_count"] == 1
    assert data["contestability_unknown_count"] == 2
    assert data["contestable_percent"] == Decimal("50")
    assert data["due_soon_count"] == 1
    assert data["estimated_distinct_unresolved_keys"] == 1
    assert data["distinct_reasons_count"] == 3


@pytest.mark.asyncio
async def test_rate_denominator_zero_and_store_filter(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="can-rate0")
    store_b = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja B",
        slug="can-rate0-b",
        is_active=False,
        timezone="America/Sao_Paulo",
    )
    db_session.add(store_b)
    await db_session.commit()
    t0 = _day(11)
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="Z1",
        ordered_at=t0,
        match_method=Match.UNRESOLVED,
        value=Decimal("5"),
    )
    svc = IfoodPortalCancellationAnalyticsService(db_session)
    data = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=store.id)
    assert data["total_orders"] == 0
    assert data["cancellation_rate_percent"] is None
    assert data["distinct_linked_affected_orders"] == 0

    data_b = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=store_b.id)
    assert data_b["occurrences_count"] == 0

    with pytest.raises(HTTPException) as exc:
        await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=str(uuid.uuid4()))
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_reasons_matching_contest_entries(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="can-brk")
    t0 = _day(12)
    today = datetime.now(PROJECT_TZ).date()
    o = await _order(
        db_session, tenant_id=tenant.id, store_id=store.id, import_id=imp.id, short_id="R1", ordered_at=t0
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="R1",
        ordered_at=t0,
        order_id=o.id,
        order_uuid=o.ifood_order_uuid,
        reason="Atraso na preparacao",
        origin="Loja",
        value=Decimal("100"),
        is_contestable=True,
        contest_deadline=today - timedelta(days=1),
        contest_status="aberto",
        match_method=Match.EXACT,
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="R2",
        ordered_at=t0,
        reason="Atraso na preparacao",
        origin="Cliente",
        value=Decimal("50"),
        is_contestable=False,
        contest_deadline=today + timedelta(days=10),
        match_method=Match.TIME_WINDOW,
        time_diff=60,
        order_id=o.id,
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="R3",
        ordered_at=t0,
        reason="Outro motivo distinto",
        value=Decimal("10"),
        match_method=Match.UNRESOLVED,
        is_contestable=None,
    )

    svc = IfoodPortalCancellationAnalyticsService(db_session)
    reasons = await svc.reasons(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert reasons["has_data"] is True
    by_reason = {r["reason"]: r for r in reasons["items"]}
    assert by_reason["Atraso na preparacao"]["occurrences_count"] == 2
    assert by_reason["Atraso na preparacao"]["cancelled_value_total"] == Decimal("150")
    assert "Outro motivo distinto" in by_reason
    # nao mescla por similaridade aproximada
    assert len(reasons["items"]) == 2

    origins = await svc.origins(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert origins["available"] is True
    assert len(origins["items"]) == 2

    matching = await svc.matching(actor, ordered_from=None, ordered_to=None, store_id=None)
    methods = {g["match_method"]: g for g in matching["groups"]}
    assert methods[Match.EXACT]["occurrences_count"] == 1
    assert methods[Match.TIME_WINDOW]["occurrences_count"] == 1
    assert methods[Match.UNRESOLVED]["occurrences_count"] == 1
    assert matching["linked_count"] == 2
    assert matching["unresolved_count"] == 1

    contest = await svc.contestability(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert contest["contestable_count"] == 1
    assert contest["non_contestable_count"] == 1
    assert contest["unknown_count"] == 1
    assert contest["expired_count"] == 1
    assert contest["future_count"] == 1
    assert contest["due_soon_days"] == 3
    by_status = {r["contest_status"]: r for r in contest["by_contest_status"]}
    assert "aberto" in by_status
    assert "Não informado" in by_status
    assert by_status["aberto"]["occurrences_count"] == 1
    assert by_status["Não informado"]["occurrences_count"] == 2
    assert sum(r["occurrences_count"] for r in contest["by_contest_status"]) == 3
    IfoodPortalCancellationContestabilityResponse(**contest)

    stores = await svc.by_store(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert stores["items"][0]["store_id"] == store.id
    assert stores["items"][0]["occurrences_count"] == 3

    entries = await svc.list_entries(
        actor, ordered_from=None, ordered_to=None, store_id=None, limit=2, offset=0
    )
    assert entries["total"] == 3
    assert len(entries["entries"]) == 2
    first = entries["entries"][0]
    assert "storage" not in first
    assert "stack" not in str(first).lower()
    assert first["match_method_label"] in {"Exato", "Janela temporal", "Não resolvido"}
    assert len(first["cancellation_reason"]) <= 500
    # unresolved pode nao ter uuid
    page2 = await svc.list_entries(
        actor, ordered_from=None, ordered_to=None, store_id=None, limit=50, offset=0
    )
    unresolved_rows = [e for e in page2["entries"] if e["match_method"] == Match.UNRESOLVED]
    assert unresolved_rows and unresolved_rows[0]["ifood_order_uuid"] is None


@pytest.mark.asyncio
async def test_trend_no_fake_series_and_period_filter(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="can-trend")
    t1 = _day(1)
    t2 = _day(5)
    o = await _order(
        db_session, tenant_id=tenant.id, store_id=store.id, import_id=imp.id, short_id="T1", ordered_at=t1
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="T1",
        ordered_at=t1,
        order_id=o.id,
        value=Decimal("10"),
    )
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="T2",
        ordered_at=t2,
        match_method=Match.UNRESOLVED,
        value=Decimal("20"),
    )
    svc = IfoodPortalCancellationAnalyticsService(db_session)
    trend = await svc.trend(actor, ordered_from=None, ordered_to=None, store_id=None)
    assert len(trend["points"]) == 2  # so dias com ocorrencias
    filtered = await svc.summary(
        actor,
        ordered_from=datetime(2026, 7, 1, tzinfo=UTC),
        ordered_to=datetime(2026, 7, 2, 23, 59, tzinfo=UTC),
        store_id=None,
    )
    assert filtered["occurrences_count"] == 1


@pytest.mark.asyncio
async def test_tenant_isolation(db_session: AsyncSession) -> None:
    t1, a1, s1, i1 = await _seed(db_session, slug="can-t1")
    t2, a2, s2, i2 = await _seed(db_session, slug="can-t2")
    t0 = _day(20)
    await _cancel(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        short_id="ISO",
        ordered_at=t0,
        value=Decimal("99"),
        match_method=Match.UNRESOLVED,
    )
    svc = IfoodPortalCancellationAnalyticsService(db_session)
    d2 = await svc.summary(a2, ordered_from=None, ordered_to=None, store_id=None)
    assert d2["occurrences_count"] == 0
    d1 = await svc.summary(a1, ordered_from=None, ordered_to=None, store_id=None)
    assert d1["occurrences_count"] == 1
    # store de outro tenant
    with pytest.raises(HTTPException) as exc:
        await svc.summary(a1, ordered_from=None, ordered_to=None, store_id=s2.id)
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_contestability_null_contest_status_normalized(db_session: AsyncSession) -> None:
    """NULL em contest_status vira 'Não informado'; response valida sem 500."""
    t1, a1, s1, i1 = await _seed(db_session, slug="can-cst-null")
    t2, a2, s2, i2 = await _seed(db_session, slug="can-cst-other")
    t0 = _day(22)

    await _cancel(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        short_id="N1",
        ordered_at=t0,
        value=Decimal("40"),
        contest_status="aprovado",
        match_method=Match.UNRESOLVED,
    )
    await _cancel(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        short_id="N2",
        ordered_at=t0,
        value=Decimal("25"),
        contest_status=None,
        match_method=Match.UNRESOLVED,
    )
    await _cancel(
        db_session,
        tenant_id=t1.id,
        store_id=s1.id,
        import_id=i1.id,
        short_id="N3",
        ordered_at=t0,
        value=Decimal("15"),
        contest_status=None,
        match_method=Match.UNRESOLVED,
    )
    # outro tenant — não deve vazar
    await _cancel(
        db_session,
        tenant_id=t2.id,
        store_id=s2.id,
        import_id=i2.id,
        short_id="X1",
        ordered_at=t0,
        value=Decimal("999"),
        contest_status=None,
        match_method=Match.UNRESOLVED,
    )

    svc = IfoodPortalCancellationAnalyticsService(db_session)
    contest = await svc.contestability(a1, ordered_from=None, ordered_to=None, store_id=None)

    by_status = {r["contest_status"]: r for r in contest["by_contest_status"]}
    assert set(by_status) == {"aprovado", "Não informado"}
    assert by_status["aprovado"]["occurrences_count"] == 1
    assert by_status["aprovado"]["cancelled_value_total"] == Decimal("40")
    assert by_status["Não informado"]["occurrences_count"] == 2
    assert by_status["Não informado"]["cancelled_value_total"] == Decimal("40")
    assert sum(r["occurrences_count"] for r in contest["by_contest_status"]) == 3
    assert all(r["contest_status"] is not None for r in contest["by_contest_status"])
    assert all(isinstance(r["contest_status"], str) for r in contest["by_contest_status"])

    # mesmo contrato do endpoint: validação Pydantic não deve falhar (evita 500)
    parsed = IfoodPortalCancellationContestabilityResponse(**contest)
    assert parsed.has_data is True
    assert sum(int(r["occurrences_count"]) for r in parsed.by_contest_status) == 3

    other = await svc.contestability(a2, ordered_from=None, ordered_to=None, store_id=None)
    other_by = {r["contest_status"]: r for r in other["by_contest_status"]}
    assert other_by["Não informado"]["occurrences_count"] == 1
    assert other_by["Não informado"]["cancelled_value_total"] == Decimal("999")
    assert sum(r["occurrences_count"] for r in other["by_contest_status"]) == 1
    IfoodPortalCancellationContestabilityResponse(**other)


@pytest.mark.asyncio
async def test_no_net_loss_or_reimbursement_inference(db_session: AsyncSession) -> None:
    tenant, actor, store, imp = await _seed(db_session, slug="can-safe")
    t0 = _day(21)
    await _cancel(
        db_session,
        tenant_id=tenant.id,
        store_id=store.id,
        import_id=imp.id,
        short_id="SAFE",
        ordered_at=t0,
        is_contestable=True,
        contest_status="aprovado",
        value=Decimal("80"),
        match_method=Match.UNRESOLVED,
    )
    svc = IfoodPortalCancellationAnalyticsService(db_session)
    data = await svc.summary(actor, ordered_from=None, ordered_to=None, store_id=None)
    blob = str(data).lower()
    assert "net_loss" not in blob
    assert "perda_liquida" not in blob
    assert "reimbursed" not in blob
    assert "ressarcido" not in blob
    assert data["cancelled_value_total"] == Decimal("80")
