"""Service analítico de entregas iFood Portal (Story 7.1)."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.ifood_portal_delivery_analytics_repository import (
    IfoodPortalDeliveryAnalyticsRepository,
)
from app.repositories.store_repository import StoreRepository
from app.services.ifood_portal_delivery_formulas import (
    DEFAULT_STORE_TZ,
    DELAY_BAND_LABELS,
    DISCLAIMER_PT,
    DISTANCE_BAND_LABELS,
    DISTANCE_UNIT,
    DURATION_UNIT,
    MEDIAN_SUPPORTED,
    NOT_INFORMED_LABEL,
    WEEKDAY_LABELS_PT,
    avg_delay_among_delayed,
    avg_delivery_fee,
    coverage_meta,
    delay_rate,
    delivery_share_percent,
    optional_metric,
    percent_of,
    resolve_trend_granularity,
    ticket_medio,
)


class IfoodPortalDeliveryAnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IfoodPortalDeliveryAnalyticsRepository(session)
        self.stores = StoreRepository(session)

    async def _resolve_store_ids(
        self, actor: User, store_id: str | None
    ) -> tuple[list[str] | None, str]:
        tid = actor.tenant_id
        if store_id:
            store = await self.stores.get_by_id_and_tenant(store_id, tid)
            if store is None:
                raise HTTPException(
                    status_code=status.HTTP_404_NOT_FOUND,
                    detail="Loja nao encontrada.",
                )
            return [store.id], store.timezone or DEFAULT_STORE_TZ
        rows = await self.stores.list_by_tenant(tid, is_active=None)
        return [r.id for r in rows], DEFAULT_STORE_TZ

    def _filters(
        self,
        actor: User,
        *,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
        **extra: Any,
    ) -> dict[str, Any]:
        return {
            "tenant_id": actor.tenant_id,
            "ordered_from": ordered_from,
            "ordered_to": ordered_to,
            "store_ids": store_ids,
            **extra,
        }

    async def _base_filters(self, actor: User, params: dict[str, Any]) -> tuple[dict[str, Any], str]:
        store_ids, tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._filters(
            actor,
            ordered_from=params.get("ordered_from"),
            ordered_to=params.get("ordered_to"),
            store_ids=store_ids,
            status=params.get("status"),
            delivery_type=params.get("delivery_type"),
            logistics_product=params.get("logistics_product"),
            delivery_responsibility=params.get("delivery_responsibility"),
            delay_known=params.get("delay_known"),
            is_delayed=params.get("is_delayed"),
            has_distance=params.get("has_distance"),
        )
        return filters, tz

    async def availability(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        cov = await self.repository.field_coverage(**filters)
        total = cov.pop("total_orders")
        fields = []
        for field, meta in cov.items():
            fields.append({"field": field, **meta})
        has_signals = any(f["available"] for f in fields if f["field"] != "promised_delivery_seconds")
        return {
            "has_orders": total > 0,
            "has_delivery_signals": has_signals,
            "has_data": total > 0 and has_signals,
            "total_orders": total,
            "fields": fields,
            "distance_unit": DISTANCE_UNIT,
            "duration_unit": DURATION_UNIT,
            "median_supported": MEDIAN_SUPPORTED,
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Responsavel pela entrega nao e coluna propria: derivado de logistics_product "
                "(PROPRIA = propria; demais informados = logistica iFood). "
                "promised_delivery_seconds nao alimenta KPI de pontualidade nesta story."
            ),
        }

    async def summary(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        raw = await self.repository.summary_counts(**filters)
        total = raw["total_orders"]
        delivery_n = raw["delivery_orders"]
        pickup_n = raw["pickup_orders"]
        modality_known = raw["modality_known_orders"]
        unknown_modality = max(0, total - modality_known)
        top = await self.repository.top_logistics_product(**filters)
        delay_known = raw["delay_known_orders"]
        delayed = raw["delayed_orders"]
        avg_delay = avg_delay_among_delayed(
            delay_sum_seconds=raw["delay_positive_sum_seconds"],
            delayed_count=delayed,
        )
        fee_avg = avg_delivery_fee(
            fee_sum=raw["delivery_fee_total"], fee_count=raw["delivery_fee_count"]
        )
        has_signals = (
            delivery_n > 0
            or pickup_n > 0
            or raw["own_delivery_orders"] > 0
            or raw["ifood_logistics_orders"] > 0
            or raw["distance_available"] > 0
            or raw["delivery_time_available"] > 0
            or delay_known > 0
            or raw["delivery_fee_count"] > 0
        )
        return {
            "has_data": total > 0 and has_signals,
            "has_orders": total > 0,
            "has_delivery_signals": has_signals,
            "period_dimension": "ordered_at",
            "ordered_from": params.get("ordered_from"),
            "ordered_to": params.get("ordered_to"),
            "store_id": params.get("store_id"),
            "disclaimer": DISCLAIMER_PT,
            "total_orders": total,
            "delivery_orders": delivery_n,
            "pickup_orders": pickup_n,
            "modality_unknown_orders": unknown_modality,
            "delivery_share_percent": delivery_share_percent(
                delivery_orders=delivery_n, modality_known=modality_known
            ),
            "own_delivery_orders": raw["own_delivery_orders"],
            "ifood_logistics_orders": raw["ifood_logistics_orders"],
            "top_logistics_product": top,
            "avg_distance_km": optional_metric(
                value=raw["avg_distance_km"],
                available_count=raw["distance_available"],
                total_count=total,
            ),
            "avg_actual_delivery_seconds": optional_metric(
                value=raw["avg_actual_delivery_seconds"],
                available_count=raw["delivery_time_available"],
                total_count=total,
            ),
            "delayed_orders": delayed,
            "delay_known_orders": delay_known,
            "delay_unknown_orders": max(0, total - delay_known),
            "delay_rate_percent": delay_rate(
                delayed_count=delayed, known_delay_count=delay_known
            ),
            "avg_delay_seconds": optional_metric(
                value=avg_delay,
                available_count=delayed,
                total_count=total,
            ),
            "delivery_fee_total": optional_metric(
                value=raw["delivery_fee_total"] if raw["delivery_fee_count"] else None,
                available_count=raw["delivery_fee_count"],
                total_count=total,
            ),
            "avg_delivery_fee": optional_metric(
                value=fee_avg,
                available_count=raw["delivery_fee_count"],
                total_count=total,
            ),
            "stores_with_orders": raw["stores_with_orders"],
            "first_ordered_at": raw["first_ordered_at"],
            "last_ordered_at": raw["last_ordered_at"],
            "customer_paid_total": raw["customer_paid_total"],
            "distance_unit": DISTANCE_UNIT,
            "duration_unit": DURATION_UNIT,
            "median_supported": MEDIAN_SUPPORTED,
        }

    async def trend(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        gran = resolve_trend_granularity(
            params.get("ordered_from"),
            params.get("ordered_to"),
            params.get("granularity"),
        )
        rows = await self.repository.trend_buckets(granularity=gran, **filters)
        points = []
        for r in rows:
            known = r["delay_known_orders"]
            delayed = r["delayed_orders"]
            points.append(
                {
                    "period_label": r["period_label"],
                    "delivery_orders": r["delivery_orders"],
                    "own_delivery_orders": r["own_delivery_orders"],
                    "ifood_logistics_orders": r["ifood_logistics_orders"],
                    "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=delayed, known_delay_count=known
                    ),
                    "avg_delay_seconds": avg_delay_among_delayed(
                        delay_sum_seconds=r["delay_positive_sum_seconds"],
                        delayed_count=delayed,
                    ),
                    "avg_distance_km": r["avg_distance_km"],
                    "avg_delivery_fee": avg_delivery_fee(
                        fee_sum=r["delivery_fee_total"],
                        fee_count=r["delivery_fee_count"],
                    ),
                }
            )
        return {
            "has_data": len(points) > 0,
            "granularity": gran,
            "points": points,
            "disclaimer": DISCLAIMER_PT,
        }

    def _map_group_rows(self, rows: list[dict[str, Any]], total: int) -> list[dict[str, Any]]:
        items = []
        for r in rows:
            key = r["key"] if r["key"] is not None else NOT_INFORMED_LABEL
            fee_avg = avg_delivery_fee(
                fee_sum=r["delivery_fee_total"], fee_count=r["delivery_fee_count"]
            )
            items.append(
                {
                    "label": key,
                    "orders_count": r["orders_count"],
                    "share_percent": percent_of(r["orders_count"], total),
                    "customer_paid_total": r["customer_paid_total"],
                    "ticket_medio": ticket_medio(
                        sum_customer_paid=r["customer_paid_total"],
                        orders_with_paid=r["ticket_orders_count"],
                    ),
                    "avg_distance_km": r["avg_distance_km"],
                    "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                    "delayed_orders": r["delayed_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=r["delayed_orders"],
                        known_delay_count=r["delay_known_orders"],
                    ),
                    "avg_delivery_fee": fee_avg,
                    "coverage": coverage_meta(
                        available_count=r["delivery_time_available"],
                        total_count=r["orders_count"],
                    ),
                }
            )
        return items

    async def logistic_products(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        rows = await self.repository.group_by_logistics(**filters)
        total = sum(r["orders_count"] for r in rows) or 0
        return {
            "has_data": total > 0,
            "items": self._map_group_rows(rows, total),
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Produto logistico = logistics_product. "
                "Tipo de entrega = delivery_type (modalidade). "
                "Responsabilidade = derivada de logistics_product (PROPRIA vs demais)."
            ),
        }

    async def types(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        rows = await self.repository.group_by_delivery_type(**filters)
        total = sum(r["orders_count"] for r in rows) or 0
        items = []
        for r in rows:
            label = r["key"] if r["key"] is not None else NOT_INFORMED_LABEL
            # responsabilidade nao e coluna; informar null no eixo tipo
            items.append(
                {
                    "delivery_type": label,
                    "delivery_responsibility": None,
                    "orders_count": r["orders_count"],
                    "share_percent": percent_of(r["orders_count"], total),
                    "customer_paid_total": r["customer_paid_total"],
                    "ticket_medio": ticket_medio(
                        sum_customer_paid=r["customer_paid_total"],
                        orders_with_paid=r["ticket_orders_count"],
                    ),
                    "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                    "delayed_orders": r["delayed_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=r["delayed_orders"],
                        known_delay_count=r["delay_known_orders"],
                    ),
                    "avg_distance_km": r["avg_distance_km"],
                }
            )
        return {
            "has_data": total > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Somente delivery_type nesta dimensao. "
                "Para responsabilidade use delivery_responsibility / logistic-products."
            ),
        }

    async def by_hour(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, tz = await self._base_filters(actor, params)
        rows = await self.repository.by_hour(tz_name=tz, **filters)
        total_del = sum(r["delivery_orders"] for r in rows)
        items = []
        for r in rows:
            items.append(
                {
                    "hour": r["hour"],
                    "delivery_orders": r["delivery_orders"],
                    "share_percent": percent_of(r["delivery_orders"], total_del),
                    "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                    "delayed_orders": r["delayed_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=r["delayed_orders"],
                        known_delay_count=r["delay_known_orders"],
                    ),
                    "avg_distance_km": r["avg_distance_km"],
                    "avg_delivery_fee": avg_delivery_fee(
                        fee_sum=r["delivery_fee_total"],
                        fee_count=r["delivery_fee_count"],
                    ),
                }
            )
        return {
            "has_data": total_del > 0 or any(r["orders_count"] > 0 for r in rows),
            "timezone": tz,
            "timezone_mode": (
                "store_timezone" if params.get("store_id") else "fallback_america_sao_paulo"
            ),
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def by_weekday(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, tz = await self._base_filters(actor, params)
        rows = await self.repository.by_weekday(tz_name=tz, **filters)
        total_del = sum(r["delivery_orders"] for r in rows)
        items = [
            {
                "weekday": r["weekday"],
                "label": WEEKDAY_LABELS_PT[r["weekday"]],
                "delivery_orders": r["delivery_orders"],
                "share_percent": percent_of(r["delivery_orders"], total_del),
                "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                "delayed_orders": r["delayed_orders"],
                "delay_rate_percent": delay_rate(
                    delayed_count=r["delayed_orders"],
                    known_delay_count=r["delay_known_orders"],
                ),
                "avg_distance_km": r["avg_distance_km"],
                "avg_delivery_fee": avg_delivery_fee(
                    fee_sum=r["delivery_fee_total"],
                    fee_count=r["delivery_fee_count"],
                ),
            }
            for r in rows
        ]
        return {
            "has_data": total_del > 0 or any(r["orders_count"] > 0 for r in rows),
            "timezone": tz,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def by_store(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        rows = await self.repository.by_store(**filters)
        total_del = sum(r["delivery_orders"] for r in rows) or sum(
            r["orders_count"] for r in rows
        )
        items = []
        for r in rows:
            items.append(
                {
                    "store_id": r["store_id"],
                    "store_name": r["store_name"],
                    "store_is_active": r["store_is_active"],
                    "delivery_orders": r["delivery_orders"],
                    "orders_count": r["orders_count"],
                    "volume_share_percent": percent_of(r["delivery_orders"] or r["orders_count"], total_del),
                    "own_delivery_orders": r["own_delivery_orders"],
                    "ifood_logistics_orders": r["ifood_logistics_orders"],
                    "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                    "delayed_orders": r["delayed_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=r["delayed_orders"],
                        known_delay_count=r["delay_known_orders"],
                    ),
                    "avg_distance_km": r["avg_distance_km"],
                    "delivery_fee_total": r["delivery_fee_total"]
                    if r["delivery_fee_count"]
                    else None,
                    "avg_delivery_fee": avg_delivery_fee(
                        fee_sum=r["delivery_fee_total"],
                        fee_count=r["delivery_fee_count"],
                    ),
                    "coverage": coverage_meta(
                        available_count=r["delivery_time_available"],
                        total_count=r["orders_count"],
                    ),
                }
            )
        return {"has_data": len(items) > 0, "items": items, "disclaimer": DISCLAIMER_PT}

    async def distance_bands(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        cov = await self.repository.field_coverage(**filters)
        if not cov["distance_km"]["available"]:
            return {
                "has_data": False,
                "available": False,
                "unit": DISTANCE_UNIT,
                "items": [],
                "disclaimer": DISCLAIMER_PT,
                "notes": "Campo distance_km sem cobertura no periodo.",
            }
        rows = await self.repository.distance_bands(**filters)
        total = sum(r["orders_count"] for r in rows) or 0
        by_band = {r["band"]: r for r in rows}
        items = []
        for code, label in DISTANCE_BAND_LABELS.items():
            r = by_band.get(code)
            if r is None:
                items.append(
                    {
                        "band": code,
                        "label": label,
                        "orders_count": 0,
                        "share_percent": percent_of(0, total),
                        "avg_actual_delivery_seconds": None,
                        "delayed_orders": 0,
                        "delay_rate_percent": None,
                        "customer_paid_total": Decimal("0"),
                        "ticket_medio": None,
                        "avg_delivery_fee": None,
                    }
                )
                continue
            items.append(
                {
                    "band": code,
                    "label": label,
                    "orders_count": r["orders_count"],
                    "share_percent": percent_of(r["orders_count"], total),
                    "avg_actual_delivery_seconds": r["avg_actual_delivery_seconds"],
                    "delayed_orders": r["delayed_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=r["delayed_orders"],
                        known_delay_count=r["delay_known_orders"],
                    ),
                    "customer_paid_total": r["customer_paid_total"],
                    "ticket_medio": ticket_medio(
                        sum_customer_paid=r["customer_paid_total"],
                        orders_with_paid=r["ticket_orders_count"],
                    ),
                    "avg_delivery_fee": avg_delivery_fee(
                        fee_sum=r["delivery_fee_total"],
                        fee_count=r["delivery_fee_count"],
                    ),
                }
            )
        return {
            "has_data": total > 0,
            "available": True,
            "unit": DISTANCE_UNIT,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
            "notes": "Faixas deterministicas em km. Sem afirmar causalidade distancia→atraso.",
        }

    async def delays(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        raw = await self.repository.summary_counts(**filters)
        total = raw["total_orders"]
        known = raw["delay_known_orders"]
        delayed = raw["delayed_orders"]
        on_time = max(0, known - delayed)
        unknown = max(0, total - known)
        bands = await self.repository.delay_bands(**filters)
        band_items = []
        by_band = {r["band"]: r for r in bands}
        for code, label in DELAY_BAND_LABELS.items():
            r = by_band.get(code)
            band_items.append(
                {
                    "band": code,
                    "label": label,
                    "orders_count": r["orders_count"] if r else 0,
                    "share_percent": percent_of(r["orders_count"] if r else 0, total),
                }
            )
        by_store = await self.repository.by_store(**filters)
        by_product = await self.repository.group_by_logistics(**filters)
        return {
            "has_data": known > 0 or unknown > 0,
            "available": known > 0,
            "known_count": known,
            "unknown_count": unknown,
            "on_time_count": on_time,
            "delayed_count": delayed,
            "delay_rate_percent": delay_rate(delayed_count=delayed, known_delay_count=known),
            "avg_delay_seconds": avg_delay_among_delayed(
                delay_sum_seconds=raw["delay_positive_sum_seconds"],
                delayed_count=delayed,
            ),
            "median_delay_seconds": None,
            "median_supported": MEDIAN_SUPPORTED,
            "bands": band_items,
            "by_store": [
                {
                    "store_id": s["store_id"],
                    "store_name": s["store_name"],
                    "delayed_orders": s["delayed_orders"],
                    "delay_known_orders": s["delay_known_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=s["delayed_orders"],
                        known_delay_count=s["delay_known_orders"],
                    ),
                }
                for s in by_store
            ],
            "by_logistics_product": [
                {
                    "label": p["key"] or NOT_INFORMED_LABEL,
                    "delayed_orders": p["delayed_orders"],
                    "delay_known_orders": p["delay_known_orders"],
                    "delay_rate_percent": delay_rate(
                        delayed_count=p["delayed_orders"],
                        known_delay_count=p["delay_known_orders"],
                    ),
                }
                for p in by_product
            ],
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Zero em delivery_delay_seconds = no prazo / sem atraso informado. "
                "Null = desconhecido (nao inferir)."
            ),
        }

    async def fees(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        raw = await self.repository.summary_counts(**filters)
        fee_n = raw["delivery_fee_count"]
        total = raw["total_orders"]
        if fee_n <= 0:
            return {
                "has_data": False,
                "available": False,
                "label": "Taxa de entrega cobrada do cliente",
                "total": None,
                "average": None,
                "median": None,
                "orders_with_fee": 0,
                "orders_without_fee": total,
                "by_store": [],
                "by_logistics_product": [],
                "by_distance_band": [],
                "disclaimer": DISCLAIMER_PT,
            }
        by_store = await self.repository.by_store(**filters)
        by_product = await self.repository.group_by_logistics(**filters)
        bands = await self.repository.distance_bands(**filters)
        return {
            "has_data": True,
            "available": True,
            "label": "Taxa de entrega cobrada do cliente",
            "total": raw["delivery_fee_total"],
            "average": avg_delivery_fee(
                fee_sum=raw["delivery_fee_total"], fee_count=fee_n
            ),
            "median": None,
            "median_supported": MEDIAN_SUPPORTED,
            "orders_with_fee": fee_n,
            "orders_without_fee": max(0, total - fee_n),
            "by_store": [
                {
                    "store_id": s["store_id"],
                    "store_name": s["store_name"],
                    "total": s["delivery_fee_total"] if s["delivery_fee_count"] else None,
                    "average": avg_delivery_fee(
                        fee_sum=s["delivery_fee_total"],
                        fee_count=s["delivery_fee_count"],
                    ),
                    "orders_with_fee": s["delivery_fee_count"],
                }
                for s in by_store
                if s["delivery_fee_count"] > 0
            ],
            "by_logistics_product": [
                {
                    "label": p["key"] or NOT_INFORMED_LABEL,
                    "total": p["delivery_fee_total"] if p["delivery_fee_count"] else None,
                    "average": avg_delivery_fee(
                        fee_sum=p["delivery_fee_total"],
                        fee_count=p["delivery_fee_count"],
                    ),
                    "orders_with_fee": p["delivery_fee_count"],
                }
                for p in by_product
                if p["delivery_fee_count"] > 0
            ],
            "by_distance_band": [
                {
                    "band": b["band"],
                    "label": DISTANCE_BAND_LABELS.get(b["band"], b["band"]),
                    "total": b["delivery_fee_total"] if b["delivery_fee_count"] else None,
                    "average": avg_delivery_fee(
                        fee_sum=b["delivery_fee_total"],
                        fee_count=b["delivery_fee_count"],
                    ),
                    "orders_with_fee": b["delivery_fee_count"],
                }
                for b in bands
                if b["delivery_fee_count"] > 0
            ],
            "disclaimer": DISCLAIMER_PT,
            "notes": "Nao representa custo logistico do restaurante nem repasse.",
        }

    async def orders(self, actor: User, **params: Any) -> dict[str, Any]:
        filters, _tz = await self._base_filters(actor, params)
        limit = min(max(int(params.get("limit") or 20), 1), 100)
        offset = max(int(params.get("offset") or 0), 0)
        total, items = await self.repository.list_orders(
            limit=limit, offset=offset, **filters
        )
        return {
            "has_data": total > 0,
            "total": total,
            "limit": limit,
            "offset": offset,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }
