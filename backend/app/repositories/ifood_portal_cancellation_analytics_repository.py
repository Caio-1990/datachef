"""Agregações SQL — cancelamentos iFood Portal (Story 6.2). Dimensão: ordered_at."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_cancellation import (
    IfoodPortalCancellationMatchMethod,
    IfoodPortalCancellationORM,
)
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.services.ifood_portal_cancellation_formulas import LINKED_MATCH_METHODS


class IfoodPortalCancellationAnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _cancel_clauses(
        self,
        *,
        tenant_id: str,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> list[Any]:
        C = IfoodPortalCancellationORM
        clauses: list[Any] = [C.tenant_id == tenant_id]
        if ordered_from is not None:
            clauses.append(C.ordered_at >= ordered_from)
        if ordered_to is not None:
            clauses.append(C.ordered_at <= ordered_to)
        if store_ids is not None:
            if len(store_ids) == 0:
                clauses.append(C.store_id == "__none__")
            else:
                clauses.append(C.store_id.in_(store_ids))
        if cancellation_type:
            clauses.append(C.cancellation_type == cancellation_type)
        if match_method:
            clauses.append(C.match_method == match_method)
        if is_contestable is not None:
            clauses.append(C.is_contestable.is_(is_contestable))
        if contest_status:
            clauses.append(C.contest_status == contest_status)
        if reason:
            clauses.append(C.cancellation_reason == reason)
        if origin:
            clauses.append(C.cancellation_origin == origin)
        return clauses

    def _order_clauses(
        self,
        *,
        tenant_id: str,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
    ) -> list[Any]:
        O = IfoodPortalOrderORM
        clauses: list[Any] = [O.tenant_id == tenant_id]
        if ordered_from is not None:
            clauses.append(O.ordered_at >= ordered_from)
        if ordered_to is not None:
            clauses.append(O.ordered_at <= ordered_to)
        if store_ids is not None:
            if len(store_ids) == 0:
                clauses.append(O.store_id == "__none__")
            else:
                clauses.append(O.store_id.in_(store_ids))
        return clauses

    async def count_occurrences(self, **filters: Any) -> int:
        clauses = self._cancel_clauses(**filters)
        stmt = select(func.count()).select_from(IfoodPortalCancellationORM).where(and_(*clauses))
        return int((await self.session.execute(stmt)).scalar_one())

    async def sum_cancelled_value(self, **filters: Any) -> Decimal:
        clauses = self._cancel_clauses(**filters)
        stmt = select(
            func.coalesce(func.sum(IfoodPortalCancellationORM.cancellation_value_with_delivery), 0)
        ).where(and_(*clauses))
        return Decimal(str((await self.session.execute(stmt)).scalar_one()))

    async def distinct_linked_orders(self, **filters: Any) -> int:
        clauses = self._cancel_clauses(**filters)
        clauses.append(IfoodPortalCancellationORM.ifood_portal_order_id.is_not(None))
        clauses.append(
            IfoodPortalCancellationORM.match_method.in_(list(LINKED_MATCH_METHODS))
        )
        stmt = select(
            func.count(func.distinct(IfoodPortalCancellationORM.ifood_portal_order_id))
        ).where(and_(*clauses))
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def estimated_unresolved_keys(self, **filters: Any) -> int:
        """Chaves técnicas distintas store_id+short_id+ordered_at (somente unresolved)."""
        clauses = self._cancel_clauses(**filters)
        clauses.append(
            IfoodPortalCancellationORM.match_method
            == IfoodPortalCancellationMatchMethod.UNRESOLVED
        )
        subq = (
            select(
                IfoodPortalCancellationORM.store_id,
                IfoodPortalCancellationORM.ifood_order_short_id,
                IfoodPortalCancellationORM.ordered_at,
            )
            .where(and_(*clauses))
            .group_by(
                IfoodPortalCancellationORM.store_id,
                IfoodPortalCancellationORM.ifood_order_short_id,
                IfoodPortalCancellationORM.ordered_at,
            )
            .subquery()
        )
        cnt = select(func.count()).select_from(subq)
        return int((await self.session.execute(cnt)).scalar_one() or 0)

    async def distinct_orders_by_match(self, **filters: Any) -> dict[str, int]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        stmt = (
            select(C.match_method, func.count(func.distinct(C.ifood_portal_order_id)))
            .where(and_(*clauses))
            .group_by(C.match_method)
        )
        return {str(m): int(c or 0) for m, c in (await self.session.execute(stmt)).all()}

    async def count_total_orders(self, **filters: Any) -> int:
        # reuse cancel filter names but map to orders
        order_filters = {
            "tenant_id": filters["tenant_id"],
            "ordered_from": filters.get("ordered_from"),
            "ordered_to": filters.get("ordered_to"),
            "store_ids": filters.get("store_ids"),
        }
        clauses = self._order_clauses(**order_filters)
        stmt = select(func.count(func.distinct(IfoodPortalOrderORM.id))).where(and_(*clauses))
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def type_counts(self, **filters: Any) -> dict[str, int]:
        clauses = self._cancel_clauses(**filters)
        stmt = (
            select(IfoodPortalCancellationORM.cancellation_type, func.count())
            .where(and_(*clauses))
            .group_by(IfoodPortalCancellationORM.cancellation_type)
        )
        return {str(t): int(c) for t, c in (await self.session.execute(stmt)).all()}

    async def match_counts(self, **filters: Any) -> dict[str, int]:
        clauses = self._cancel_clauses(**filters)
        stmt = (
            select(IfoodPortalCancellationORM.match_method, func.count())
            .where(and_(*clauses))
            .group_by(IfoodPortalCancellationORM.match_method)
        )
        return {str(m): int(c) for m, c in (await self.session.execute(stmt)).all()}

    async def match_value_sums(self, **filters: Any) -> dict[str, Decimal]:
        clauses = self._cancel_clauses(**filters)
        stmt = (
            select(
                IfoodPortalCancellationORM.match_method,
                func.coalesce(
                    func.sum(IfoodPortalCancellationORM.cancellation_value_with_delivery), 0
                ),
            )
            .where(and_(*clauses))
            .group_by(IfoodPortalCancellationORM.match_method)
        )
        return {str(m): Decimal(str(v)) for m, v in (await self.session.execute(stmt)).all()}

    async def contestability_counts(self, **filters: Any) -> dict[str, int]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        stmt = select(
            func.sum(case((C.is_contestable.is_(True), 1), else_=0)),
            func.sum(case((C.is_contestable.is_(False), 1), else_=0)),
            func.sum(case((C.is_contestable.is_(None), 1), else_=0)),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "contestable": int(row[0] or 0),
            "non_contestable": int(row[1] or 0),
            "unknown": int(row[2] or 0),
        }

    async def contestability_values(self, **filters: Any) -> dict[str, Decimal]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        amt = C.cancellation_value_with_delivery
        stmt = select(
            func.coalesce(func.sum(case((C.is_contestable.is_(True), amt), else_=0)), 0),
            func.coalesce(func.sum(case((C.is_contestable.is_(False), amt), else_=0)), 0),
            func.coalesce(func.sum(case((C.is_contestable.is_(None), amt), else_=0)), 0),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "contestable": Decimal(str(row[0])),
            "non_contestable": Decimal(str(row[1])),
            "unknown": Decimal(str(row[2])),
        }

    async def deadline_bucket_counts(
        self, *, today: date, due_soon_days: int, **filters: Any
    ) -> dict[str, int]:
        from datetime import timedelta

        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        soon = today + timedelta(days=due_soon_days)
        stmt = select(
            func.sum(case((C.contest_deadline.is_(None), 1), else_=0)),
            func.sum(case((and_(C.contest_deadline.is_not(None), C.contest_deadline < today), 1), else_=0)),
            func.sum(
                case(
                    (
                        and_(
                            C.contest_deadline.is_not(None),
                            C.contest_deadline >= today,
                            C.contest_deadline <= soon,
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            func.sum(case((and_(C.contest_deadline.is_not(None), C.contest_deadline > soon), 1), else_=0)),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "no_deadline": int(row[0] or 0),
            "expired": int(row[1] or 0),
            "due_soon": int(row[2] or 0),
            "future": int(row[3] or 0),
        }

    async def distinct_reasons_count(self, **filters: Any) -> int:
        clauses = self._cancel_clauses(**filters)
        stmt = select(
            func.count(func.distinct(IfoodPortalCancellationORM.cancellation_reason))
        ).where(and_(*clauses))
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def stores_with_cancellations(self, **filters: Any) -> int:
        clauses = self._cancel_clauses(**filters)
        stmt = select(func.count(func.distinct(IfoodPortalCancellationORM.store_id))).where(
            and_(*clauses)
        )
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def reasons_breakdown(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        stmt = (
            select(
                C.cancellation_reason,
                func.count(),
                func.count(func.distinct(C.ifood_portal_order_id)),
                func.coalesce(func.sum(C.cancellation_value_with_delivery), 0),
                func.sum(case((C.is_total_cancellation.is_(True), 1), else_=0)),
                func.sum(case((C.is_partial_cancellation.is_(True), 1), else_=0)),
                func.sum(case((C.is_contestable.is_(True), 1), else_=0)),
                func.sum(
                    case(
                        (C.match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED, 1),
                        else_=0,
                    )
                ),
            )
            .where(and_(*clauses))
            .group_by(C.cancellation_reason)
            .order_by(func.count().desc())
            .limit(100)
        )
        return [
            {
                "reason": reason,
                "occurrences_count": int(cnt),
                "distinct_linked_affected_orders": int(orders or 0),
                "cancelled_value_total": Decimal(str(val)),
                "total_cancellations": int(tot or 0),
                "partial_cancellations": int(part or 0),
                "contestable_count": int(cont or 0),
                "unresolved_count": int(unr or 0),
            }
            for reason, cnt, orders, val, tot, part, cont, unr in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def origins_breakdown(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        clauses.append(C.cancellation_origin.is_not(None))
        clauses.append(C.cancellation_origin != "")
        stmt = (
            select(
                C.cancellation_origin,
                func.count(),
                func.count(func.distinct(C.ifood_portal_order_id)),
                func.coalesce(func.sum(C.cancellation_value_with_delivery), 0),
                func.sum(case((C.is_contestable.is_(True), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(C.cancellation_origin)
            .order_by(func.count().desc())
            .limit(50)
        )
        return [
            {
                "origin": origin,
                "occurrences_count": int(cnt),
                "distinct_linked_affected_orders": int(orders or 0),
                "cancelled_value_total": Decimal(str(val)),
                "contestable_count": int(cont or 0),
            }
            for origin, cnt, orders, val, cont in (await self.session.execute(stmt)).all()
        ]

    async def by_store(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        stmt = (
            select(
                C.store_id,
                StoreORM.name,
                StoreORM.is_active,
                func.count(),
                func.count(func.distinct(C.ifood_portal_order_id)),
                func.coalesce(func.sum(C.cancellation_value_with_delivery), 0),
                func.sum(case((C.is_contestable.is_(True), 1), else_=0)),
                func.sum(
                    case(
                        (C.match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED, 1),
                        else_=0,
                    )
                ),
            )
            .outerjoin(
                StoreORM,
                and_(StoreORM.id == C.store_id, StoreORM.tenant_id == C.tenant_id),
            )
            .where(and_(*clauses))
            .group_by(C.store_id, StoreORM.name, StoreORM.is_active)
            .order_by(func.count().desc())
        )
        return [
            {
                "store_id": sid,
                "store_name": name,
                "store_is_active": active,
                "occurrences_count": int(cnt),
                "distinct_linked_affected_orders": int(orders or 0),
                "cancelled_value_total": Decimal(str(val)),
                "contestable_count": int(cont or 0),
                "unresolved_count": int(unr or 0),
            }
            for sid, name, active, cnt, orders, val, cont, unr in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def orders_count_by_store(self, **filters: Any) -> dict[str, int]:
        order_filters = {
            "tenant_id": filters["tenant_id"],
            "ordered_from": filters.get("ordered_from"),
            "ordered_to": filters.get("ordered_to"),
            "store_ids": filters.get("store_ids"),
        }
        clauses = self._order_clauses(**order_filters)
        stmt = (
            select(IfoodPortalOrderORM.store_id, func.count(func.distinct(IfoodPortalOrderORM.id)))
            .where(and_(*clauses))
            .group_by(IfoodPortalOrderORM.store_id)
        )
        return {str(sid): int(cnt) for sid, cnt in (await self.session.execute(stmt)).all()}

    async def trend_daily(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        # func.date é portável (SQLite/PostgreSQL); cast(Date) quebra no SQLite em testes.
        day_col = func.date(C.ordered_at)
        stmt = (
            select(
                day_col,
                func.count(),
                func.count(func.distinct(C.ifood_portal_order_id)),
                func.coalesce(func.sum(C.cancellation_value_with_delivery), 0),
                func.sum(case((C.is_total_cancellation.is_(True), 1), else_=0)),
                func.sum(case((C.is_partial_cancellation.is_(True), 1), else_=0)),
                func.sum(case((C.is_contestable.is_(True), 1), else_=0)),
                func.sum(
                    case(
                        (C.match_method == IfoodPortalCancellationMatchMethod.UNRESOLVED, 1),
                        else_=0,
                    )
                ),
            )
            .where(and_(*clauses))
            .group_by(day_col)
            .order_by(day_col.asc())
        )
        out: list[dict[str, Any]] = []
        for day, cnt, orders, val, tot, part, cont, unr in (
            await self.session.execute(stmt)
        ).all():
            if isinstance(day, str):
                day = date.fromisoformat(day[:10])
            elif isinstance(day, datetime):
                day = day.date()
            out.append(
                {
                    "period_start": day,
                    "occurrences_count": int(cnt),
                    "distinct_linked_affected_orders": int(orders or 0),
                    "cancelled_value_total": Decimal(str(val)),
                    "total_cancellations": int(tot or 0),
                    "partial_cancellations": int(part or 0),
                    "contestable_count": int(cont or 0),
                    "unresolved_count": int(unr or 0),
                }
            )
        return out

    async def orders_trend_daily(self, **filters: Any) -> dict[date, int]:
        order_filters = {
            "tenant_id": filters["tenant_id"],
            "ordered_from": filters.get("ordered_from"),
            "ordered_to": filters.get("ordered_to"),
            "store_ids": filters.get("store_ids"),
        }
        clauses = self._order_clauses(**order_filters)
        day_col = func.date(IfoodPortalOrderORM.ordered_at)
        stmt = (
            select(day_col, func.count(func.distinct(IfoodPortalOrderORM.id)))
            .where(and_(*clauses))
            .group_by(day_col)
        )
        result: dict[date, int] = {}
        for d, c in (await self.session.execute(stmt)).all():
            if isinstance(d, str):
                d = date.fromisoformat(d[:10])
            elif isinstance(d, datetime):
                d = d.date()
            result[d] = int(c)
        return result

    async def contest_status_breakdown(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        # NULL não pode chegar ao response (Pydantic/FE); categoria explícita para gráfico.
        status_label = func.coalesce(C.contest_status, "Não informado")
        stmt = (
            select(
                status_label,
                func.count(),
                func.coalesce(func.sum(C.cancellation_value_with_delivery), 0),
            )
            .where(and_(*clauses))
            .group_by(status_label)
        )
        return [
            {
                "contest_status": status,
                "occurrences_count": int(cnt),
                "cancelled_value_total": Decimal(str(val)),
            }
            for status, cnt, val in (await self.session.execute(stmt)).all()
        ]

    async def list_entries(
        self, *, limit: int, offset: int, **filters: Any
    ) -> tuple[list[dict[str, Any]], int]:
        clauses = self._cancel_clauses(**filters)
        C = IfoodPortalCancellationORM
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(C).where(and_(*clauses))
                )
            ).scalar_one()
        )
        stmt = (
            select(C, StoreORM.name)
            .outerjoin(
                StoreORM,
                and_(StoreORM.id == C.store_id, StoreORM.tenant_id == C.tenant_id),
            )
            .where(and_(*clauses))
            .order_by(C.ordered_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items: list[dict[str, Any]] = []
        for row, store_name in (await self.session.execute(stmt)).all():
            items.append(
                {
                    "id": row.id,
                    "ordered_at": row.ordered_at,
                    "cancelled_at": row.cancelled_at,
                    "store_id": row.store_id,
                    "store_name": store_name,
                    "ifood_order_short_id": row.ifood_order_short_id,
                    "ifood_order_uuid": row.ifood_order_uuid,
                    "cancellation_type": row.cancellation_type,
                    "order_status": row.order_status,
                    "cancellation_reason": row.cancellation_reason[:500],
                    "cancellation_origin": row.cancellation_origin,
                    "cancelled_value": row.cancellation_value_with_delivery,
                    "match_method": row.match_method,
                    "match_time_difference_seconds": row.match_time_difference_seconds,
                    "is_contestable": row.is_contestable,
                    "contest_deadline": row.contest_deadline,
                    "contest_status": row.contest_status,
                    "import_id": row.import_id,
                }
            )
        return items, total
