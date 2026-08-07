"""Agregações SQL — operação iFood Portal (Story 4.2). Dimensão: ordered_at."""

from __future__ import annotations

from datetime import datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import and_, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.ifood_portal_order import IfoodPortalOrderORM
from app.models.store import StoreORM
from app.services.ifood_portal_operations_formulas import STATUS_CANCELLED, STATUS_COMPLETED


class IfoodPortalOperationsAnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    def _clauses(
        self,
        *,
        tenant_id: str,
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
        weekday: int | None = None,
        hour_from: int | None = None,
        hour_to: int | None = None,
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
        if status:
            clauses.append(O.status == status)
        if sales_channel:
            if sales_channel == "__none__":
                clauses.append(or_(O.sales_channel.is_(None), O.sales_channel == ""))
            else:
                clauses.append(O.sales_channel == sales_channel)
        if delivery_type:
            clauses.append(O.delivery_type == delivery_type)
        if logistics_product:
            clauses.append(O.logistics_product == logistics_product)
        if payment_method:
            if payment_method == "__none__":
                clauses.append(or_(O.payment_method.is_(None), O.payment_method == ""))
            else:
                clauses.append(O.payment_method == payment_method)
        if is_promoted is True:
            clauses.append(
                or_(
                    O.store_promotion_value > 0,
                    O.ifood_promotion_value > 0,
                    O.network_promotion_value > 0,
                )
            )
        elif is_promoted is False:
            clauses.append(
                and_(
                    or_(O.store_promotion_value.is_(None), O.store_promotion_value <= 0),
                    or_(O.ifood_promotion_value.is_(None), O.ifood_promotion_value <= 0),
                    or_(O.network_promotion_value.is_(None), O.network_promotion_value <= 0),
                )
            )
        if is_cancelled is True:
            clauses.append(O.status.in_(list(STATUS_CANCELLED)))
        elif is_cancelled is False:
            clauses.append(~O.status.in_(list(STATUS_CANCELLED)))
        # weekday/hour filters applied in service for portability when needed
        _ = weekday, hour_from, hour_to
        return clauses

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

    def _cancelled_case(self):
        O = IfoodPortalOrderORM
        return case((O.status.in_(list(STATUS_CANCELLED)), 1), else_=0)

    def _completed_case(self):
        O = IfoodPortalOrderORM
        return case((O.status == STATUS_COMPLETED, 1), else_=0)

    def _delayed_case(self):
        O = IfoodPortalOrderORM
        return case((O.delivery_delay_seconds > 0, 1), else_=0)

    def _delay_known_case(self):
        O = IfoodPortalOrderORM
        return case((O.delivery_delay_seconds.is_not(None), 1), else_=0)

    async def summary_counts(self, **filters: Any) -> dict[str, Any]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = select(
            func.count(O.id),
            func.coalesce(func.sum(O.items_value), 0),
            func.coalesce(func.sum(O.customer_paid_total), 0),
            func.sum(self._completed_case()),
            func.sum(self._cancelled_case()),
            func.sum(self._promo_case()),
            func.coalesce(func.sum(O.store_promotion_value), 0),
            func.coalesce(func.sum(O.ifood_promotion_value), 0),
            func.sum(
                case(
                    (
                        and_(
                            O.delivery_type.is_not(None),
                            ~func.upper(O.delivery_type).like("%RETIRADA%"),
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (
                        and_(
                            O.delivery_type.is_not(None),
                            func.upper(O.delivery_type).like("%RETIRADA%"),
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (
                        and_(
                            O.logistics_product.is_not(None),
                            func.upper(O.logistics_product).like("%PROPRIA%"),
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            func.sum(
                case(
                    (
                        and_(
                            O.logistics_product.is_not(None),
                            ~func.upper(O.logistics_product).like("%PROPRIA%"),
                        ),
                        1,
                    ),
                    else_=0,
                )
            ),
            func.avg(O.prep_time_seconds),
            func.sum(case((O.prep_time_seconds.is_not(None), 1), else_=0)),
            func.avg(O.actual_delivery_seconds),
            func.sum(case((O.actual_delivery_seconds.is_not(None), 1), else_=0)),
            func.sum(self._delayed_case()),
            func.sum(self._delay_known_case()),
            func.count(func.distinct(O.store_id)),
            func.min(O.ordered_at),
            func.max(O.ordered_at),
            func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
            func.coalesce(func.sum(O.network_promotion_value), 0),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "total_orders": int(row[0] or 0),
            "items_value_total": Decimal(str(row[1])),
            "customer_paid_total": Decimal(str(row[2])),
            "completed_orders": int(row[3] or 0),
            "cancelled_orders": int(row[4] or 0),
            "promoted_orders": int(row[5] or 0),
            "store_promotion_total": Decimal(str(row[6])),
            "ifood_promotion_total": Decimal(str(row[7])),
            "delivery_orders": int(row[8] or 0),
            "pickup_orders": int(row[9] or 0),
            "own_delivery_orders": int(row[10] or 0),
            "ifood_logistics_orders": int(row[11] or 0),
            "avg_prep_time_seconds": Decimal(str(row[12])) if row[12] is not None else None,
            "prep_available": int(row[13] or 0),
            "avg_actual_delivery_seconds": Decimal(str(row[14])) if row[14] is not None else None,
            "delivery_time_available": int(row[15] or 0),
            "delayed_orders": int(row[16] or 0),
            "delay_known_orders": int(row[17] or 0),
            "stores_with_orders": int(row[18] or 0),
            "first_ordered_at": row[19],
            "last_ordered_at": row[20],
            "ticket_orders_count": int(row[21] or 0),
            "network_promotion_total": Decimal(str(row[22])),
        }

    async def statuses_breakdown(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = (
            select(
                O.status,
                func.count(O.id),
                func.coalesce(func.sum(O.items_value), 0),
                func.coalesce(func.sum(O.customer_paid_total), 0),
            )
            .where(and_(*clauses))
            .group_by(O.status)
            .order_by(func.count(O.id).desc())
        )
        return [
            {
                "status": status,
                "orders_count": int(cnt),
                "items_value_total": Decimal(str(items)),
                "customer_paid_total": Decimal(str(paid)),
            }
            for status, cnt, items, paid in (await self.session.execute(stmt)).all()
        ]

    async def by_store(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        stmt = (
            select(
                O.store_id,
                StoreORM.name,
                StoreORM.is_active,
                func.count(O.id),
                func.coalesce(func.sum(O.items_value), 0),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.sum(self._cancelled_case()),
                func.avg(O.prep_time_seconds),
                func.avg(O.actual_delivery_seconds),
                func.sum(self._delayed_case()),
                func.sum(self._delay_known_case()),
                func.sum(self._promo_case()),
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
                "items_value_total": Decimal(str(items)),
                "customer_paid_total": Decimal(str(paid)),
                "cancelled_orders": int(canc or 0),
                "avg_prep_time_seconds": Decimal(str(prep)) if prep is not None else None,
                "avg_actual_delivery_seconds": Decimal(str(adel)) if adel is not None else None,
                "delayed_orders": int(del_cnt or 0),
                "delay_known_orders": int(known or 0),
                "promoted_orders": int(promo or 0),
            }
            for sid, name, active, cnt, items, paid, canc, prep, adel, del_cnt, known, promo in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def channels_breakdown(self, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        channel = func.coalesce(func.nullif(O.sales_channel, ""), None)
        stmt = (
            select(
                channel,
                func.count(O.id),
                func.coalesce(func.sum(O.customer_paid_total), 0),
            )
            .where(and_(*clauses))
            .group_by(channel)
            .order_by(func.count(O.id).desc())
        )
        return [
            {
                "channel": ch,
                "orders_count": int(cnt),
                "customer_paid_total": Decimal(str(paid)),
            }
            for ch, cnt, paid in (await self.session.execute(stmt)).all()
        ]

    async def group_by_text_field(
        self, *, field: str, **filters: Any
    ) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        col = getattr(O, field)
        label = func.coalesce(func.nullif(col, ""), None)
        stmt = (
            select(
                label,
                func.count(O.id),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.avg(O.actual_delivery_seconds),
                func.avg(O.prep_time_seconds),
                func.sum(self._delayed_case()),
                func.avg(O.distance_km),
            )
            .where(and_(*clauses))
            .group_by(label)
            .order_by(func.count(O.id).desc())
            .limit(50)
        )
        return [
            {
                "key": key,
                "orders_count": int(cnt),
                "customer_paid_total": Decimal(str(paid)),
                "avg_actual_delivery_seconds": Decimal(str(adel)) if adel is not None else None,
                "avg_prep_time_seconds": Decimal(str(prep)) if prep is not None else None,
                "delayed_orders": int(del_cnt or 0),
                "avg_distance_km": Decimal(str(dist)) if dist is not None else None,
            }
            for key, cnt, paid, adel, prep, del_cnt, dist in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def payments_breakdown(self, **filters: Any) -> list[dict[str, Any]]:
        return await self.group_by_text_field(field="payment_method", **filters)

    async def promotions_split(self, **filters: Any) -> dict[str, Any]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        promo = self._promo_case()
        stmt = select(
            func.sum(promo),
            func.sum(case((promo == 0, 1), else_=0)),
            func.coalesce(func.sum(O.store_promotion_value), 0),
            func.coalesce(func.sum(O.ifood_promotion_value), 0),
            func.coalesce(func.sum(O.network_promotion_value), 0),
            func.coalesce(
                func.sum(case((promo == 1, O.customer_paid_total), else_=0)),
                0,
            ),
            func.sum(case((and_(promo == 1, O.customer_paid_total.is_not(None)), 1), else_=0)),
            func.coalesce(
                func.sum(case((promo == 0, O.customer_paid_total), else_=0)),
                0,
            ),
            func.sum(case((and_(promo == 0, O.customer_paid_total.is_not(None)), 1), else_=0)),
        ).where(and_(*clauses))
        row = (await self.session.execute(stmt)).one()
        return {
            "promoted_orders": int(row[0] or 0),
            "non_promoted_orders": int(row[1] or 0),
            "store_promotion_total": Decimal(str(row[2])),
            "ifood_promotion_total": Decimal(str(row[3])),
            "network_promotion_total": Decimal(str(row[4])),
            "promoted_paid_sum": Decimal(str(row[5])),
            "promoted_paid_count": int(row[6] or 0),
            "non_promoted_paid_sum": Decimal(str(row[7])),
            "non_promoted_paid_count": int(row[8] or 0),
        }

    async def trend_buckets(self, *, granularity: str, **filters: Any) -> list[dict[str, Any]]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        # Portavel: date() + strftime hour no SQLite; date_trunc no PG via fallback string.
        if granularity == "hour":
            bucket = func.strftime("%Y-%m-%d %H:00:00", O.ordered_at)
        elif granularity == "week":
            bucket = func.strftime("%Y-W%W", O.ordered_at)
        elif granularity == "month":
            bucket = func.strftime("%Y-%m", O.ordered_at)
        else:
            bucket = func.strftime("%Y-%m-%d", O.ordered_at)
        # PostgreSQL: strftime nao existe — detectar dialect
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"
        if dialect == "postgresql":
            if granularity == "hour":
                bucket = func.to_char(func.date_trunc("hour", O.ordered_at), "YYYY-MM-DD HH24:00:00")
            elif granularity == "week":
                bucket = func.to_char(func.date_trunc("week", O.ordered_at), "IYYY-\"W\"IW")
            elif granularity == "month":
                bucket = func.to_char(func.date_trunc("month", O.ordered_at), "YYYY-MM")
            else:
                bucket = func.to_char(func.date_trunc("day", O.ordered_at), "YYYY-MM-DD")

        stmt = (
            select(
                bucket,
                func.count(O.id),
                func.coalesce(func.sum(O.items_value), 0),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.sum(self._cancelled_case()),
                func.sum(self._delayed_case()),
                func.avg(O.prep_time_seconds),
                func.avg(O.actual_delivery_seconds),
                func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(bucket)
            .order_by(bucket.asc())
        )
        return [
            {
                "period_start": str(period),
                "orders_count": int(cnt),
                "items_value_total": Decimal(str(items)),
                "customer_paid_total": Decimal(str(paid)),
                "cancelled_orders": int(canc or 0),
                "delayed_orders": int(del_cnt or 0),
                "avg_prep_time_seconds": Decimal(str(prep)) if prep is not None else None,
                "avg_actual_delivery_seconds": Decimal(str(adel)) if adel is not None else None,
                "ticket_orders_count": int(tix or 0),
            }
            for period, cnt, items, paid, canc, del_cnt, prep, adel, tix in (
                await self.session.execute(stmt)
            ).all()
        ]

    async def by_hour_bucket(self, *, tz_name: str = "America/Sao_Paulo", **filters: Any) -> list[dict[str, Any]]:
        """Agrega por hora local. Multi-store: usa tz_name unico (fallback America/Sao_Paulo)."""
        from sqlalchemy import Integer

        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"
        if dialect == "postgresql":
            hour_expr = func.extract("hour", func.timezone(tz_name, O.ordered_at))
        else:
            # SQLite testes: UTC + offset BRT (-3) para America/Sao_Paulo.
            offset = "-3 hours" if tz_name == "America/Sao_Paulo" else "+0 hours"
            hour_expr = func.cast(func.strftime("%H", O.ordered_at, offset), Integer)

        stmt = (
            select(
                hour_expr,
                func.count(O.id),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.avg(O.prep_time_seconds),
                func.sum(self._delayed_case()),
                func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(hour_expr)
            .order_by(hour_expr.asc())
        )
        return [
            {
                "hour": int(h),
                "orders_count": int(cnt),
                "customer_paid_total": Decimal(str(paid)),
                "avg_prep_time_seconds": Decimal(str(prep)) if prep is not None else None,
                "delayed_orders": int(del_cnt or 0),
                "ticket_orders_count": int(tix or 0),
            }
            for h, cnt, paid, prep, del_cnt, tix in (await self.session.execute(stmt)).all()
        ]

    async def by_weekday_bucket(self, *, tz_name: str = "America/Sao_Paulo", **filters: Any) -> list[dict[str, Any]]:
        """0=segunda … 6=domingo (ISO/Python weekday)."""
        from sqlalchemy import Integer

        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        bind = self.session.get_bind()
        dialect = bind.dialect.name if bind is not None else "sqlite"

        if dialect == "postgresql":
            # PostgreSQL DOW: 0=domingo … 6=sabado → converter para 0=segunda
            dow = func.extract("dow", func.timezone(tz_name, O.ordered_at))
            weekday_expr = case((dow == 0, 6), else_=(dow - 1))
        else:
            # SQLite strftime %w: 0=domingo … 6=sabado
            offset = "-3 hours" if tz_name == "America/Sao_Paulo" else "+0 hours"
            raw = func.cast(func.strftime("%w", O.ordered_at, offset), Integer)
            weekday_expr = case((raw == 0, 6), else_=(raw - 1))

        stmt = (
            select(
                weekday_expr,
                func.count(O.id),
                func.coalesce(func.sum(O.customer_paid_total), 0),
                func.avg(O.prep_time_seconds),
                func.sum(case((O.customer_paid_total.is_not(None), 1), else_=0)),
            )
            .where(and_(*clauses))
            .group_by(weekday_expr)
            .order_by(weekday_expr.asc())
        )
        return [
            {
                "weekday": int(wd),
                "orders_count": int(cnt),
                "customer_paid_total": Decimal(str(paid)),
                "avg_prep_time_seconds": Decimal(str(prep)) if prep is not None else None,
                "ticket_orders_count": int(tix or 0),
            }
            for wd, cnt, paid, prep, tix in (await self.session.execute(stmt)).all()
        ]

    async def list_orders(
        self, *, limit: int, offset: int, **filters: Any
    ) -> tuple[list[dict[str, Any]], int]:
        clauses = self._clauses(**filters)
        O = IfoodPortalOrderORM
        total = int(
            (
                await self.session.execute(
                    select(func.count()).select_from(O).where(and_(*clauses))
                )
            ).scalar_one()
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
        items: list[dict[str, Any]] = []
        for row, store_name in (await self.session.execute(stmt)).all():
            delay = row.delivery_delay_seconds
            is_delayed = None if delay is None else delay > 0
            promoted = (
                (row.store_promotion_value is not None and row.store_promotion_value > 0)
                or (row.ifood_promotion_value is not None and row.ifood_promotion_value > 0)
                or (row.network_promotion_value is not None and row.network_promotion_value > 0)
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
                    "payment_method": row.payment_method,
                    "delivery_type": row.delivery_type,
                    "logistics_product": row.logistics_product,
                    "sales_channel": row.sales_channel,
                    "is_promoted": promoted,
                    "prep_time_seconds": row.prep_time_seconds,
                    "actual_delivery_seconds": row.actual_delivery_seconds,
                    "delivery_delay_seconds": delay,
                    "is_delayed": is_delayed,
                    "last_import_id": row.last_import_id,
                }
            )
        return items, total
