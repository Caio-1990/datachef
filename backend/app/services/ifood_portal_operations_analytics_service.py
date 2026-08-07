"""Service analítico de operação iFood Portal (Story 4.2)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.ifood_portal_operations_analytics_repository import (
    IfoodPortalOperationsAnalyticsRepository,
)
from app.repositories.store_repository import StoreRepository
from app.services.ifood_portal_cancellation_analytics_service import parse_ordered_bound
from app.services.ifood_portal_operations_formulas import (
    DEFAULT_STORE_TZ,
    DISCLAIMER_PT,
    NOT_INFORMED_LABEL,
    TOTAL_CYCLE_TIME_PERSISTED,
    WAIT_TIME_PERSISTED,
    WEEKDAY_LABELS_PT,
    coverage_meta,
    delay_rate,
    operational_cancellation_rate,
    percent_of,
    resolve_trend_granularity,
    ticket_medio,
)


class IfoodPortalOperationsAnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IfoodPortalOperationsAnalyticsRepository(session)
        self.stores = StoreRepository(session)

    async def _resolve_store_ids(
        self, actor: User, store_id: str | None
    ) -> tuple[list[str] | None, str]:
        """Retorna store_ids e timezone efetivo para agregacoes horarias."""
        tid = actor.tenant_id
        if store_id:
            store = await self.stores.get_by_id_and_tenant(store_id, tid)
            if store is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Loja nao encontrada.",
                )
            tz = store.timezone or DEFAULT_STORE_TZ
            return [store.id], tz
        rows = await self.stores.list_by_tenant(tid, is_active=None)
        return [r.id for r in rows], DEFAULT_STORE_TZ

    def _filters(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
        status: str | None = None,
        sales_channel: str | None = None,
        delivery_type: str | None = None,
        logistics_product: str | None = None,
        payment_method: str | None = None,
        is_promoted: bool | None = None,
        is_cancelled: bool | None = None,
    ) -> dict[str, Any]:
        return {
            "tenant_id": actor.tenant_id,
            "ordered_from": ordered_from,
            "ordered_to": ordered_to,
            "store_ids": store_ids,
            "status": status,
            "sales_channel": sales_channel,
            "delivery_type": delivery_type,
            "logistics_product": logistics_product,
            "payment_method": payment_method,
            "is_promoted": is_promoted,
            "is_cancelled": is_cancelled,
        }

    async def summary(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        raw = await self.repository.summary_counts(**filters)
        total = raw["total_orders"]
        ticket_n = raw["ticket_orders_count"]
        delay_known = raw["delay_known_orders"]
        return {
            "has_data": total > 0,
            "period_dimension": "ordered_at",
            "ordered_from": params.get("ordered_from"),
            "ordered_to": params.get("ordered_to"),
            "store_id": params.get("store_id"),
            "disclaimer": DISCLAIMER_PT,
            "total_orders": total,
            "items_value_total": raw["items_value_total"],
            "customer_paid_total": raw["customer_paid_total"],
            "ticket_medio": ticket_medio(
                sum_customer_paid=raw["customer_paid_total"],
                orders_with_paid=ticket_n,
            ),
            "ticket_orders_count": ticket_n,
            "ticket_coverage": coverage_meta(available_count=ticket_n, total_count=total),
            "completed_orders": raw["completed_orders"],
            "cancelled_orders": raw["cancelled_orders"],
            "cancellation_rate_percent": operational_cancellation_rate(
                cancelled_orders=raw["cancelled_orders"],
                total_orders=total,
            ),
            "promoted_orders": raw["promoted_orders"],
            "store_promotion_total": raw["store_promotion_total"],
            "ifood_promotion_total": raw["ifood_promotion_total"],
            "delivery_orders": raw["delivery_orders"],
            "pickup_orders": raw["pickup_orders"],
            "own_delivery_orders": raw["own_delivery_orders"],
            "ifood_logistics_orders": raw["ifood_logistics_orders"],
            "avg_prep_time_seconds": raw["avg_prep_time_seconds"],
            "prep_time_coverage": coverage_meta(
                available_count=raw["prep_available"], total_count=total
            ),
            "avg_wait_time_seconds": None,
            "wait_time_coverage": coverage_meta(available_count=0, total_count=total),
            "wait_time_available": WAIT_TIME_PERSISTED,
            "avg_total_time_seconds": None,
            "total_time_coverage": coverage_meta(available_count=0, total_count=total),
            "total_time_available": TOTAL_CYCLE_TIME_PERSISTED,
            "avg_actual_delivery_seconds": raw["avg_actual_delivery_seconds"],
            "actual_delivery_coverage": coverage_meta(
                available_count=raw["delivery_time_available"], total_count=total
            ),
            "delayed_orders": raw["delayed_orders"],
            "delay_known_orders": delay_known,
            "delay_unknown_orders": max(0, total - delay_known),
            "delay_rate_percent": delay_rate(
                delayed_count=raw["delayed_orders"],
                known_delay_count=delay_known,
            ),
            "stores_with_orders": raw["stores_with_orders"],
            "first_ordered_at": raw["first_ordered_at"],
            "last_ordered_at": raw["last_ordered_at"],
        }

    async def trend(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        gran = resolve_trend_granularity(
            params.get("ordered_from"),
            params.get("ordered_to"),
            params.get("granularity"),
        )
        rows = await self.repository.trend_buckets(granularity=gran, **filters)
        points = []
        for row in rows:
            points.append(
                {
                    "period_start": row["period_start"],
                    "period_label": row["period_start"],
                    "orders_count": row["orders_count"],
                    "items_value_total": row["items_value_total"],
                    "customer_paid_total": row["customer_paid_total"],
                    "ticket_medio": ticket_medio(
                        sum_customer_paid=row["customer_paid_total"],
                        orders_with_paid=row["ticket_orders_count"],
                    ),
                    "cancelled_orders": row["cancelled_orders"],
                    "delayed_orders": row["delayed_orders"],
                    "avg_prep_time_seconds": row["avg_prep_time_seconds"],
                    "avg_actual_delivery_seconds": row["avg_actual_delivery_seconds"],
                }
            )
        return {
            "has_data": len(points) > 0,
            "granularity": gran,
            "points": points,
            "disclaimer": DISCLAIMER_PT,
        }

    async def statuses(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        rows = await self.repository.statuses_breakdown(**filters)
        total = sum(r["orders_count"] for r in rows)
        items = [
            {
                **r,
                "percent_of_orders": percent_of(r["orders_count"], total),
                "ticket_medio": ticket_medio(
                    sum_customer_paid=r["customer_paid_total"],
                    orders_with_paid=r["orders_count"],
                ),
            }
            for r in rows
        ]
        return {"has_data": len(items) > 0, "items": items, "disclaimer": DISCLAIMER_PT}

    async def by_hour(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        rows = await self.repository.by_hour_bucket(tz_name=tz, **filters)
        total = sum(r["orders_count"] for r in rows)
        items = [
            {
                "hour": r["hour"],
                "label": f"{r['hour']:02d}h",
                "orders_count": r["orders_count"],
                "customer_paid_total": r["customer_paid_total"],
                "ticket_medio": ticket_medio(
                    sum_customer_paid=r["customer_paid_total"],
                    orders_with_paid=r["ticket_orders_count"],
                ),
                "percent_of_orders": percent_of(r["orders_count"], total),
                "avg_prep_time_seconds": r["avg_prep_time_seconds"],
                "delayed_orders": r["delayed_orders"],
            }
            for r in rows
        ]
        mode = "store_timezone" if params.get("store_id") else "fallback_america_sao_paulo"
        note = (
            f"Agregacao horaria em {tz}. "
            "Com multiplas stores, usa America/Sao_Paulo como fallback arquitetural "
            "(nao mistura timestamps UTC brutos)."
        )
        return {
            "has_data": len(items) > 0,
            "timezone_mode": mode,
            "timezone_note": note,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def by_weekday(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        rows = await self.repository.by_weekday_bucket(tz_name=tz, **filters)
        by_wd = {r["weekday"]: r for r in rows}
        total = sum(r["orders_count"] for r in rows)
        items = []
        for wd in range(7):
            r = by_wd.get(wd)
            if not r:
                continue
            items.append(
                {
                    "weekday": wd,
                    "label": WEEKDAY_LABELS_PT[wd],
                    "orders_count": r["orders_count"],
                    "customer_paid_total": r["customer_paid_total"],
                    "ticket_medio": ticket_medio(
                        sum_customer_paid=r["customer_paid_total"],
                        orders_with_paid=r["ticket_orders_count"],
                    ),
                    "avg_prep_time_seconds": r["avg_prep_time_seconds"],
                    "percent_of_orders": percent_of(r["orders_count"], total),
                }
            )
        return {"has_data": len(items) > 0, "items": items, "disclaimer": DISCLAIMER_PT}

    async def by_store(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        rows = await self.repository.by_store(**filters)
        total = sum(r["orders_count"] for r in rows)
        items = []
        for r in rows:
            items.append(
                {
                    **r,
                    "ticket_medio": ticket_medio(
                        sum_customer_paid=r["customer_paid_total"],
                        orders_with_paid=r["orders_count"],
                    ),
                    "cancellation_rate_percent": operational_cancellation_rate(
                        cancelled_orders=r["cancelled_orders"],
                        total_orders=r["orders_count"],
                    ),
                    "delay_rate_percent": delay_rate(
                        delayed_count=r["delayed_orders"],
                        known_delay_count=r["delay_known_orders"],
                    ),
                    "volume_share_percent": percent_of(r["orders_count"], total),
                }
            )
        return {"has_data": len(items) > 0, "items": items, "disclaimer": DISCLAIMER_PT}

    async def channels(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        rows = await self.repository.channels_breakdown(**filters)
        informed = [r for r in rows if r["channel"]]
        total = sum(r["orders_count"] for r in rows)
        items = [
            {
                "channel": r["channel"] or NOT_INFORMED_LABEL,
                "orders_count": r["orders_count"],
                "percent_of_orders": percent_of(r["orders_count"], total),
                "customer_paid_total": r["customer_paid_total"],
                "ticket_medio": ticket_medio(
                    sum_customer_paid=r["customer_paid_total"],
                    orders_with_paid=r["orders_count"],
                ),
            }
            for r in rows
        ]
        return {
            "has_data": len(items) > 0,
            "available": len(informed) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def delivery(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )

        def map_rows(rows: list[dict[str, Any]], total: int) -> list[dict[str, Any]]:
            out = []
            for r in rows:
                key = r["key"] or NOT_INFORMED_LABEL
                out.append(
                    {
                        "key": key,
                        "label": key,
                        "orders_count": r["orders_count"],
                        "percent_of_orders": percent_of(r["orders_count"], total),
                        "customer_paid_total": r["customer_paid_total"],
                        "ticket_medio": ticket_medio(
                            sum_customer_paid=r["customer_paid_total"],
                            orders_with_paid=r["orders_count"],
                        ),
                        "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                        "avg_prep_time_seconds": r["avg_prep_time_seconds"],
                        "delayed_orders": r["delayed_orders"],
                        "avg_distance_km": r["avg_distance_km"],
                    }
                )
            return out

        by_log = await self.repository.group_by_text_field(
            field="logistics_product", **filters
        )
        by_type = await self.repository.group_by_text_field(
            field="delivery_type", **filters
        )
        total = sum(r["orders_count"] for r in by_log) or sum(
            r["orders_count"] for r in by_type
        )
        return {
            "has_data": total > 0,
            "by_logistics_product": map_rows(by_log, total),
            "by_delivery_type": map_rows(by_type, total),
            "disclaimer": DISCLAIMER_PT,
        }

    async def payments(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        rows = await self.repository.payments_breakdown(**filters)
        total = sum(r["orders_count"] for r in rows)
        items = [
            {
                "payment_method": r["key"] or NOT_INFORMED_LABEL,
                "orders_count": r["orders_count"],
                "percent_of_orders": percent_of(r["orders_count"], total),
                "customer_paid_total": r["customer_paid_total"],
                "ticket_medio": ticket_medio(
                    sum_customer_paid=r["customer_paid_total"],
                    orders_with_paid=r["orders_count"],
                ),
            }
            for r in rows
        ]
        return {"has_data": len(items) > 0, "items": items, "disclaimer": DISCLAIMER_PT}

    async def promotions(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        raw = await self.repository.promotions_split(**filters)
        total = raw["promoted_orders"] + raw["non_promoted_orders"]
        return {
            "has_data": total > 0,
            "promoted_orders": raw["promoted_orders"],
            "non_promoted_orders": raw["non_promoted_orders"],
            "promoted_percent": percent_of(raw["promoted_orders"], total),
            "store_promotion_total": raw["store_promotion_total"],
            "ifood_promotion_total": raw["ifood_promotion_total"],
            "network_promotion_total": raw["network_promotion_total"],
            "ticket_medio_promoted": ticket_medio(
                sum_customer_paid=raw["promoted_paid_sum"],
                orders_with_paid=raw["promoted_paid_count"],
            ),
            "ticket_medio_non_promoted": ticket_medio(
                sum_customer_paid=raw["non_promoted_paid_sum"],
                orders_with_paid=raw["non_promoted_paid_count"],
            ),
            "disclaimer": DISCLAIMER_PT,
        }

    async def list_orders(self, actor: User, **params: Any) -> dict[str, Any]:
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            sales_channel=params.get("sales_channel"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            payment_method=params.get("payment_method"),
            is_promoted=params.get("is_promoted"),
            is_cancelled=params.get("is_cancelled"),
        )
        limit = int(params.get("limit") or 50)
        offset = int(params.get("offset") or 0)
        rows, total = await self.repository.list_orders(
            limit=limit, offset=offset, **filters
        )
        return {
            "orders": rows,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_data": total > 0,
            "disclaimer": DISCLAIMER_PT,
        }
