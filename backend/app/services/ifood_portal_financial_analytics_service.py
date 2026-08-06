"""Service analítico financeiro iFood Portal (Story 5.2)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_financial_entry import IfoodPortalFinancialCategory
from app.models.user import User
from app.repositories.ifood_portal_financial_analytics_repository import (
    IfoodPortalFinancialAnalyticsRepository,
)
from app.repositories.store_repository import StoreRepository
from app.services.ifood_portal_financial_kpi_formulas import (
    CATEGORY_LABELS_PT,
    CHANNEL_COST_CATEGORIES,
    DISCLAIMER_PT,
    channel_cost_percent,
    percent_of,
)


def first_day_of_month(value: date) -> date:
    return date(value.year, value.month, 1)


def parse_competence_bound(raw: str | None) -> date | None:
    """Aceita YYYY-MM ou YYYY-MM-DD; normaliza para 1º dia do mês."""
    if raw is None or not str(raw).strip():
        return None
    text = str(raw).strip()[:10]
    try:
        if len(text) == 7 and text[4] == "-":
            y, m = int(text[:4]), int(text[5:7])
            return date(y, m, 1)
        parsed = date.fromisoformat(text)
        return first_day_of_month(parsed)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="competence_from/competence_to invalido. Use YYYY-MM ou YYYY-MM-DD.",
        ) from exc


class IfoodPortalFinancialAnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IfoodPortalFinancialAnalyticsRepository(session)
        self.stores = StoreRepository(session)

    async def _resolve_store_ids(
        self, actor: User, store_id: str | None
    ) -> list[str] | None:
        """None = todas do tenant; lista vazia impossível se tenant tem stores."""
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
        competence_from: date | None,
        competence_to: date | None,
        store_ids: list[str] | None,
        category: str | None = None,
        order_link_status: str | None = None,
        entry_type: str | None = None,
    ) -> dict[str, Any]:
        return {
            "tenant_id": actor.tenant_id,
            "competence_from": competence_from,
            "competence_to": competence_to,
            "store_ids": store_ids,
            "category": category,
            "order_link_status": order_link_status,
            "entry_type": entry_type,
        }

    async def summary(
        self,
        actor: User,
        *,
        competence_from: date | None,
        competence_to: date | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
        )
        entries_count = await self.repository.count_entries(**filters)
        by_cat = await self.repository.sum_by_category(**filters)
        counts = await self.repository.counts_by_category(**filters)

        def cat_sum(key: str) -> Decimal:
            return by_cat.get(key, Decimal("0"))

        net_result = await self.repository.net_sum(**filters)
        channel_costs_abs = await self.repository.abs_sum_for_categories(
            categories=CHANNEL_COST_CATEGORIES, **filters
        )
        inflows_positive = await self.repository.positive_inflow_sum(**filters)
        cost_pct = channel_cost_percent(
            channel_costs_abs=channel_costs_abs,
            financial_inflows_positive=inflows_positive,
        )

        return {
            "has_data": entries_count > 0,
            "competence_from": competence_from,
            "competence_to": competence_to,
            "store_id": store_id,
            "period_dimension": "competence",
            "period_granularity": "month",
            "disclaimer": DISCLAIMER_PT,
            "financial_inflows": cat_sum(IfoodPortalFinancialCategory.FINANCIAL_INFLOW),
            "store_promotions": cat_sum(IfoodPortalFinancialCategory.STORE_PROMOTION),
            "ifood_subsidies": cat_sum(IfoodPortalFinancialCategory.IFOOD_SUBSIDY),
            "ifood_fees": cat_sum(IfoodPortalFinancialCategory.IFOOD_FEE),
            "transaction_fees": cat_sum(IfoodPortalFinancialCategory.TRANSACTION_FEE),
            "service_fees": cat_sum(IfoodPortalFinancialCategory.SERVICE_FEE),
            "logistics_costs": cat_sum(IfoodPortalFinancialCategory.LOGISTICS),
            "advertising": cat_sum(IfoodPortalFinancialCategory.ADVERTISING),
            "retentions": cat_sum(IfoodPortalFinancialCategory.RETENTION),
            "cancellations_financial": cat_sum(IfoodPortalFinancialCategory.CANCELLATION),
            "adjustments": cat_sum(IfoodPortalFinancialCategory.ADJUSTMENT),
            "refunds": cat_sum(IfoodPortalFinancialCategory.REFUND),
            "reimbursements": cat_sum(IfoodPortalFinancialCategory.REIMBURSEMENT),
            "unclassified": cat_sum(IfoodPortalFinancialCategory.UNCLASSIFIED),
            "other": cat_sum(IfoodPortalFinancialCategory.OTHER),
            "net_result": net_result,
            "channel_costs_abs": channel_costs_abs,
            "channel_cost_percent": cost_pct,
            "financial_inflows_positive": inflows_positive,
            "entries_count": entries_count,
            "related_orders_count": await self.repository.related_orders_count(**filters),
            "orphan_entries_count": await self.repository.orphan_entries_count(**filters),
            "unclassified_entries_count": counts.get(
                IfoodPortalFinancialCategory.UNCLASSIFIED, 0
            ),
        }

    async def composition(
        self,
        actor: User,
        *,
        competence_from: date | None,
        competence_to: date | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
        )
        rows = await self.repository.composition_rows(**filters)
        total_abs = sum((abs_amt for _, _, abs_amt, _ in rows), Decimal("0"))
        inflow_filters = {**filters, "category": IfoodPortalFinancialCategory.FINANCIAL_INFLOW}
        inflows = await self.repository.net_sum(**inflow_filters)

        items = []
        for cat, net, abs_amt, cnt in rows:
            items.append(
                {
                    "category": cat,
                    "category_label": CATEGORY_LABELS_PT.get(cat, cat),
                    "net_amount": net,
                    "abs_amount": abs_amt,
                    "entries_count": cnt,
                    "percent_of_total_abs": percent_of(abs_amt, total_abs),
                    "percent_of_inflows": percent_of(abs_amt, abs(inflows))
                    if inflows != 0
                    else None,
                }
            )
        return {
            "has_data": len(items) > 0,
            "items": items,
            "total_abs": total_abs,
            "financial_inflows": inflows,
            "disclaimer": DISCLAIMER_PT,
        }

    async def trend(
        self,
        actor: User,
        *,
        competence_from: date | None,
        competence_to: date | None,
        store_id: str | None,
        group_by: str = "competence",
    ) -> dict[str, Any]:
        if group_by not in ("competence", "store", "category"):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="group_by invalido. Use competence, store ou category.",
            )
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
        )
        points = await self.repository.trend_by_competence(
            group_store=group_by == "store",
            group_category=group_by == "category",
            **filters,
        )
        return {
            "has_data": len(points) > 0,
            "group_by": group_by,
            "points": points,
            "disclaimer": DISCLAIMER_PT,
        }

    async def list_entries(
        self,
        actor: User,
        *,
        competence_from: date | None,
        competence_to: date | None,
        store_id: str | None,
        category: str | None,
        order_link_status: str | None,
        entry_type: str | None,
        limit: int,
        offset: int,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
            category=category,
            order_link_status=order_link_status,
            entry_type=entry_type,
        )
        limit = max(1, min(limit, 200))
        offset = max(0, offset)
        rows, total = await self.repository.list_entries(
            limit=limit, offset=offset, **filters
        )
        entries = [
            {
                **row,
                "category_label": CATEGORY_LABELS_PT.get(
                    row["normalized_category"], row["normalized_category"]
                ),
            }
            for row in rows
        ]
        return {
            "entries": entries,
            "total": total,
            "limit": limit,
            "offset": offset,
            "has_data": total > 0,
            "disclaimer": DISCLAIMER_PT,
        }

    async def unclassified_summary(
        self,
        actor: User,
        *,
        competence_from: date | None,
        competence_to: date | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        store_ids = await self._resolve_store_ids(actor, store_id)
        filters = self._filters(
            actor,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
        )
        groups = await self.repository.unclassified_groups(**filters)
        total_entries = sum(g["entries_count"] for g in groups)
        net_amount = sum((g["net_amount"] for g in groups), Decimal("0"))
        return {
            "has_data": total_entries > 0,
            "groups": groups,
            "total_entries": total_entries,
            "net_amount": net_amount,
            "disclaimer": DISCLAIMER_PT,
        }
