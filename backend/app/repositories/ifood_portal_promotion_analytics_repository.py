"""Agregações SQL — promoções iFood Portal (Story 8.1).

Pedidos: ifood_portal_orders (ordered_at).
Financeiro: categorias store_promotion / ifood_subsidy (competence) — separado.
"""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_financial_entry import (
    IfoodPortalFinancialCategory,
    IfoodPortalFinancialEntryORM,
)
from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.services.ifood_portal_promotion_formulas import STATUS_CANCELLED


class IfoodPortalPromotionAnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _promo_case(self):
        O = IfoodPortalOrderORM
        return case(
            (
                or_(
                    O.store_promotion_value > 0,
                    O.ifood_promotion_value > 0,
                    O.network_promotion_value > 0,
                ),
                1,
            ),
            else_=0,
        )

    def _promo_known_case(self):
        O = IfoodPortalOrderORM
        return case(
            (
                or_(
                    O.store_promotion_value.is_not(None),
                    O.ifood_promotion_value.is_not(None),
                    O.network_promotion_value.is_not(None),
                ),
                1,
            ),
            else_=0,
        )

    def _non_promoted_known_case(self):
        """Conhecido e nenhum valor > 0."""
        O = IfoodPortalOrderORM
        known = or_(
            O.store_promotion_value.is_not(None),
            O.ifood_promotion_value.is_not(None),
            O.network_promotion_value.is_not(None),
        )
        promoted = or_(
            O.store_promotion_value > 0,
            O.ifood_promotion_value > 0,
            O.network_promotion_value > 0,
        )
        return case((and_(known, ~promoted), 1), else_=0)

    def _cancelled_case(self):
        O = IfoodPortalOrderORM
        return case((O.status.in_(list(STATUS_CANCELLED)), 1), else_=0)

    def _delayed_case(self):
        O = IfoodPortalOrderORM
        return case((O.delivery_delay_seconds > 0, 1), else_=0)

    def _delay_known_case(self):
        O = IfoodPortalOrderORM
        return case((O.delivery_delay_seconds.is_not(None), 1), else_=0)

    def _order_clauses(
        self,
        *,
        tenant_id: str,
        ordered_from: datetime | None,
        ordered_to: datetime | None,
        store_ids: list[str] | None,
        status: str | None = None,
        is_promoted: bool | None = None,
        sales_channel: str | None = None,
        logistics_product: str | None = None,
    ) -> list[Any]:
        O = IfoodPortalOrderORM
        clauses: list[Any] = [O.tenant_id == tenant_id]
        if ordered_from is not None:
            clauses.append(O.ordered_at >= ordered_from)
        if ordered_to is not None:
            clauses.append(O.ordered_at <= ordered_to)
        if store_ids is not None:
            if not store_ids:
                clauses.append(O.store_id == "__none__")
            else:
                clauses.append(O.store_id.in_(store_ids))
        if status:
            clauses.append(O.status == status)
        if sales_channel:
            clauses.append(O.sales_channel == sales_channel)
        if logistics_product:
            clauses.append(O.logistics_product == logistics_product)
        if is_promoted is True:
            clauses.append(
                or_(
                    O.store_promotion_value > 0,
                    O.ifood_promotion_value > 0,
                    O.network_promotion_value > 0,
                )
            )
        elif is_promoted is False:
            known = or_(
                O.store_promotion_value.is_not(None),
                O.ifood_promotion_value.is_not(None),
                O.network_promotion_value.is_not(None),
            )
            promoted = or_(
                O.store_promotion_value > 0,
                O.ifood_promotion_value > 0,
                O.network_promotion_value > 0,
            )
            clauses.append(and_(known, ~promoted))
        return clauses

    def _fin_clauses(
        self,
        *,
        tenant_id: str,
        competence_from: date | None,
        competence_to: date | None,
        store_ids: list[str] | None,
        categories: list[str] | None = None,
    ) -> list[Any]:
        E = IfoodPortalFinancialEntryORM
        clauses: list[Any] = [E.tenant_id == tenant_id]
        if competence_from is not None:
            clauses.append(E.competence >= competence_from)
        if competence_to is not None:
            clauses.append(E.competence <= competence_to)
        if store_ids is not None:
            if not store_ids:
                clauses.append(E.store_id == "__none__")
            else:
                clauses.append(E.store_id.in_(store_ids))
        if categories:
            clauses.append(E.normalized_category.in_(categories))
        return clauses

    async def field_coverage(self, **filters: Any) -> dict[str, Any]:
        clauses = self._order_clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = select(
            func.count(O.id),
            func.sum(self._promo_known_case()),
            func.sum(case((O.store_promotion_value.is_not(None), 1), else_=0)),
            func.sum(case((O.ifood_promotion_value.is_not(None), 1), else_=0)),
            func.sum(case((O.network_promotion_value.is_not(None), 1), else_=0)),
            func.sum(self._promo_case()),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        total = int(row[0] or 0)

        def pack(filled: int, *, origin: str, unit: str | None, note: str) -> dict[str, Any]:
            f = int(filled or 0)
            pct = (Decimal(f) / Decimal(total) * Decimal("100")) if total else None
            return {
                "available": f > 0,
                "filled_count": f,
                "total_count": total,
                "coverage_percentage": pct,
                "origin": origin,
                "unit": unit,
                "note": note,
            }

        return {
            "total_orders": total,
            "promotional_indicator": pack(
                row[1],
                origin="orders",
                unit=None,
                note="Derivado: ao menos um valor promocional nao-null (conhecido).",
            ),
            "store_promotion_value": pack(
                row[2],
                origin="orders",
                unit="BRL",
                note="Valor promocional atribuido a loja no relatorio de pedidos.",
            ),
            "ifood_promotion_value": pack(
                row[3],
                origin="orders",
                unit="BRL",
                note="Valor promocional atribuido ao iFood no relatorio de pedidos.",
            ),
            "network_promotion_value": pack(
                row[4],
                origin="orders",
                unit="BRL",
                note="Incentivo da rede; entra na regra is_promoted da Operacao.",
            ),
            "promoted_orders_signal": pack(
                row[5],
                origin="orders",
                unit=None,
                note="Pedidos com algum valor promocional > 0.",
            ),
            "promotion_type": pack(
                0,
                origin="orders",
                unit=None,
                note="Campo tipo/campanha/cupom nao persistido no modelo atual.",
            ),
            "campaign": pack(
                0, origin="orders", unit=None, note="Nao persistido."
            ),
            "coupon": pack(0, origin="orders", unit=None, note="Nao persistido."),
            "mechanism": pack(
                0, origin="orders", unit=None, note="Nao persistido."
            ),
        }

    async def summary_orders(self, **filters: Any) -> dict[str, Any]:
        clauses = self._order_clauses(**filters)
        O = IfoodPortalOrderORM
        promo = self._promo_case()
        known = self._promo_known_case()
        non_promo = self._non_promoted_known_case()
        stmt = select(
            func.count(O.id),
            func.sum(promo),
            func.sum(known),
            func.sum(non_promo),
            func.coalesce(
                func.sum(case((O.store_promotion_value.is_not(None), O.store_promotion_value), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(case((O.ifood_promotion_value.is_not(None), O.ifood_promotion_value), else_=0)),
                0,
            ),
            func.coalesce(
                func.sum(
                    case((O.network_promotion_value.is_not(None), O.network_promotion_value), else_=0)
                ),
                0,
            ),
            func.coalesce(func.sum(case((promo == 1, O.customer_paid_total), else_=0)), 0),
            func.sum(case((and_(promo == 1, O.customer_paid_total.is_not(None)), 1), else_=0)),
            func.coalesce(func.sum(case((non_promo == 1, O.customer_paid_total), else_=0)), 0),
            func.sum(
                case((and_(non_promo == 1, O.customer_paid_total.is_not(None)), 1), else_=0)
            ),
            func.count(func.distinct(case((promo == 1, O.store_id), else_=None))),
            func.min(O.ordered_at),
            func.max(O.ordered_at),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "total_orders": int(row[0] or 0),
            "promoted_orders": int(row[1] or 0),
            "promo_known_orders": int(row[2] or 0),
            "non_promoted_known_orders": int(row[3] or 0),
            "store_promo_sum": Decimal(str(row[4])),
            "ifood_promo_sum": Decimal(str(row[5])),
            "network_promo_sum": Decimal(str(row[6])),
            "promoted_paid_sum": Decimal(str(row[7])),
            "promoted_paid_count": int(row[8] or 0),
            "non_promoted_paid_sum": Decimal(str(row[9])),
            "non_promoted_paid_count": int(row[10] or 0),
            "stores_with_promotions": int(row[11] or 0),
            "first_ordered_at": row[12],
            "last_ordered_at": row[13],
        }

    async def financial_promo_summary(
        self,
        *,
        tenant_id: str,
        competence_from: date | None,
        competence_to: date | None,
        store_ids: list[str] | None,
    ) -> dict[str, Any]:
        cats = [
            IfoodPortalFinancialCategory.STORE_PROMOTION,
            IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
        ]
        clauses = self._fin_clauses(
            tenant_id=tenant_id,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
            categories=cats,
        )
        E = IfoodPortalFinancialEntryORM
        stmt = select(
            E.normalized_category,
            func.count(E.id),
            func.coalesce(func.sum(E.amount), 0),
            func.coalesce(func.sum(func.abs(E.amount)), 0),
            func.count(func.distinct(E.store_id)),
        ).where(and_(*clauses)).group_by(E.normalized_category)
        by_cat: dict[str, dict[str, Any]] = {}
        for cat, cnt, net, abs_s, stores in (await self.session.execute(stmt)).all():
            by_cat[str(cat)] = {
                "entries_count": int(cnt),
                "net_amount": Decimal(str(net)),
                "abs_amount": Decimal(str(abs_s)),
                "stores_count": int(stores or 0),
            }
        store_p = by_cat.get(
            IfoodPortalFinancialCategory.STORE_PROMOTION,
            {
                "entries_count": 0,
                "net_amount": Decimal("0"),
                "abs_amount": Decimal("0"),
                "stores_count": 0,
            },
        )
        ifood_s = by_cat.get(
            IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
            {
                "entries_count": 0,
                "net_amount": Decimal("0"),
                "abs_amount": Decimal("0"),
                "stores_count": 0,
            },
        )
        total_entries = store_p["entries_count"] + ifood_s["entries_count"]
        return {
            "available": total_entries > 0,
            "store_promotion": store_p,
            "ifood_subsidy": ifood_s,
            "entries_count": total_entries,
        }

    async def by_store_orders(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._order_clauses(**filters)
        O = IfoodPortalOrderORM
        promo = self._promo_case()
        non_promo = self._non_promoted_known_case()
        known = self._promo_known_case()
        stmt = (
            select(
                O.store_id,
                StoreORM.name,
                StoreORM.is_active,
                func.count(O.id),
                func.sum(promo),
                func.sum(known),
                func.coalesce(
                    func.sum(
                        case((O.store_promotion_value.is_not(None), O.store_promotion_value), else_=0)
                    ),
                    0,
                ),
                func.coalesce(
                    func.sum(
                        case((O.ifood_promotion_value.is_not(None), O.ifood_promotion_value), else_=0)
                    ),
                    0,
                ),
                func.coalesce(func.sum(case((promo == 1, O.customer_paid_total), else_=0)), 0),
                func.sum(case((and_(promo == 1, O.customer_paid_total.is_not(None)), 1), else_=0)),
                func.coalesce(func.sum(case((non_promo == 1, O.customer_paid_total), else_=0)), 0),
                func.sum(
                    case((and_(non_promo == 1, O.customer_paid_total.is_not(None)), 1), else_=0)
                ),
            )
            .outerjoin(
                StoreORM,
                and_(StoreORM.id == O.store_id, StoreORM.tenant_id == O.tenant_id),
            )
            .where(and_(*clauses))
            .group_by(O.store_id, StoreORM.name, StoreORM.is_active)
            .order_by(func.count(O.id).desc())
        )
        return [
            {
                "store_id": sid,
                "store_name": name,
                "store_is_active": active,
                "orders_count": int(cnt),
                "promoted_orders": int(prom or 0),
                "promo_known_orders": int(kn or 0),
                "store_promo_sum": Decimal(str(sp)),
                "ifood_promo_sum": Decimal(str(ip)),
                "promoted_paid_sum": Decimal(str(pps)),
                "promoted_paid_count": int(ppc or 0),
                "non_promoted_paid_sum": Decimal(str(nps)),
                "non_promoted_paid_count": int(npc or 0),
            }
            for sid, name, active, cnt, prom, kn, sp, ip, pps, ppc, nps, npc in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def by_store_financial(
        self,
        *,
        tenant_id: str,
        competence_from: date | None,
        competence_to: date | None,
        store_ids: list[str] | None,
    ) -> dict[str, dict[str, Any]]:
        cats = [
            IfoodPortalFinancialCategory.STORE_PROMOTION,
            IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
        ]
        clauses = self._fin_clauses(
            tenant_id=tenant_id,
            competence_from=competence_from,
            competence_to=competence_to,
            store_ids=store_ids,
            categories=cats,
        )
        E = IfoodPortalFinancialEntryORM
        stmt = (
            select(
                E.store_id,
                E.normalized_category,
                func.count(E.id),
                func.coalesce(func.sum(E.amount), 0),
            )
            .where(and_(*clauses))
            .group_by(E.store_id, E.normalized_category)
        )
        out: dict[str, dict[str, Any]] = {}
        for sid, cat, cnt, net in (await self.session.execute(stmt)).all():
            key = str(sid)
            base = out.setdefault(
                key,
                {
                    "store_promotion_net": Decimal("0"),
                    "store_promotion_count": 0,
                    "ifood_subsidy_net": Decimal("0"),
                    "ifood_subsidy_count": 0,
                    "has_financial": True,
                },
            )
            if cat == IfoodPortalFinancialCategory.STORE_PROMOTION:
                base["store_promotion_net"] = Decimal(str(net))
                base["store_promotion_count"] = int(cnt)
            else:
                base["ifood_subsidy_net"] = Decimal(str(net))
                base["ifood_subsidy_count"] = int(cnt)
        return out

    async def comparison_group(self, *, promoted: bool, **filters: Any) -> dict[str, Any]:
        f = {**filters, "is_promoted": promoted}
        clauses = self._order_clauses(**f)
        O = IfoodPortalOrderORM
        stmt = select(
            func.count(O.id),
            func.coalesce(func.sum(O.customer_paid_total), 0),
            func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
            func.coalesce(func.sum(O.items_value), 0),
            func.sum(self._cancelled_case()),
            func.avg(O.prep_time_seconds),
            func.sum(case((O.prep_time_seconds.is_not(None), 1), else_=0)),
            func.sum(self._delayed_case()),
            func.sum(self._delay_known_case()),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "orders_count": int(row[0] or 0),
            "customer_paid_total": Decimal(str(row[1])),
            "paid_count": int(row[2] or 0),
            "items_value_total": Decimal(str(row[3])),
            "cancelled_orders": int(row[4] or 0),
            "avg_prep_time_seconds": Decimal(str(row[5])) if row[5] is not None else None,
            "prep_available": int(row[6] or 0),
            "delayed_orders": int(row[7] or 0),
            "delay_known_orders": int(row[8] or 0),
        }

    async def by_hour(self, *, tz_name: str, **filters: Any) -> list[dict[str, Any]]:
        from zoneinfo import ZoneInfo

        clauses = self._order_clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = select(
            O.ordered_at,
            O.store_promotion_value,
            O.ifood_promotion_value,
            O.network_promotion_value,
            O.customer_paid_total,
        ).where(and_(*clauses))
        tz = ZoneInfo(tz_name)
        buckets: dict[int, dict[str, Any]] = {
            h: {
                "orders": 0,
                "promoted": 0,
                "store_sum": Decimal("0"),
                "ifood_sum": Decimal("0"),
                "prom_paid": Decimal("0"),
                "prom_paid_n": 0,
                "non_paid": Decimal("0"),
                "non_paid_n": 0,
            }
            for h in range(24)
        }
        for ordered_at, store, ifood, network, paid in (await self.session.execute(stmt)).all():
            local = ordered_at.astimezone(tz) if ordered_at.tzinfo else ordered_at.replace(tzinfo=tz)
            h = local.hour
            b = buckets[h]
            b["orders"] += 1
            promoted = any(v is not None and Decimal(str(v)) > 0 for v in (store, ifood, network))
            known = store is not None or ifood is not None or network is not None
            if promoted:
                b["promoted"] += 1
                if store is not None:
                    b["store_sum"] += Decimal(str(store))
                if ifood is not None:
                    b["ifood_sum"] += Decimal(str(ifood))
                if paid is not None:
                    b["prom_paid"] += Decimal(str(paid))
                    b["prom_paid_n"] += 1
            elif known and paid is not None:
                b["non_paid"] += Decimal(str(paid))
                b["non_paid_n"] += 1
        return [{"hour": h, **buckets[h]} for h in range(24)]

    async def by_weekday(self, *, tz_name: str, **filters: Any) -> list[dict[str, Any]]:
        from zoneinfo import ZoneInfo

        clauses = self._order_clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = select(
            O.ordered_at,
            O.store_promotion_value,
            O.ifood_promotion_value,
            O.network_promotion_value,
            O.customer_paid_total,
        ).where(and_(*clauses))
        tz = ZoneInfo(tz_name)
        buckets: dict[int, dict[str, Any]] = {
            i: {
                "orders": 0,
                "promoted": 0,
                "store_sum": Decimal("0"),
                "ifood_sum": Decimal("0"),
                "prom_paid": Decimal("0"),
                "prom_paid_n": 0,
                "non_paid": Decimal("0"),
                "non_paid_n": 0,
            }
            for i in range(7)
        }
        for ordered_at, store, ifood, network, paid in (await self.session.execute(stmt)).all():
            local = ordered_at.astimezone(tz) if ordered_at.tzinfo else ordered_at.replace(tzinfo=tz)
            w = local.weekday()
            b = buckets[w]
            b["orders"] += 1
            promoted = any(v is not None and Decimal(str(v)) > 0 for v in (store, ifood, network))
            known = store is not None or ifood is not None or network is not None
            if promoted:
                b["promoted"] += 1
                if store is not None:
                    b["store_sum"] += Decimal(str(store))
                if ifood is not None:
                    b["ifood_sum"] += Decimal(str(ifood))
                if paid is not None:
                    b["prom_paid"] += Decimal(str(paid))
                    b["prom_paid_n"] += 1
            elif known and paid is not None:
                b["non_paid"] += Decimal(str(paid))
                b["non_paid_n"] += 1
        return [{"weekday": i, **buckets[i]} for i in range(7)]

    async def list_orders(
        self, *, limit: int, offset: int, **filters: Any
    ) -> tuple[int, list[dict[str, Any]]]:
        clauses = self._order_clauses(**filters)
        O = IfoodPortalOrderORM
        total = int(
            (
                await self.session.execute(select(func.count(O.id)).where(and_(*clauses)))
            ).scalar_one()
            or 0
        )
        stmt = (
            select(O, StoreORM.name)
            .outerjoin(
                StoreORM,
                and_(StoreORM.id == O.store_id, StoreORM.tenant_id == O.tenant_id),
            )
            .where(and_(*clauses))
            .order_by(O.ordered_at.desc())
            .limit(limit)
            .offset(offset)
        )
        items = []
        for row, store_name in (await self.session.execute(stmt)).all():
            promoted = any(
                v is not None and Decimal(str(v)) > 0
                for v in (
                    row.store_promotion_value,
                    row.ifood_promotion_value,
                    row.network_promotion_value,
                )
            )
            items.append(
                {
                    "id": row.id,
                    "ordered_at": row.ordered_at,
                    "store_id": row.store_id,
                    "store_name": store_name,
                    "ifood_order_uuid": row.ifood_order_uuid,
                    "ifood_order_short_id": row.ifood_order_short_id,
                    "status": row.status,
                    "items_value": row.items_value,
                    "customer_paid_total": row.customer_paid_total,
                    "store_promotion_value": row.store_promotion_value,
                    "ifood_promotion_value": row.ifood_promotion_value,
                    "network_promotion_value": row.network_promotion_value,
                    "is_promoted": promoted,
                    "payment_method": row.payment_method,
                    "delivery_type": row.delivery_type,
                    "last_import_id": row.last_import_id,
                }
            )
        return total, items

    async def tenant_has_promo_signals(self, *, tenant_id: str) -> bool:
        O = IfoodPortalOrderORM
        order_sig = await self.session.execute(
            select(func.count(O.id)).where(
                and_(
                    O.tenant_id == tenant_id,
                    or_(
                        O.store_promotion_value.is_not(None),
                        O.ifood_promotion_value.is_not(None),
                        O.network_promotion_value.is_not(None),
                    ),
                )
            )
        )
        if int(order_sig.scalar_one() or 0) > 0:
            return True
        E = IfoodPortalFinancialEntryORM
        fin_sig = await self.session.execute(
            select(func.count(E.id)).where(
                and_(
                    E.tenant_id == tenant_id,
                    E.normalized_category.in_(
                        [
                            IfoodPortalFinancialCategory.STORE_PROMOTION,
                            IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
                        ]
                    ),
                )
            )
        )
        return int(fin_sig.scalar_one() or 0) > 0
