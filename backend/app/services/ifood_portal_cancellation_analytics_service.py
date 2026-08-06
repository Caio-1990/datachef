"""Service analítico de cancelamentos iFood Portal (Story 6.2)."""

from __future__ import annotations

from datetime import date, datetime, time
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_cancellation import (
    IfoodPortalCancellationMatchMethod as Match,
    IfoodPortalCancellationType as CType,
)
from app.models.user import User
from app.repositories.ifood_portal_cancellation_analytics_repository import (
    IfoodPortalCancellationAnalyticsRepository,
)
from app.repositories.store_repository import StoreRepository
from app.services.ifood_portal_cancellation_formulas import (
    CONTEST_DUE_SOON_DAYS,
    DISCLAIMER_PT,
    MATCH_LABELS_PT,
    PROJECT_TZ,
    average_value,
    cancellation_rate,
    contest_deadline_bucket,
    contestable_rate,
    percent_of,
)


def parse_ordered_bound(raw: str | None, *, end_of_day: bool = False) -> datetime | None:
    """Aceita YYYY-MM-DD; interpreta no timezone America/Sao_Paulo."""
    if raw is None or not str(raw).strip():
        return None
    text = str(raw).strip()[:10]
    try:
        d = date.fromisoformat(text)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="ordered_from/ordered_to invalido. Use YYYY-MM-DD.",
        ) from exc
    clock = time(23, 59, 59, 999999) if end_of_day else time(0, 0, 0)
    return datetime.combine(d, clock, tzinfo=PROJECT_TZ)


class IfoodPortalCancellationAnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IfoodPortalCancellationAnalyticsRepository(session)
        self.stores = StoreRepository(session)

    async def _resolve_store_ids(
        self, actor: User, store_id: str | None
    ) -> list[str] | None:
        tid = actor.tenant_id
        if store_id:
            store = await self.stores.get_by_id_and_tenant(store_id, tid)
            if store is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Loja nao encontrada.",
                )
            return [store.id]
        rows = await self.stores.list_by_tenant(tid, is_active=None)
        return [r.id for r in rows]

    def _filters(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        return {
            "tenant_id": actor.tenant_id,
            "ordered_from": ordered_from,
            "ordered_to": ordered_to,
            "store_ids": store_ids,
            "cancellation_type": cancellation_type,
            "match_method": match_method,
            "is_contestable": is_contestable,
            "contest_status": contest_status,
            "reason": reason,
            "origin": origin,
        }

    async def summary(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        occ = await self.repository.count_occurrences(**filters)
        value = await self.repository.sum_cancelled_value(**filters)
        linked_orders = await self.repository.distinct_linked_orders(**filters)
        unresolved_keys = await self.repository.estimated_unresolved_keys(**filters)
        total_orders = await self.repository.count_total_orders(**filters)
        types = await self.repository.type_counts(**filters)
        matches = await self.repository.match_counts(**filters)
        contest = await self.repository.contestability_counts(**filters)
        today = datetime.now(PROJECT_TZ).date()
        deadlines = await self.repository.deadline_bucket_counts(
            today=today, due_soon_days=CONTEST_DUE_SOON_DAYS, **filters
        )

        exact = matches.get(Match.EXACT, 0)
        tw = matches.get(Match.TIME_WINDOW, 0)
        unresolved = matches.get(Match.UNRESOLVED, 0)
        linked = exact + tw
        known_contest = contest["contestable"] + contest["non_contestable"]

        return {
            "has_data": occ > 0,
            "period_dimension": "ordered_at",
            "ordered_from": ordered_from,
            "ordered_to": ordered_to,
            "store_id": store_id,
            "disclaimer": DISCLAIMER_PT,
            "occurrences_count": occ,
            "distinct_linked_affected_orders": linked_orders,
            "estimated_distinct_unresolved_keys": unresolved_keys,
            "cancelled_value_total": value,
            "average_value_per_occurrence": average_value(total=value, occurrences=occ),
            "total_cancellations": types.get(CType.TOTAL, 0),
            "partial_cancellations": types.get(CType.PARTIAL, 0),
            "unknown_type_cancellations": sum(
                c for t, c in types.items() if t not in {CType.TOTAL, CType.PARTIAL}
            ),
            "total_orders": total_orders,
            "cancellation_rate_percent": cancellation_rate(
                distinct_linked_affected_orders=linked_orders,
                total_orders=total_orders,
            ),
            "exact_count": exact,
            "time_window_count": tw,
            "unresolved_count": unresolved,
            "linked_count": linked,
            "linked_percent": percent_of(linked, occ),
            "contestable_count": contest["contestable"],
            "non_contestable_count": contest["non_contestable"],
            "contestability_unknown_count": contest["unknown"],
            "contestable_percent": contestable_rate(
                contestable_count=contest["contestable"],
                known_contestability_count=known_contest,
            ),
            "due_soon_count": deadlines["due_soon"],
            "expired_count": deadlines["expired"],
            "distinct_reasons_count": await self.repository.distinct_reasons_count(**filters),
            "stores_with_cancellations": await self.repository.stores_with_cancellations(
                **filters
            ),
        }

    async def trend(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        rows = await self.repository.trend_daily(**filters)
        orders_by_day = await self.repository.orders_trend_daily(**filters)
        points = []
        for row in rows:
            day = row["period_start"]
            if isinstance(day, datetime):
                day = day.date()
            total_orders = orders_by_day.get(day, 0)
            points.append(
                {
                    "period_start": day,
                    "period_label": day.isoformat(),
                    "occurrences_count": row["occurrences_count"],
                    "distinct_linked_affected_orders": row["distinct_linked_affected_orders"],
                    "cancelled_value_total": row["cancelled_value_total"],
                    "total_orders": total_orders,
                    "cancellation_rate_percent": cancellation_rate(
                        distinct_linked_affected_orders=row[
                            "distinct_linked_affected_orders"
                        ],
                        total_orders=total_orders,
                    ),
                    "total_cancellations": row["total_cancellations"],
                    "partial_cancellations": row["partial_cancellations"],
                    "contestable_count": row["contestable_count"],
                    "unresolved_count": row["unresolved_count"],
                }
            )
        return {
            "has_data": len(points) > 0,
            "granularity": "day",
            "points": points,
            "disclaimer": DISCLAIMER_PT,
        }

    async def reasons(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        rows = await self.repository.reasons_breakdown(**filters)
        total_occ = sum(r["occurrences_count"] for r in rows)
        total_val = sum((r["cancelled_value_total"] for r in rows), Decimal("0"))
        items = [
            {
                **r,
                "percent_of_occurrences": percent_of(r["occurrences_count"], total_occ),
                "percent_of_value": percent_of(r["cancelled_value_total"], total_val),
            }
            for r in rows
        ]
        return {
            "has_data": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def origins(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        rows = await self.repository.origins_breakdown(**filters)
        total_occ = sum(r["occurrences_count"] for r in rows)
        items = [
            {
                **r,
                "percent_of_occurrences": percent_of(r["occurrences_count"], total_occ),
            }
            for r in rows
        ]
        return {
            "has_data": len(items) > 0,
            "available": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def matching(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        counts = await self.repository.match_counts(**filters)
        values = await self.repository.match_value_sums(**filters)
        distinct = await self.repository.distinct_orders_by_match(**filters)
        total = sum(counts.values())
        groups = []
        for method in (Match.EXACT, Match.TIME_WINDOW, Match.UNRESOLVED):
            cnt = counts.get(method, 0)
            groups.append(
                {
                    "match_method": method,
                    "label": MATCH_LABELS_PT.get(method, method),
                    "occurrences_count": cnt,
                    "percent_of_occurrences": percent_of(cnt, total),
                    "cancelled_value_total": values.get(method, Decimal("0")),
                    "distinct_linked_affected_orders": distinct.get(method, 0)
                    if method != Match.UNRESOLVED
                    else 0,
                }
            )
        linked = counts.get(Match.EXACT, 0) + counts.get(Match.TIME_WINDOW, 0)
        return {
            "has_data": total > 0,
            "groups": groups,
            "linked_count": linked,
            "unresolved_count": counts.get(Match.UNRESOLVED, 0),
            "disclaimer": DISCLAIMER_PT,
        }

    async def contestability(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        counts = await self.repository.contestability_counts(**filters)
        values = await self.repository.contestability_values(**filters)
        today = datetime.now(PROJECT_TZ).date()
        deadlines = await self.repository.deadline_bucket_counts(
            today=today, due_soon_days=CONTEST_DUE_SOON_DAYS, **filters
        )
        status_rows = await self.repository.contest_status_breakdown(**filters)
        total = counts["contestable"] + counts["non_contestable"] + counts["unknown"]
        return {
            "has_data": total > 0,
            "contestable_count": counts["contestable"],
            "non_contestable_count": counts["non_contestable"],
            "unknown_count": counts["unknown"],
            "contestable_value": values["contestable"],
            "non_contestable_value": values["non_contestable"],
            "unknown_value": values["unknown"],
            "due_soon_count": deadlines["due_soon"],
            "expired_count": deadlines["expired"],
            "future_count": deadlines["future"],
            "no_deadline_count": deadlines["no_deadline"],
            "due_soon_days": CONTEST_DUE_SOON_DAYS,
            "by_contest_status": status_rows,
            "disclaimer": DISCLAIMER_PT,
        }

    async def by_store(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        rows = await self.repository.by_store(**filters)
        orders_map = await self.repository.orders_count_by_store(**filters)
        items = []
        for row in rows:
            total_orders = orders_map.get(row["store_id"], 0)
            items.append(
                {
                    **row,
                    "total_orders": total_orders,
                    "cancellation_rate_percent": cancellation_rate(
                        distinct_linked_affected_orders=row[
                            "distinct_linked_affected_orders"
                        ],
                        total_orders=total_orders,
                    ),
                    "average_value": average_value(
                        total=row["cancelled_value_total"],
                        occurrences=row["occurrences_count"],
                    ),
                }
            )
        return {
            "has_data": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def list_entries(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_id: str | None,
        cancellation_type: str | None = None,
        match_method: str | None = None,
        is_contestable: bool | None = None,
        contest_status: str | None = None,
        reason: str | None = None,
        origin: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            ordered_from=ordered_from,
            ordered_to=ordered_to,
            store_ids=store_ids,
            cancellation_type=cancellation_type,
            match_method=match_method,
            is_contestable=is_contestable,
            contest_status=contest_status,
            reason=reason,
            origin=origin,
        )
        rows, total = await self.repository.list_entries(
            limit=limit, offset=offset, **filters
        )
        today = datetime.now(PROJECT_TZ).date()
        entries = []
        for row in rows:
            method = row["match_method"]
            entries.append(
                {
                    **row,
                    "match_method_label": MATCH_LABELS_PT.get(method, method),
                    "contest_deadline_bucket": contest_deadline_bucket(
                        row["contest_deadline"], today=today
                    ),
                }
            )
        return {
            "entries": entries,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_data": total > 0,
            "disclaimer": DISCLAIMER_PT,
        }
