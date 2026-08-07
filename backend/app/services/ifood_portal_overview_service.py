"""Service consolidado — Visão Geral iFood Portal (Story 4.3).

Reutiliza services de Operação, Financeiro e Cancelamentos — sem fórmulas paralelas.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.user import User
from app.repositories.ifood_portal_overview_repository import IfoodPortalOverviewRepository
from app.repositories.store_repository import StoreRepository
from app.services.ifood_portal_cancellation_analytics_service import (
    IfoodPortalCancellationAnalyticsService,
)
from app.services.ifood_portal_financial_analytics_service import (
    IfoodPortalFinancialAnalyticsService,
)
from app.services.ifood_portal_financial_kpi_formulas import (
    CHANNEL_COST_CATEGORIES,
    channel_cost_percent,
)
from app.services.ifood_portal_operations_analytics_service import (
    IfoodPortalOperationsAnalyticsService,
)
from app.services.ifood_portal_overview_formulas import (
    DISCLAIMER_PT,
    LOW_COVERAGE_PERCENT,
    compare_values,
    iter_months,
    month_label,
    month_ordered_bounds,
    parse_month_bound,
    previous_month_period,
)
from sqlalchemy import and_, case, func, select

from app.models.ifood_portal_financial_entry import IfoodPortalFinancialEntryORM
from app.models.store import StoreORM
from app.services.ifood_portal_financial_kpi_formulas import INFLOW_CATEGORIES


class IfoodPortalOverviewService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.ops = IfoodPortalOperationsAnalyticsService(session)
        self.fin = IfoodPortalFinancialAnalyticsService(session)
        self.canc = IfoodPortalCancellationAnalyticsService(session)
        self.overview_repo = IfoodPortalOverviewRepository(session)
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

    async def _domain_snapshots(
        self,
        actor: User,
        *,
        month_from: date,
        month_to: date,
        store_id: str | None,
    ) -> dict[str, Any]:
        o_from, o_to = month_ordered_bounds(month_from, month_to)
        ops = await self.ops.summary(
            actor,
            ordered_from=o_from,
            ordered_to=o_to,
            store_id=store_id,
        )
        fin = await self.fin.summary(
            actor,
            competence_from=month_from,
            competence_to=month_to,
            store_id=store_id,
        )
        canc = await self.canc.summary(
            actor,
            ordered_from=o_from,
            ordered_to=o_to,
            store_id=store_id,
        )
        return {"ops": ops, "fin": fin, "canc": canc}

    def _ops_block(self, ops: dict[str, Any]) -> dict[str, Any]:
        available = bool(ops.get("has_data"))
        return {
            "available": available,
            "total_orders": ops.get("total_orders", 0),
            "customer_paid_total": ops.get("customer_paid_total") if available else None,
            "ticket_medio": ops.get("ticket_medio"),
            "cancelled_orders": ops.get("cancelled_orders", 0),
            "cancellation_rate_percent": ops.get("cancellation_rate_percent"),
            "promoted_orders": ops.get("promoted_orders", 0),
            "avg_prep_time_seconds": ops.get("avg_prep_time_seconds"),
            "prep_time_coverage": ops.get("prep_time_coverage"),
            "delay_rate_percent": ops.get("delay_rate_percent"),
            "delay_known_orders": ops.get("delay_known_orders", 0),
            "delayed_orders": ops.get("delayed_orders", 0),
        }

    def _fin_block(self, fin: dict[str, Any]) -> dict[str, Any]:
        available = bool(fin.get("has_data"))
        return {
            "available": available,
            "financial_inflows": fin.get("financial_inflows") if available else None,
            "channel_costs_abs": fin.get("channel_costs_abs") if available else None,
            "channel_cost_percent": fin.get("channel_cost_percent"),
            "net_result": fin.get("net_result") if available else None,
            "store_promotions": fin.get("store_promotions") if available else None,
            "ifood_subsidies": fin.get("ifood_subsidies") if available else None,
            "advertising": fin.get("advertising") if available else None,
            "reimbursements": fin.get("reimbursements") if available else None,
            "unclassified_entries_count": fin.get("unclassified_entries_count", 0),
            "entries_count": fin.get("entries_count", 0),
        }

    def _canc_block(self, canc: dict[str, Any]) -> dict[str, Any]:
        available = bool(canc.get("has_data"))
        return {
            "available": available,
            "occurrences_count": canc.get("occurrences_count", 0),
            "distinct_linked_affected_orders": canc.get(
                "distinct_linked_affected_orders", 0
            ),
            "cancellation_rate_percent": canc.get("cancellation_rate_percent"),
            "cancelled_value_total": canc.get("cancelled_value_total") if available else None,
            "contestable_count": canc.get("contestable_count", 0),
            "due_soon_count": canc.get("due_soon_count", 0),
            "expired_count": canc.get("expired_count", 0),
            "unresolved_count": canc.get("unresolved_count", 0),
            "linked_percent": canc.get("linked_percent"),
        }

    async def summary(
        self,
        actor: User,
        *,
        month_from: str | None,
        month_to: str | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(month_from, month_to)
        snap = await self._domain_snapshots(
            actor, month_from=m_from, month_to=m_to, store_id=store_id
        )
        ops, fin, canc = snap["ops"], snap["fin"], snap["canc"]

        prev_from, prev_to = previous_month_period(m_from, m_to)
        prev = await self._domain_snapshots(
            actor, month_from=prev_from, month_to=prev_to, store_id=store_id
        )

        imports = await self.overview_repo.last_imports_bundle(tenant_id=actor.tenant_id)
        err_imports = await self.overview_repo.count_completed_with_errors(
            tenant_id=actor.tenant_id
        )
        store_ids, _tz = await self.ops._resolve_store_ids(actor, store_id)
        fin_store_ids = await self.overview_repo.financial_store_ids(
            tenant_id=actor.tenant_id,
            competence_from=m_from,
            competence_to=m_to,
            store_ids=store_ids,
        )

        has_ops = bool(ops.get("has_data"))
        has_fin = bool(fin.get("has_data"))
        has_canc = bool(canc.get("has_data"))

        delay_cov = None
        if ops.get("total_orders", 0) > 0:
            known = ops.get("delay_known_orders", 0)
            total = ops.get("total_orders", 0)
            delay_cov = {
                "available_count": known,
                "total_count": total,
                "coverage_percentage": (
                    (Decimal(known) / Decimal(total)) * Decimal("100") if total else None
                ),
            }

        return {
            "has_data": has_ops or has_fin or has_canc,
            "month_from": m_from,
            "month_to": m_to,
            "compare_month_from": prev_from,
            "compare_month_to": prev_to,
            "store_id": store_id,
            "disclaimer": DISCLAIMER_PT,
            "operations": self._ops_block(ops),
            "financial": self._fin_block(fin),
            "cancellations": self._canc_block(canc),
            "availability": {
                "has_orders": has_ops,
                "has_financial": has_fin,
                "has_cancellations": has_canc,
                "stores_with_orders": ops.get("stores_with_orders", 0),
                "stores_with_financial": len(fin_store_ids),
                "stores_with_cancellations": canc.get("stores_with_cancellations", 0),
                "first_ordered_at": ops.get("first_ordered_at"),
                "last_ordered_at": ops.get("last_ordered_at"),
                "last_orders_import_at": imports["orders"],
                "last_financial_import_at": imports["financial"],
                "last_cancellations_import_at": imports["cancellations"],
                "imports_completed_with_errors": err_imports,
            },
            "data_quality": {
                "ticket_coverage": ops.get("ticket_coverage"),
                "prep_time_coverage": ops.get("prep_time_coverage"),
                "delay_coverage": delay_cov,
                "linked_cancellations_percent": canc.get("linked_percent"),
                "unclassified_entries_count": fin.get("unclassified_entries_count", 0),
                "imports_completed_with_errors": err_imports,
            },
            "comparisons": {
                "orders": compare_values(
                    ops.get("total_orders") if has_ops else None,
                    prev["ops"].get("total_orders") if prev["ops"].get("has_data") else None,
                ),
                "customer_paid_total": compare_values(
                    ops.get("customer_paid_total") if has_ops else None,
                    prev["ops"].get("customer_paid_total")
                    if prev["ops"].get("has_data")
                    else None,
                ),
                "ticket_medio": compare_values(
                    ops.get("ticket_medio"),
                    prev["ops"].get("ticket_medio"),
                ),
                "net_result": compare_values(
                    fin.get("net_result") if has_fin else None,
                    prev["fin"].get("net_result") if prev["fin"].get("has_data") else None,
                ),
                "channel_costs_abs": compare_values(
                    fin.get("channel_costs_abs") if has_fin else None,
                    prev["fin"].get("channel_costs_abs")
                    if prev["fin"].get("has_data")
                    else None,
                ),
                "operational_cancellation_rate": compare_values(
                    ops.get("cancellation_rate_percent"),
                    prev["ops"].get("cancellation_rate_percent"),
                ),
                "analytical_cancellation_rate": compare_values(
                    canc.get("cancellation_rate_percent"),
                    prev["canc"].get("cancellation_rate_percent"),
                ),
                "cancelled_value_total": compare_values(
                    canc.get("cancelled_value_total") if has_canc else None,
                    prev["canc"].get("cancelled_value_total")
                    if prev["canc"].get("has_data")
                    else None,
                ),
            },
        }

    async def trend(
        self,
        actor: User,
        *,
        month_from: str | None,
        month_to: str | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(month_from, month_to)
        points = []
        for month in iter_months(m_from, m_to):
            snap = await self._domain_snapshots(
                actor, month_from=month, month_to=month, store_id=store_id
            )
            ops, fin, canc = snap["ops"], snap["fin"], snap["canc"]
            points.append(
                {
                    "month": month,
                    "label": month_label(month),
                    "orders_count": ops.get("total_orders", 0),
                    "customer_paid_total": ops.get("customer_paid_total")
                    if ops.get("has_data")
                    else None,
                    "ticket_medio": ops.get("ticket_medio"),
                    "financial_inflows": fin.get("financial_inflows")
                    if fin.get("has_data")
                    else None,
                    "channel_costs_abs": fin.get("channel_costs_abs")
                    if fin.get("has_data")
                    else None,
                    "net_result": fin.get("net_result") if fin.get("has_data") else None,
                    "distinct_linked_affected_orders": canc.get(
                        "distinct_linked_affected_orders", 0
                    ),
                    "analytical_cancellation_rate": canc.get("cancellation_rate_percent"),
                    "cancelled_value_total": canc.get("cancelled_value_total")
                    if canc.get("has_data")
                    else None,
                    "has_orders": bool(ops.get("has_data")),
                    "has_financial": bool(fin.get("has_data")),
                    "has_cancellations": bool(canc.get("has_data")),
                }
            )
        return {
            "has_data": any(
                p["has_orders"] or p["has_financial"] or p["has_cancellations"] for p in points
            ),
            "granularity": "month",
            "points": points,
            "disclaimer": DISCLAIMER_PT,
        }

    async def _financial_by_store(
        self,
        *,
        tenant_id: str,
        month_from: date,
        month_to: date,
        store_ids: list[str] | None,
    ) -> dict[str, dict[str, Any]]:
        clauses = [IfoodPortalFinancialEntryORM.tenant_id == tenant_id]
        clauses.append(IfoodPortalFinancialEntryORM.competence >= month_from)
        clauses.append(IfoodPortalFinancialEntryORM.competence <= month_to)
        if store_ids is not None:
            if not store_ids:
                return {}
            clauses.append(IfoodPortalFinancialEntryORM.store_id.in_(store_ids))
        E = IfoodPortalFinancialEntryORM
        inflow = func.coalesce(
            func.sum(
                case((E.normalized_category.in_(list(INFLOW_CATEGORIES)), E.amount), else_=0)
            ),
            0,
        )
        cost = func.coalesce(
            func.sum(
                case(
                    (
                        E.normalized_category.in_(list(CHANNEL_COST_CATEGORIES)),
                        func.abs(E.amount),
                    ),
                    else_=0,
                )
            ),
            0,
        )
        net = func.coalesce(func.sum(E.amount), 0)
        stmt = (
            select(E.store_id, StoreORM.name, StoreORM.is_active, inflow, cost, net)
            .outerjoin(StoreORM, and_(StoreORM.id == E.store_id, StoreORM.tenant_id == E.tenant_id))
            .where(and_(*clauses))
            .group_by(E.store_id, StoreORM.name, StoreORM.is_active)
        )
        out: dict[str, dict[str, Any]] = {}
        for sid, name, active, inf, cabs, nres in (await self.session.execute(stmt)).all():
            inf_d = Decimal(str(inf))
            cost_d = Decimal(str(cabs))
            out[str(sid)] = {
                "store_name": name,
                "store_is_active": active,
                "financial_inflows": inf_d,
                "channel_costs_abs": cost_d,
                "net_result": Decimal(str(nres)),
                "channel_cost_percent": channel_cost_percent(
                    channel_costs_abs=cost_d,
                    financial_inflows_positive=inf_d if inf_d > 0 else Decimal("0"),
                ),
                "has_financial": True,
            }
        return out

    async def by_store(
        self,
        actor: User,
        *,
        month_from: str | None,
        month_to: str | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(month_from, month_to)
        o_from, o_to = month_ordered_bounds(m_from, m_to)

        ops_rows = await self.ops.by_store(
            actor, ordered_from=o_from, ordered_to=o_to, store_id=store_id
        )
        canc_rows = await self.canc.by_store(
            actor, ordered_from=o_from, ordered_to=o_to, store_id=store_id
        )

        # Resolve store ids via ops service path (404 se store invalida)
        store_ids, _tz = await self.ops._resolve_store_ids(actor, store_id)
        fin_map = await self._financial_by_store(
            tenant_id=actor.tenant_id,
            month_from=m_from,
            month_to=m_to,
            store_ids=store_ids,
        )

        merged: dict[str, dict[str, Any]] = {}
        for row in ops_rows.get("items", []):
            sid = row["store_id"]
            merged[sid] = {
                "store_id": sid,
                "store_name": row.get("store_name"),
                "store_is_active": row.get("store_is_active"),
                "orders_count": row.get("orders_count", 0),
                "volume_share_percent": row.get("volume_share_percent"),
                "customer_paid_total": row.get("customer_paid_total"),
                "ticket_medio": row.get("ticket_medio"),
                "operational_cancellation_rate": row.get("cancellation_rate_percent"),
                "has_orders": True,
                "has_financial": False,
                "has_cancellations": False,
                "net_result": None,
                "channel_costs_abs": None,
                "channel_cost_percent": None,
                "analytical_cancellation_rate": None,
                "cancelled_value_total": None,
                "unresolved_count": 0,
            }
        for row in canc_rows.get("items", []):
            sid = row["store_id"]
            base = merged.setdefault(
                sid,
                {
                    "store_id": sid,
                    "store_name": row.get("store_name"),
                    "store_is_active": row.get("store_is_active"),
                    "orders_count": 0,
                    "volume_share_percent": None,
                    "customer_paid_total": None,
                    "ticket_medio": None,
                    "operational_cancellation_rate": None,
                    "has_orders": False,
                    "has_financial": False,
                    "has_cancellations": False,
                    "net_result": None,
                    "channel_costs_abs": None,
                    "channel_cost_percent": None,
                    "analytical_cancellation_rate": None,
                    "cancelled_value_total": None,
                    "unresolved_count": 0,
                },
            )
            base["has_cancellations"] = True
            base["analytical_cancellation_rate"] = row.get("cancellation_rate_percent")
            base["cancelled_value_total"] = row.get("cancelled_value_total")
            base["unresolved_count"] = row.get("unresolved_count", 0)
            if base.get("store_name") is None:
                base["store_name"] = row.get("store_name")

        for sid, fin in fin_map.items():
            base = merged.setdefault(
                sid,
                {
                    "store_id": sid,
                    "store_name": fin.get("store_name"),
                    "store_is_active": fin.get("store_is_active"),
                    "orders_count": 0,
                    "volume_share_percent": None,
                    "customer_paid_total": None,
                    "ticket_medio": None,
                    "operational_cancellation_rate": None,
                    "has_orders": False,
                    "has_financial": False,
                    "has_cancellations": False,
                    "net_result": None,
                    "channel_costs_abs": None,
                    "channel_cost_percent": None,
                    "analytical_cancellation_rate": None,
                    "cancelled_value_total": None,
                    "unresolved_count": 0,
                },
            )
            base["has_financial"] = True
            base["net_result"] = fin["net_result"]
            base["channel_costs_abs"] = fin["channel_costs_abs"]
            base["channel_cost_percent"] = fin["channel_cost_percent"]
            if base.get("store_name") is None:
                base["store_name"] = fin.get("store_name")
            if base.get("store_is_active") is None:
                base["store_is_active"] = fin.get("store_is_active")

        items = sorted(merged.values(), key=lambda x: x.get("orders_count", 0), reverse=True)
        return {
            "has_data": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }

    async def attention(
        self,
        actor: User,
        *,
        month_from: str | None,
        month_to: str | None,
        store_id: str | None,
    ) -> dict[str, Any]:
        m_from, m_to = self._resolve_months(month_from, month_to)
        snap = await self._domain_snapshots(
            actor, month_from=m_from, month_to=m_to, store_id=store_id
        )
        ops, fin, canc = snap["ops"], snap["fin"], snap["canc"]
        err_imports = await self.overview_repo.count_completed_with_errors(
            tenant_id=actor.tenant_id
        )
        items: list[dict[str, Any]] = []

        expired = canc.get("expired_count", 0)
        if expired > 0:
            items.append(
                {
                    "code": "contest_expired",
                    "title": "Contestacoes vencidas",
                    "description": "Prazos de contestacao ja encerrados (nao implica perda confirmada).",
                    "level": "critical",
                    "count": expired,
                    "link_path": "/ifood/cancelamentos",
                }
            )
        due_soon = canc.get("due_soon_count", 0)
        if due_soon > 0:
            items.append(
                {
                    "code": "contest_due_soon",
                    "title": "Contestacoes com prazo proximo",
                    "description": "Prazos nos proximos 3 dias corridos.",
                    "level": "warning",
                    "count": due_soon,
                    "link_path": "/ifood/cancelamentos",
                }
            )
        unresolved = canc.get("unresolved_count", 0)
        if unresolved > 0:
            items.append(
                {
                    "code": "unresolved_cancellations",
                    "title": "Cancelamentos nao resolvidos",
                    "description": "Ocorrencias sem vinculo exact/time_window.",
                    "level": "warning",
                    "count": unresolved,
                    "link_path": "/ifood/cancelamentos",
                }
            )
        unclassified = fin.get("unclassified_entries_count", 0)
        if unclassified > 0:
            items.append(
                {
                    "code": "unclassified_financial",
                    "title": "Lancamentos nao classificados",
                    "description": "Entradas financeiras ainda sem categoria deterministica.",
                    "level": "warning",
                    "count": unclassified,
                    "link_path": "/ifood/financeiro",
                }
            )
        if err_imports > 0:
            items.append(
                {
                    "code": "imports_with_errors",
                    "title": "Importacoes concluidas com erros",
                    "description": "Arquivos processados com linhas rejeitadas ou avisos.",
                    "level": "warning",
                    "count": err_imports,
                    "link_path": "/ifood/importacoes",
                }
            )
        prep_cov = (ops.get("prep_time_coverage") or {}).get("coverage_percentage")
        if (
            ops.get("has_data")
            and prep_cov is not None
            and Decimal(str(prep_cov)) < LOW_COVERAGE_PERCENT
        ):
            items.append(
                {
                    "code": "low_prep_coverage",
                    "title": "Baixa cobertura de tempo de preparo",
                    "description": f"Menos de {LOW_COVERAGE_PERCENT}% dos pedidos com preparo preenchido.",
                    "level": "info",
                    "count": (ops.get("prep_time_coverage") or {}).get("available_count", 0),
                    "link_path": "/ifood/operacao",
                }
            )
        delay_known = ops.get("delay_known_orders", 0)
        total_orders = ops.get("total_orders", 0)
        if ops.get("has_data") and total_orders > 0:
            delay_pct = (Decimal(delay_known) / Decimal(total_orders)) * Decimal("100")
            if delay_pct < LOW_COVERAGE_PERCENT:
                items.append(
                    {
                        "code": "low_delay_coverage",
                        "title": "Baixa cobertura de atraso",
                        "description": f"Menos de {LOW_COVERAGE_PERCENT}% dos pedidos com informacao de atraso.",
                        "level": "info",
                        "count": delay_known,
                        "link_path": "/ifood/operacao",
                    }
                )

        # Disponibilidade parcial entre stores (deterministico; nivel info).
        by_store = await self.by_store(
            actor, month_from=month_from, month_to=month_to, store_id=store_id
        )
        no_fin = [
            r
            for r in by_store.get("items", [])
            if r.get("has_orders") and not r.get("has_financial")
        ]
        if no_fin:
            items.append(
                {
                    "code": "stores_without_financial",
                    "title": "Stores sem dados financeiros",
                    "description": "Lojas com pedidos no periodo e sem lancamentos de competencia correspondente.",
                    "level": "info",
                    "count": len(no_fin),
                    "link_path": "/ifood/financeiro",
                }
            )
        fin_no_ops = [
            r
            for r in by_store.get("items", [])
            if r.get("has_financial") and not r.get("has_orders")
        ]
        if fin_no_ops:
            items.append(
                {
                    "code": "stores_financial_without_orders",
                    "title": "Stores com financeiro sem pedidos",
                    "description": "Lojas com lancamentos no periodo e sem pedidos no mesmo mes civil.",
                    "level": "info",
                    "count": len(fin_no_ops),
                    "link_path": "/ifood/operacao",
                }
            )

        return {
            "has_data": len(items) > 0,
            "items": items,
            "disclaimer": DISCLAIMER_PT,
        }
