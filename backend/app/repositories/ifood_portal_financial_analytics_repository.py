"""Agregações SQL de lançamentos financeiros iFood Portal (Story 5.2)."""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_financial_entry import (
    IfoodPortalFinancialCategory,
    IfoodPortalFinancialEntryORM,
    IfoodPortalOrderLinkStatus,
)
from app.models.store import StoreORM
from app.services.ifood_portal_financial_kpi_formulas import (
    CHANNEL_COST_CATEGORIES,
    INFLOW_CATEGORIES,
)


class IfoodPortalFinancialAnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _base_filters(
        self,
        *,
        tenant_id: str,
        competence_from: date | None,
        competence_to: date | None,
        store_ids: list[str] | None,
        category: str | None = None,
        order_link_status: str | None = None,
        entry_type: str | None = None,
    ) -> list[Any]:
        clauses: list[Any] = [IfoodPortalFinancialEntryORM.tenant_id == tenant_id]
        if competence_from is not None:
            clauses.append(IfoodPortalFinancialEntryORM.competence >= competence_from)
        if competence_to is not None:
            clauses.append(IfoodPortalFinancialEntryORM.competence <= competence_to)
        if store_ids is not None:
            if len(store_ids) == 0:
                clauses.append(IfoodPortalFinancialEntryORM.store_id == "__none__")
            else:
                clauses.append(IfoodPortalFinancialEntryORM.store_id.in_(store_ids))
        if category:
            clauses.append(IfoodPortalFinancialEntryORM.normalized_category == category)
        if order_link_status:
            clauses.append(IfoodPortalFinancialEntryORM.order_link_status == order_link_status)
        if entry_type:
            clauses.append(IfoodPortalFinancialEntryORM.entry_type == entry_type)
        return clauses

    async def count_entries(self, **filters: Any) -> int:
        clauses = self._base_filters(**filters)
        stmt = select(func.count()).select_from(IfoodPortalFinancialEntryORM).where(and_(*clauses))
        return int((await self.session.execute(stmt)).scalar_one())

    async def sum_by_category(self, **filters: Any) -> dict[str, Decimal]:
        clauses = self._base_filters(**filters)
        stmt = (
            select(
                IfoodPortalFinancialEntryORM.normalized_category,
                func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0),
                func.count(),
            )
            .where(and_(*clauses))
            .group_by(IfoodPortalFinancialEntryORM.normalized_category)
        )
        rows = (await self.session.execute(stmt)).all()
        return {str(cat): Decimal(str(total)) for cat, total, _cnt in rows}

    async def counts_by_category(self, **filters: Any) -> dict[str, int]:
        clauses = self._base_filters(**filters)
        stmt = (
            select(
                IfoodPortalFinancialEntryORM.normalized_category,
                func.count(),
            )
            .where(and_(*clauses))
            .group_by(IfoodPortalFinancialEntryORM.normalized_category)
        )
        rows = (await self.session.execute(stmt)).all()
        return {str(cat): int(cnt) for cat, cnt in rows}

    async def abs_sum_for_categories(
        self, *, categories: frozenset[str], **filters: Any
    ) -> Decimal:
        clauses = self._base_filters(**filters)
        clauses.append(IfoodPortalFinancialEntryORM.normalized_category.in_(list(categories)))
        stmt = select(
            func.coalesce(
                func.sum(func.abs(IfoodPortalFinancialEntryORM.amount)),
                0,
            )
        ).where(and_(*clauses))
        return Decimal(str((await self.session.execute(stmt)).scalar_one()))

    async def positive_inflow_sum(self, **filters: Any) -> Decimal:
        clauses = self._base_filters(**filters)
        clauses.append(
            IfoodPortalFinancialEntryORM.normalized_category.in_(list(INFLOW_CATEGORIES))
        )
        clauses.append(IfoodPortalFinancialEntryORM.amount > 0)
        stmt = select(
            func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0)
        ).where(and_(*clauses))
        return Decimal(str((await self.session.execute(stmt)).scalar_one()))

    async def net_sum(self, **filters: Any) -> Decimal:
        clauses = self._base_filters(**filters)
        stmt = select(
            func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0)
        ).where(and_(*clauses))
        return Decimal(str((await self.session.execute(stmt)).scalar_one()))

    async def related_orders_count(self, **filters: Any) -> int:
        clauses = self._base_filters(**filters)
        clauses.append(
            IfoodPortalFinancialEntryORM.order_link_status == IfoodPortalOrderLinkStatus.LINKED
        )
        stmt = select(
            func.count(func.distinct(IfoodPortalFinancialEntryORM.ifood_portal_order_id))
        ).where(
            and_(*clauses),
            IfoodPortalFinancialEntryORM.ifood_portal_order_id.is_not(None),
        )
        return int((await self.session.execute(stmt)).scalar_one() or 0)

    async def orphan_entries_count(self, **filters: Any) -> int:
        clauses = self._base_filters(**filters)
        clauses.append(
            IfoodPortalFinancialEntryORM.order_link_status.in_(
                [
                    IfoodPortalOrderLinkStatus.NO_ORDER_REFERENCE,
                    IfoodPortalOrderLinkStatus.ORDER_NOT_FOUND,
                ]
            )
        )
        stmt = select(func.count()).select_from(IfoodPortalFinancialEntryORM).where(and_(*clauses))
        return int((await self.session.execute(stmt)).scalar_one())

    async def composition_rows(self, **filters: Any) -> list[tuple[str, Decimal, Decimal, int]]:
        clauses = self._base_filters(**filters)
        stmt = (
            select(
                IfoodPortalFinancialEntryORM.normalized_category,
                func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0),
                func.coalesce(func.sum(func.abs(IfoodPortalFinancialEntryORM.amount)), 0),
                func.count(),
            )
            .where(and_(*clauses))
            .group_by(IfoodPortalFinancialEntryORM.normalized_category)
            .order_by(func.sum(func.abs(IfoodPortalFinancialEntryORM.amount)).desc())
        )
        return [
            (str(cat), Decimal(str(net)), Decimal(str(abs_amt)), int(cnt))
            for cat, net, abs_amt, cnt in (await self.session.execute(stmt)).all()
        ]

    async def trend_by_competence(
        self,
        *,
        group_store: bool = False,
        group_category: bool = False,
        **filters: Any,
    ) -> list[dict[str, Any]]:
        clauses = self._base_filters(**filters)
        cols: list[Any] = [IfoodPortalFinancialEntryORM.competence]
        if group_store:
            cols.append(IfoodPortalFinancialEntryORM.store_id)
        if group_category:
            cols.append(IfoodPortalFinancialEntryORM.normalized_category)

        inflow_sum = func.coalesce(
            func.sum(
                case(
                    (
                        IfoodPortalFinancialEntryORM.normalized_category.in_(
                            list(INFLOW_CATEGORIES)
                        ),
                        IfoodPortalFinancialEntryORM.amount,
                    ),
                    else_=0,
                )
            ),
            0,
        )
        cost_abs = func.coalesce(
            func.sum(
                case(
                    (
                        IfoodPortalFinancialEntryORM.normalized_category.in_(
                            list(CHANNEL_COST_CATEGORIES)
                        ),
                        func.abs(IfoodPortalFinancialEntryORM.amount),
                    ),
                    else_=0,
                )
            ),
            0,
        )
        subsidy_sum = func.coalesce(
            func.sum(
                case(
                    (
                        IfoodPortalFinancialEntryORM.normalized_category
                        == IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
                        IfoodPortalFinancialEntryORM.amount,
                    ),
                    else_=0,
                )
            ),
            0,
        )
        net = func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0)
        cnt = func.count()

        stmt = (
            select(*cols, inflow_sum, cost_abs, subsidy_sum, net, cnt)
            .where(and_(*clauses))
            .group_by(*cols)
            .order_by(IfoodPortalFinancialEntryORM.competence.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        out: list[dict[str, Any]] = []
        for row in rows:
            idx = 0
            competence = row[idx]
            idx += 1
            store_id = None
            category = None
            if group_store:
                store_id = row[idx]
                idx += 1
            if group_category:
                category = row[idx]
                idx += 1
            out.append(
                {
                    "competence": competence,
                    "store_id": store_id,
                    "category": category,
                    "financial_inflows": Decimal(str(row[idx])),
                    "channel_costs_abs": Decimal(str(row[idx + 1])),
                    "ifood_subsidies": Decimal(str(row[idx + 2])),
                    "net_result": Decimal(str(row[idx + 3])),
                    "entries_count": int(row[idx + 4]),
                }
            )
        return out

    async def list_entries(
        self,
        *,
        limit: int,
        offset: int,
        **filters: Any,
    ) -> tuple[list[dict[str, Any]], int]:
        clauses = self._base_filters(**filters)
        count_stmt = (
            select(func.count()).select_from(IfoodPortalFinancialEntryORM).where(and_(*clauses))
        )
        total = int((await self.session.execute(count_stmt)).scalar_one())

        stmt = (
            select(IfoodPortalFinancialEntryORM, StoreORM.name)
            .outerjoin(
                StoreORM,
                and_(
                    StoreORM.id == IfoodPortalFinancialEntryORM.store_id,
                    StoreORM.tenant_id == IfoodPortalFinancialEntryORM.tenant_id,
                ),
            )
            .where(and_(*clauses))
            .order_by(
                IfoodPortalFinancialEntryORM.competence.desc(),
                IfoodPortalFinancialEntryORM.source_row_number.asc(),
            )
            .limit(limit)
            .offset(offset)
        )
        rows = (await self.session.execute(stmt)).all()
        items: list[dict[str, Any]] = []
        for entry, store_name in rows:
            items.append(
                {
                    "id": entry.id,
                    "competence": entry.competence,
                    "store_id": entry.store_id,
                    "store_name": store_name,
                    "ifood_order_uuid": entry.ifood_order_uuid,
                    "ifood_order_short_id": entry.ifood_order_short_id,
                    "trigger_event": entry.trigger_event,
                    "entry_type": entry.entry_type,
                    "entry_description": entry.entry_description,
                    "normalized_category": entry.normalized_category,
                    "amount": entry.amount,
                    "order_link_status": entry.order_link_status,
                    "import_id": entry.import_id,
                    "event_date": entry.event_date,
                    "accrual_period_start": entry.accrual_period_start,
                    "accrual_period_end": entry.accrual_period_end,
                }
            )
        return items, total

    async def unclassified_groups(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._base_filters(**filters)
        clauses.append(
            IfoodPortalFinancialEntryORM.normalized_category
            == IfoodPortalFinancialCategory.UNCLASSIFIED
        )
        stmt = (
            select(
                IfoodPortalFinancialEntryORM.entry_description,
                IfoodPortalFinancialEntryORM.entry_type,
                func.count(),
                func.coalesce(func.sum(IfoodPortalFinancialEntryORM.amount), 0),
                func.min(IfoodPortalFinancialEntryORM.competence),
                func.max(IfoodPortalFinancialEntryORM.competence),
            )
            .where(and_(*clauses))
            .group_by(
                IfoodPortalFinancialEntryORM.entry_description,
                IfoodPortalFinancialEntryORM.entry_type,
            )
            .order_by(func.count().desc())
            .limit(200)
        )
        return [
            {
                "entry_description": desc,
                "entry_type": etype,
                "entries_count": int(cnt),
                "net_amount": Decimal(str(net)),
                "first_competence": first,
                "last_competence": last,
            }
            for desc, etype, cnt, net, first, last in (await self.session.execute(stmt)).all()
        ]
