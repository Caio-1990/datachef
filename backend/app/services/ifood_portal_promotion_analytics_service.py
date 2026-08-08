"""Service analítico de promoções iFood Portal (Story 8.1)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.ifood_portal_promotion_analytics_repository import (
    IfoodPortalPromotionAnalyticsRepository,
)
from app.repositories.store_repository import StoreRepository
from app.services.ifood_portal_promotion_formulas import (
    CAUSAL_INFERENCE,
    DEFAULT_STORE_TZ,
    DISCLAIMER_PT,
    WEEKDAY_LABELS_PT,
    coverage_meta,
    delay_rate,
    iter_months,
    month_label,
    month_ordered_bounds,
    operational_cancellation_rate,
    parse_month_bound,
    percent_of,
    promoted_share_percent,
    ticket_delta,
    ticket_medio,
)


class IfoodPortalPromotionAnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IfoodPortalPromotionAnalyticsRepository(session)
        self.stores = StoreRepository(session)

    def _resolve_months(
        self, month_from: str | None, month_to: str | None
    ) -> tuple[date, date]:
        m_from = parse_month_bound(month_from)
        m_to = parse_month_bound(month_to)
        if m_from is None or m_to is None:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month_from e month_to sao obrigatorios (YYYY-MM).",
            )
        if m_to < m_from:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="month_to deve ser >= month_from.",
            )
        return m_from, m_to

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

    def _order_filters(
        self,
        actor: User,
        *,
        month_from: date,
        month_to: date,
        store_ids: list[str] | None,
        **extra: Any,
    ) -> dict[str, Any]:
        o_from, o_to = month_ordered_bounds(month_from, month_to)
        return {
            "tenant_id": actor.tenant_id,
            "ordered_from": o_from,
            "ordered_to": o_to,
            "store_ids": store_ids,
            **extra,
        }

    async def availability(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._order_filters(
            actor,
            month_from=m_from,
            month_to=m_to,
            store_ids=store_ids,
            status=params.get("status"),
            is_promoted=params.get("is_promoted"),
            sales_channel=params.get("sales_channel"),
        )
        cov = await self.repository.field_coverage(**filters)
        total = cov.pop("total_orders")
        fin = await self.repository.financial_promo_summary(
            tenant_id=actor.tenant_id,
            competence_from=m_from,
            competence_to=m_to,
            store_ids=store_ids,
        )
        fields = [{"field": k, **v} for k, v in cov.items()]
        fields.append(
            {
                "field": "financial_store_promotion",
                "available": fin["store_promotion"]["entries_count"] > 0,
                "filled_count": fin["store_promotion"]["entries_count"],
                "total_count": fin["entries_count"],
                "coverage_percentage": None,
                "origin": "financial",
                "unit": "BRL",
                "note": "Lancamentos store_promotion na conciliacao (competencia).",
            }
        )
        fields.append(
            {
                "field": "financial_ifood_subsidy",
                "available": fin["ifood_subsidy"]["entries_count"] > 0,
                "filled_count": fin["ifood_subsidy"]["entries_count"],
                "total_count": fin["entries_count"],
                "coverage_percentage": None,
                "origin": "financial",
                "unit": "BRL",
                "note": "Lancamentos ifood_subsidy na conciliacao (competencia).",
            }
        )
        order_signals = any(
            f["available"]
            for f in fields
            if f["field"]
            in {
                "store_promotion_value",
                "ifood_promotion_value",
                "network_promotion_value",
                "promoted_orders_signal",
            }
        )
        return {
            "has_orders": total > 0,
            "has_order_promo_signals": order_signals,
            "has_financial_promo_signals": fin["available"],
            "has_data": (total > 0 and order_signals) or fin["available"],
            "total_orders": total,
            "fields": fields,
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Tipo/campanha/cupom nao existem no modelo. "
                "Listagem financeira: usar /ifood/financeiro filtrado (sem endpoint duplicado)."
            ),
        }

    async def summary(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._order_filters(
            actor,
            month_from=m_from,
            month_to=m_to,
            store_ids=store_ids,
            status=params.get("status"),
            is_promoted=params.get("is_promoted"),
            sales_channel=params.get("sales_channel"),
        )
        raw = await self.repository.summary_orders(**filters)
        fin = await self.repository.financial_promo_summary(
            tenant_id=actor.tenant_id,
            competence_from=m_from,
            competence_to=m_to,
            store_ids=store_ids,
        )
        total = raw["total_orders"]
        promoted = raw["promoted_orders"]
        known = raw["promo_known_orders"]
        unknown = max(0, total - known)
        ticket_with = ticket_medio(
            sum_customer_paid=raw["promoted_paid_sum"],
            orders_with_paid=raw["promoted_paid_count"],
        )
        ticket_without = ticket_medio(
            sum_customer_paid=raw["non_promoted_paid_sum"],
            orders_with_paid=raw["non_promoted_paid_count"],
        )
        abs_d, pct_d = ticket_delta(ticket_with=ticket_with, ticket_without=ticket_without)
        observed = raw["store_promo_sum"] + raw["ifood_promo_sum"]
        order_signals = (
            known > 0
            or raw["store_promo_sum"] != 0
            or raw["ifood_promo_sum"] != 0
            or promoted > 0
        )
        return {
            "has_data": (total > 0 and order_signals) or fin["available"],
            "has_orders": total > 0,
            "month_from": m_from,
            "month_to": m_to,
            "store_id": params.get("store_id"),
            "disclaimer": DISCLAIMER_PT,
            "causal_inference": CAUSAL_INFERENCE,
            "orders": {
                "total_orders": total,
                "promoted_orders": promoted,
                "non_promoted_known_orders": raw["non_promoted_known_orders"],
                "promo_unknown_orders": unknown,
                "promo_known_orders": known,
                "promoted_share_percent": promoted_share_percent(
                    promoted=promoted, known=known
                ),
                "store_promotion_value_total": raw["store_promo_sum"] if known else None,
                "ifood_promotion_value_total": raw["ifood_promo_sum"] if known else None,
                "network_promotion_value_total": raw["network_promo_sum"] if known else None,
                "observed_promotion_value_total": observed if known else None,
                "customer_paid_promoted": raw["promoted_paid_sum"],
                "customer_paid_non_promoted": raw["non_promoted_paid_sum"],
                "ticket_medio_promoted": ticket_with,
                "ticket_medio_non_promoted": ticket_without,
                "ticket_delta_absolute": abs_d,
                "ticket_delta_percent": pct_d,
                "stores_with_promotions": raw["stores_with_promotions"],
                "first_ordered_at": raw["first_ordered_at"],
                "last_ordered_at": raw["last_ordered_at"],
                "coverage": coverage_meta(available_count=known, total_count=total),
            },
            "financial": {
                "available": fin["available"],
                "store_promotion_entries": fin["store_promotion"]["entries_count"],
                "store_promotion_net": fin["store_promotion"]["net_amount"]
                if fin["store_promotion"]["entries_count"]
                else None,
                "ifood_subsidy_entries": fin["ifood_subsidy"]["entries_count"],
                "ifood_subsidy_net": fin["ifood_subsidy"]["net_amount"]
                if fin["ifood_subsidy"]["entries_count"]
                else None,
                "entries_count": fin["entries_count"],
                "stores_with_entries": max(
                    fin["store_promotion"]["stores_count"],
                    fin["ifood_subsidy"]["stores_count"],
                ),
            },
            "notes": (
                "Pedidos usam ordered_at; financeiro usa competence mensal. "
                "Nao somar os dois dominios em uma metrica unica."
            ),
        }

    async def trend(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        points = []
        for month in iter_months(m_from, m_to):
            filters = self._order_filters(
                actor, month_from=month, month_to=month, store_ids=store_ids
            )
            raw = await self.repository.summary_orders(**filters)
            fin = await self.repository.financial_promo_summary(
                tenant_id=actor.tenant_id,
                competence_from=month,
                competence_to=month,
                store_ids=store_ids,
            )
            ticket_with = ticket_medio(
                sum_customer_paid=raw["promoted_paid_sum"],
                orders_with_paid=raw["promoted_paid_count"],
            )
            ticket_without = ticket_medio(
                sum_customer_paid=raw["non_promoted_paid_sum"],
                orders_with_paid=raw["non_promoted_paid_count"],
            )
            points.append(
                {
                    "month": month,
                    "label": month_label(month),
                    "total_orders": raw["total_orders"],
                    "promoted_orders": raw["promoted_orders"],
                    "promoted_share_percent": promoted_share_percent(
                        promoted=raw["promoted_orders"],
                        known=raw["promo_known_orders"],
                    ),
                    "store_promotion_value_total": raw["store_promo_sum"],
                    "ifood_promotion_value_total": raw["ifood_promo_sum"],
                    "ticket_medio_promoted": ticket_with,
                    "ticket_medio_non_promoted": ticket_without,
                    "financial_store_promotion_net": (
                        fin["store_promotion"]["net_amount"]
                        if fin["store_promotion"]["entries_count"]
                        else None
                    ),
                    "financial_ifood_subsidy_net": (
                        fin["ifood_subsidy"]["net_amount"]
                        if fin["ifood_subsidy"]["entries_count"]
                        else None
                    ),
                    "has_orders": raw["total_orders"] > 0,
                    "has_financial": fin["available"],
                }
            )
        return {
            "has_data": any(p["has_orders"] or p["has_financial"] for p in points),
            "granularity": "month",
            "points": points,
            "disclaimer": DISCLAIMER_PT,
            "causal_inference": CAUSAL_INFERENCE,
        }

    async def by_store(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._order_filters(
            actor, month_from=m_from, month_to=m_to, store_ids=store_ids
        )
        order_rows = await self.repository.by_store_orders(**filters)
        fin_map = await self.repository.by_store_financial(
            tenant_id=actor.tenant_id,
            competence_from=m_from,
            competence_to=m_to,
            store_ids=store_ids,
        )
        items = []
        seen = set()
        for r in order_rows:
            sid = r["store_id"]
            seen.add(sid)
            fin = fin_map.get(sid, {})
            tw = ticket_medio(
                sum_customer_paid=r["promoted_paid_sum"],
                orders_with_paid=r["promoted_paid_count"],
            )
            two = ticket_medio(
                sum_customer_paid=r["non_promoted_paid_sum"],
                orders_with_paid=r["non_promoted_paid_count"],
            )
            abs_d, pct_d = ticket_delta(ticket_with=tw, ticket_without=two)
            items.append(
                {
                    "store_id": sid,
                    "store_name": r["store_name"],
                    "store_is_active": r["store_is_active"],
                    "orders_count": r["orders_count"],
                    "promoted_orders": r["promoted_orders"],
                    "promoted_share_percent": promoted_share_percent(
                        promoted=r["promoted_orders"], known=r["promo_known_orders"]
                    ),
                    "store_promotion_value_total": r["store_promo_sum"],
                    "ifood_promotion_value_total": r["ifood_promo_sum"],
                    "ticket_medio_promoted": tw,
                    "ticket_medio_non_promoted": two,
                    "ticket_delta_absolute": abs_d,
                    "ticket_delta_percent": pct_d,
                    "financial_store_promotion_net": fin.get("store_promotion_net"),
                    "financial_ifood_subsidy_net": fin.get("ifood_subsidy_net"),
                    "has_orders": True,
                    "has_financial": bool(fin.get("has_financial")),
                }
            )
        for sid, fin in fin_map.items():
            if sid in seen:
                continue
            items.append(
                {
                    "store_id": sid,
                    "store_name": None,
                    "store_is_active": None,
                    "orders_count": 0,
                    "promoted_orders": 0,
                    "promoted_share_percent": None,
                    "store_promotion_value_total": None,
                    "ifood_promotion_value_total": None,
                    "ticket_medio_promoted": None,
                    "ticket_medio_non_promoted": None,
                    "ticket_delta_absolute": None,
                    "ticket_delta_percent": None,
                    "financial_store_promotion_net": fin.get("store_promotion_net"),
                    "financial_ifood_subsidy_net": fin.get("ifood_subsidy_net"),
                    "has_orders": False,
                    "has_financial": True,
                }
            )
        return {
            "has_data": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
            "causal_inference": CAUSAL_INFERENCE,
        }

    async def types(self, actor: User, **params: Any) -> dict[str, Any]:
        # Campos tipo/campanha/cupom ausentes — não inventar.
        self._resolve_months(params.get("month_from"), params.get("month_to"))
        await self._resolve_store_ids(actor, params.get("store_id"))
        return {
            "has_data": False,
            "available": False,
            "items": [],
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Tipo, campanha, cupom e mecanismo promocional nao estao persistidos "
                "em ifood_portal_orders. Endpoint reservado sem agrupamento inventado."
            ),
        }

    async def by_hour(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._order_filters(
            actor, month_from=m_from, month_to=m_to, store_ids=store_ids
        )
        rows = await self.repository.by_hour(tz_name=tz, **filters)
        items = []
        for r in rows:
            items.append(
                {
                    "hour": r["hour"],
                    "orders_count": r["orders"],
                    "promoted_orders": r["promoted"],
                    "promoted_share_percent": percent_of(r["promoted"], r["orders"]),
                    "store_promotion_value_total": r["store_sum"],
                    "ifood_promotion_value_total": r["ifood_sum"],
                    "ticket_medio_promoted": ticket_medio(
                        sum_customer_paid=r["prom_paid"], orders_with_paid=r["prom_paid_n"]
                    ),
                    "ticket_medio_non_promoted": ticket_medio(
                        sum_customer_paid=r["non_paid"], orders_with_paid=r["non_paid_n"]
                    ),
                }
            )
        return {
            "has_data": any(r["orders"] > 0 for r in rows),
            "timezone": tz,
            "timezone_mode": (
                "store_timezone" if params.get("store_id") else "fallback_america_sao_paulo"
            ),
            "items": items,
            "disclaimer": DISCLAIMER_PT,
            "causal_inference": CAUSAL_INFERENCE,
        }

    async def by_weekday(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._order_filters(
            actor, month_from=m_from, month_to=m_to, store_ids=store_ids
        )
        rows = await self.repository.by_weekday(tz_name=tz, **filters)
        items = [
            {
                "weekday": r["weekday"],
                "label": WEEKDAY_LABELS_PT[r["weekday"]],
                "orders_count": r["orders"],
                "promoted_orders": r["promoted"],
                "promoted_share_percent": percent_of(r["promoted"], r["orders"]),
                "store_promotion_value_total": r["store_sum"],
                "ifood_promotion_value_total": r["ifood_sum"],
                "ticket_medio_promoted": ticket_medio(
                    sum_customer_paid=r["prom_paid"], orders_with_paid=r["prom_paid_n"]
                ),
                "ticket_medio_non_promoted": ticket_medio(
                    sum_customer_paid=r["non_paid"], orders_with_paid=r["non_paid_n"]
                ),
            }
            for r in rows
        ]
        return {
            "has_data": any(r["orders"] > 0 for r in rows),
            "timezone": tz,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
            "causal_inference": CAUSAL_INFERENCE,
        }

    async def comparison(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        base = self._order_filters(
            actor, month_from=m_from, month_to=m_to, store_ids=store_ids
        )
        with_p = await self.repository.comparison_group(promoted=True, **base)
        without = await self.repository.comparison_group(promoted=False, **base)
        total = with_p["orders_count"] + without["orders_count"]

        def pack(g: dict[str, Any]) -> dict[str, Any]:
            return {
                "orders_count": g["orders_count"],
                "share_percent": percent_of(g["orders_count"], total),
                "customer_paid_total": g["customer_paid_total"],
                "items_value_total": g["items_value_total"],
                "ticket_medio": ticket_medio(
                    sum_customer_paid=g["customer_paid_total"],
                    orders_with_paid=g["paid_count"],
                ),
                "cancelled_orders": g["cancelled_orders"],
                "cancellation_rate_percent": operational_cancellation_rate(
                    cancelled_orders=g["cancelled_orders"],
                    total_orders=g["orders_count"],
                ),
                "avg_prep_time_seconds": g["avg_prep_time_seconds"],
                "prep_coverage": coverage_meta(
                    available_count=g["prep_available"], total_count=g["orders_count"]
                ),
                "delayed_orders": g["delayed_orders"],
                "delay_rate_percent": delay_rate(
                    delayed_count=g["delayed_orders"],
                    known_delay_count=g["delay_known_orders"],
                ),
            }

        return {
            "has_data": total > 0,
            "with_promotion": pack(with_p),
            "without_promotion": pack(without),
            "causal_inference": CAUSAL_INFERENCE,
            "disclaimer": DISCLAIMER_PT,
            "notes": "Comparacao descritiva; nao representa impacto causal da promocao.",
        }

    async def financial_composition(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        fin = await self.repository.financial_promo_summary(
            tenant_id=actor.tenant_id,
            competence_from=m_from,
            competence_to=m_to,
            store_ids=store_ids,
        )
        items = []
        for code, label, block in (
            (
                "store_promotion",
                "Promocoes custeadas pela loja (conciliação)",
                fin["store_promotion"],
            ),
            (
                "ifood_subsidy",
                "Subsidios do iFood (conciliação)",
                fin["ifood_subsidy"],
            ),
        ):
            if block["entries_count"] <= 0:
                continue
            items.append(
                {
                    "category": code,
                    "category_label": label,
                    "net_amount": block["net_amount"],
                    "abs_amount": block["abs_amount"],
                    "entries_count": block["entries_count"],
                    "stores_count": block["stores_count"],
                    "competence_from": m_from,
                    "competence_to": m_to,
                }
            )
        return {
            "has_data": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
            "notes": (
                "Reutiliza categorias do classificador financeiro. "
                "Detalhe de lancamentos: /ifood/financeiro."
            ),
            "financial_entries_link": "/ifood/financeiro",
        }

    async def orders(self, actor: User, **params: Any) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(params.get("month_from"), params.get("month_to"))
        store_ids, _tz = await self._resolve_store_ids(actor, params.get("store_id"))
        filters = self._order_filters(
            actor,
            month_from=m_from,
            month_to=m_to,
            store_ids=store_ids,
            status=params.get("status"),
            is_promoted=params.get("is_promoted"),
            sales_channel=params.get("sales_channel"),
        )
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
