from datetime import date, datetime

from sqlalchemy import and_, case, extract, func, literal_column, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reporting_timezone import REPORT_TZ_NAME, today_local_date
from app.models.order import OrderORM
from app.models.order_enums import OrderSource
from app.models.order_item import OrderItemORM


class AnalyticsRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    @staticmethod
    def _filters(
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None = None,
        status: str | None = None,
        hour_from: int | None = None,
        hour_to: int | None = None,
    ) -> list:
        filters = [
            OrderORM.tenant_id == tenant_id,
            OrderORM.created_at >= start_dt,
            OrderORM.created_at < end_dt,
            OrderORM.source != OrderSource.FOOD_DELIVERY,
        ]
        if source is not None:
            filters.append(OrderORM.source == source)
        if status is not None:
            filters.append(OrderORM.status == status)
        if hour_from is not None:
            filters.append(extract("hour", func.timezone(REPORT_TZ_NAME, OrderORM.created_at)) >= float(hour_from))
        if hour_to is not None:
            filters.append(extract("hour", func.timezone(REPORT_TZ_NAME, OrderORM.created_at)) <= float(hour_to))
        return filters

    @classmethod
    def _filters_non_cancelled(
        cls,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None = None,
    ) -> list:
        return cls._filters(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        ) + [OrderORM.status != "cancelled"]

    async def get_overview(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        status: str | None,
    ) -> dict:
        filters = self._filters(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            status=status,
        )
        stmt = select(
            func.coalesce(
                func.sum(case((OrderORM.status != "cancelled", OrderORM.gross_value), else_=0)),
                0,
            ).label("gross_revenue"),
            func.coalesce(
                func.sum(case((OrderORM.status != "cancelled", OrderORM.net_value), else_=0)),
                0,
            ).label("net_revenue"),
            func.coalesce(
                func.sum(case((OrderORM.status != "cancelled", OrderORM.commission_value), else_=0)),
                0,
            ).label("commission_total"),
            func.count(OrderORM.id).label("orders_count"),
            func.count(case((OrderORM.status == "cancelled", 1))).label("cancelled_count"),
            func.coalesce(
                func.sum(case((OrderORM.status != "cancelled", OrderORM.gross_value), else_=None))
                / func.nullif(func.count(case((OrderORM.status != "cancelled", 1))), 0),
                0,
            ).label("avg_ticket"),
        ).where(and_(*filters))
        row = (await self.session.execute(stmt)).one()
        return {
            "gross_revenue": row.gross_revenue,
            "net_revenue": row.net_revenue,
            "commission_total": row.commission_total,
            "orders_count": row.orders_count,
            "cancelled_count": row.cancelled_count,
            "avg_ticket": row.avg_ticket,
        }

    async def get_status_distribution(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
    ) -> list[tuple[str, int]]:
        filters = self._filters(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt, source=source)
        stmt = (
            select(OrderORM.status, func.count(OrderORM.id).label("orders_count"))
            .where(and_(*filters))
            .group_by(OrderORM.status)
            .order_by(OrderORM.status.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row.status, row.orders_count) for row in rows]

    async def get_orders_timeseries(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        group_by: str,
    ) -> list[tuple[datetime, int]]:
        bucket = "hour" if group_by == "hour" else "day"
        filters = self._filters(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt, source=source)
        bucket_expr = func.date_trunc(bucket, OrderORM.created_at, REPORT_TZ_NAME).label("bucket")
        stmt = (
            select(
                bucket_expr,
                func.count(OrderORM.id).label("orders_count"),
            )
            .where(and_(*filters))
            .group_by(bucket_expr)
            .order_by(bucket_expr)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row.bucket, row.orders_count) for row in rows]

    async def get_orders_weekday_distribution(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
    ) -> list[tuple[int, int]]:
        """ISODOW 1=segunda … 7=domingo (America/Sao_Paulo)."""
        filters = self._filters(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt, source=source)
        weekday_expr = extract("isodow", func.timezone(REPORT_TZ_NAME, OrderORM.created_at)).label("weekday")
        stmt = (
            select(weekday_expr, func.count(OrderORM.id).label("orders_count"))
            .where(and_(*filters))
            .group_by(weekday_expr)
            .order_by(weekday_expr)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(int(row.weekday), int(row.orders_count or 0)) for row in rows]

    async def get_sales_by_source(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
    ) -> list[tuple]:
        filters = self._filters_non_cancelled(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        stmt = (
            select(
                OrderORM.source,
                func.coalesce(func.sum(OrderORM.gross_value), 0).label("gross_revenue"),
                func.coalesce(func.sum(OrderORM.net_value), 0).label("net_revenue"),
                func.coalesce(func.sum(OrderORM.commission_value), 0).label("commission_total"),
                func.count(OrderORM.id).label("orders_count"),
            )
            .where(and_(*filters))
            .group_by(OrderORM.source)
            .order_by(OrderORM.source.asc())
        )
        return (await self.session.execute(stmt)).all()

    async def get_top_items_by_volume(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        top_n: int,
    ) -> list[tuple]:
        filters = self._filters_non_cancelled(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        stmt = (
            select(
                OrderItemORM.item_name,
                func.coalesce(func.sum(OrderItemORM.quantity), 0).label("quantity"),
            )
            .join(OrderORM, OrderORM.id == OrderItemORM.order_id)
            .where(and_(*filters))
            .group_by(OrderItemORM.item_name)
            .order_by(literal_column("quantity").desc())
            .limit(top_n)
        )
        return (await self.session.execute(stmt)).all()

    async def get_top_items_by_revenue(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        top_n: int,
    ) -> list[tuple]:
        filters = self._filters_non_cancelled(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        stmt = (
            select(
                OrderItemORM.item_name,
                func.coalesce(func.sum(OrderItemORM.total_price), 0).label("revenue"),
            )
            .join(OrderORM, OrderORM.id == OrderItemORM.order_id)
            .where(and_(*filters))
            .group_by(OrderItemORM.item_name)
            .order_by(literal_column("revenue").desc())
            .limit(top_n)
        )
        return (await self.session.execute(stmt)).all()

    async def get_item_quantities_for_names(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        item_names: list[str],
    ) -> dict[str, float]:
        metrics = await self.get_item_metrics_for_names(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            item_names=item_names,
        )
        return {name: qty for name, (qty, _) in metrics.items()}

    async def get_item_metrics_for_names(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        item_names: list[str],
    ) -> dict[str, tuple[float, float]]:
        """Retorna (quantidade, receita) por item_name no período."""
        if not item_names:
            return {}
        filters = self._filters_non_cancelled(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        ) + [OrderItemORM.item_name.in_(item_names)]
        stmt = (
            select(
                OrderItemORM.item_name,
                func.coalesce(func.sum(OrderItemORM.quantity), 0).label("quantity"),
                func.coalesce(func.sum(OrderItemORM.total_price), 0).label("revenue"),
            )
            .join(OrderORM, OrderORM.id == OrderItemORM.order_id)
            .where(and_(*filters))
            .group_by(OrderItemORM.item_name)
        )
        rows = (await self.session.execute(stmt)).all()
        return {row.item_name: (float(row.quantity), float(row.revenue)) for row in rows}

    async def get_revenue_timeseries(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        group_by: str,
    ) -> list[tuple[datetime, float, int]]:
        bucket_unit = "week" if group_by == "week" else "day"
        filters = self._filters_non_cancelled(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        bucket_expr = func.date_trunc(bucket_unit, OrderORM.created_at, REPORT_TZ_NAME).label("bucket")
        stmt = (
            select(
                bucket_expr,
                func.coalesce(func.sum(OrderORM.gross_value), 0).label("gross_revenue"),
                func.count(OrderORM.id).label("orders_count"),
            )
            .where(and_(*filters))
            .group_by(bucket_expr)
            .order_by(bucket_expr)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row.bucket, row.gross_revenue, row.orders_count) for row in rows]

    async def get_revenue_per_calendar_month(
        self,
        *,
        tenant_id: str,
        source: str | None,
        range_start: datetime,
        range_end_exclusive: datetime,
    ) -> list[tuple[datetime, float]]:
        filters = self._filters_non_cancelled(
            tenant_id=tenant_id,
            start_dt=range_start,
            end_dt=range_end_exclusive,
            source=source,
        )
        bucket_expr = func.date_trunc("month", OrderORM.created_at, REPORT_TZ_NAME).label("bucket")
        stmt = (
            select(
                bucket_expr,
                func.coalesce(func.sum(OrderORM.gross_value), 0).label("gross_revenue"),
            )
            .where(and_(*filters))
            .group_by(bucket_expr)
            .order_by(bucket_expr)
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row.bucket, row.gross_revenue) for row in rows]

    async def get_cancellations_summary(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
    ) -> tuple[int, int, float]:
        filters = self._filters(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt, source=source)
        stmt = select(
            func.count(case((OrderORM.status == "cancelled", 1))).label("cancelled_orders"),
            func.count(OrderORM.id).label("total_orders"),
            func.coalesce(func.sum(case((OrderORM.status == "cancelled", OrderORM.gross_value), else_=0)), 0).label(
                "gross_lost_value"
            ),
        ).where(and_(*filters))
        row = (await self.session.execute(stmt)).one()
        return row.cancelled_orders, row.total_orders, row.gross_lost_value

    async def get_cancellations_timeseries(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        group_by: str,
    ) -> list[tuple]:
        bucket = "week" if group_by == "week" else "day"
        filters = self._filters(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt, source=source)
        bucket_expr = func.date_trunc(bucket, OrderORM.created_at, REPORT_TZ_NAME).label("bucket")
        stmt = (
            select(
                bucket_expr,
                func.count(case((OrderORM.status == "cancelled", 1))).label("cancelled_orders"),
                func.count(OrderORM.id).label("total_orders"),
                func.coalesce(func.sum(case((OrderORM.status == "cancelled", OrderORM.gross_value), else_=0)), 0).label(
                    "gross_lost_value"
                ),
            )
            .where(and_(*filters))
            .group_by(bucket_expr)
            .order_by(bucket_expr)
        )
        return (await self.session.execute(stmt)).all()

    async def get_cancellations_by_source(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
    ) -> list[tuple]:
        filters = self._filters(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt, source=source)
        stmt = (
            select(
                OrderORM.source,
                func.count(case((OrderORM.status == "cancelled", 1))).label("cancelled_orders"),
                func.count(OrderORM.id).label("total_orders"),
                func.coalesce(func.sum(case((OrderORM.status == "cancelled", OrderORM.gross_value), else_=0)), 0).label(
                    "gross_lost_value"
                ),
            )
            .where(and_(*filters))
            .group_by(OrderORM.source)
            .order_by(OrderORM.source.asc())
        )
        return (await self.session.execute(stmt)).all()

    async def get_performance_status_snapshot(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        hour_from: int | None,
        hour_to: int | None,
    ) -> list[tuple[str, int]]:
        filters = self._filters(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        stmt = (
            select(OrderORM.status, func.count(OrderORM.id).label("orders_count"))
            .where(and_(*filters))
            .group_by(OrderORM.status)
            .order_by(OrderORM.status.asc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [(row.status, row.orders_count) for row in rows]

    async def get_performance_hourly_distribution(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        hour_from: int | None,
        hour_to: int | None,
    ) -> list[tuple[int, int]]:
        where_parts = [
            "tenant_id = :tenant_id",
            "created_at >= :start_dt",
            "created_at < :end_dt",
        ]
        params: dict[str, object] = {
            "tenant_id": tenant_id,
            "start_dt": start_dt,
            "end_dt": end_dt,
            "report_tz": REPORT_TZ_NAME,
        }
        if source is not None:
            where_parts.append("source = :source")
            params["source"] = source
        if hour_from is not None:
            where_parts.append("EXTRACT(HOUR FROM timezone(:report_tz, created_at)) >= :hour_from")
            params["hour_from"] = hour_from
        if hour_to is not None:
            where_parts.append("EXTRACT(HOUR FROM timezone(:report_tz, created_at)) <= :hour_to")
            params["hour_to"] = hour_to

        stmt = text(
            f"""
            SELECT EXTRACT(HOUR FROM timezone(:report_tz, created_at))::int AS hour, COUNT(id) AS orders_count
            FROM orders
            WHERE {' AND '.join(where_parts)}
            GROUP BY hour
            ORDER BY hour
            """
        )
        rows = (await self.session.execute(stmt, params)).all()
        return [(int(row.hour), row.orders_count) for row in rows]

    async def get_performance_source_mix(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        hour_from: int | None,
        hour_to: int | None,
    ) -> list[tuple]:
        filters = self._filters(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        stmt = (
            select(OrderORM.source, func.count(OrderORM.id).label("orders_count"))
            .where(and_(*filters))
            .group_by(OrderORM.source)
            .order_by(OrderORM.source.asc())
        )
        return (await self.session.execute(stmt)).all()

    @staticmethod
    def _delivery_analytics_source_filter_sql(source: str | None) -> str:
        """Restringe entregas Foody ao mesmo canal dos pedidos (quando aplicável)."""
        if source is None:
            return ""
        s = str(source).strip().lower()
        if s in ("all", "food_delivery"):
            return ""
        if s == "ifood":
            return "AND LOWER(COALESCE(origin_source, '')) = 'ifood'"
        if s == "goomer":
            return "AND LOWER(COALESCE(origin_source, '')) = 'goomer'"
        if s in ("accon", "acco"):
            return "AND LOWER(COALESCE(origin_source, '')) IN ('accon', 'acco')"
        if s in ("outros", "saipos", "pdv"):
            return "AND 1=0"
        return ""

    async def get_delivery_performance_status_counts(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
        source: str | None,
        hour_from: int | None,
        hour_to: int | None,
    ) -> list[tuple[str, int]]:
        src_sql = self._delivery_analytics_source_filter_sql(source)
        if src_sql == "AND 1=0":
            return []
        hour_parts: list[str] = []
        params: dict[str, object] = {
            "tenant_id": tenant_id,
            "start_dt": start_dt,
            "end_dt": end_dt,
            "report_tz": REPORT_TZ_NAME,
        }
        if hour_from is not None:
            hour_parts.append("EXTRACT(HOUR FROM timezone(:report_tz, created_at)) >= :hour_from")
            params["hour_from"] = hour_from
        if hour_to is not None:
            hour_parts.append("EXTRACT(HOUR FROM timezone(:report_tz, created_at)) <= :hour_to")
            params["hour_to"] = hour_to
        hour_sql = f" AND {' AND '.join(hour_parts)}" if hour_parts else ""
        stmt = text(
            f"""
            WITH classified AS (
                SELECT CASE
                    WHEN LOWER(TRIM(COALESCE(status, ''))) IN ('cancelled', 'canceled') THEN 'cancelled'
                    WHEN delivered_at IS NOT NULL OR LOWER(TRIM(COALESCE(status, ''))) = 'closed' THEN 'delivered'
                    WHEN collected_at IS NOT NULL THEN 'dispatched'
                    WHEN accepted_at IS NOT NULL THEN 'confirmed'
                    WHEN dispatched_at IS NOT NULL THEN 'pending'
                    WHEN ready_at IS NOT NULL THEN 'preparing'
                    ELSE 'preparing'
                END AS canonical_status
                FROM deliveries
                WHERE tenant_id = :tenant_id
                  AND created_at >= :start_dt
                  AND created_at < :end_dt
                  {src_sql}
                  {hour_sql}
            )
            SELECT canonical_status, COUNT(*)::int AS orders_count
            FROM classified
            GROUP BY canonical_status
            ORDER BY canonical_status
            """
        )
        rows = (await self.session.execute(stmt, params)).all()
        return [(str(row.canonical_status), int(row.orders_count or 0)) for row in rows]

    async def get_delivery_avg_prep_minutes_for_date(
        self,
        *,
        tenant_id: str,
        source: str | None,
        target_date: date,
    ) -> tuple[float | None, int]:
        """Tempo médio de preparo (ready/collected − criação) para entregas concluídas no dia informado (BRT)."""
        src_sql = self._delivery_analytics_source_filter_sql(source)
        if src_sql == "AND 1=0":
            return None, 0
        params: dict[str, object] = {
            "tenant_id": tenant_id,
            "report_tz": REPORT_TZ_NAME,
            "target_date": target_date,
        }
        stmt = text(
            f"""
            SELECT AVG(prep_mins) AS avg_prep, COUNT(*)::int AS n
            FROM (
                SELECT EXTRACT(EPOCH FROM (COALESCE(ready_at, collected_at) - created_at)) / 60.0 AS prep_mins
                FROM deliveries
                WHERE tenant_id = :tenant_id
                  AND delivered_at IS NOT NULL
                  AND created_at IS NOT NULL
                  AND COALESCE(ready_at, collected_at) IS NOT NULL
                  AND (timezone(:report_tz, delivered_at))::date = :target_date
                  {src_sql}
            ) q
            WHERE prep_mins IS NOT NULL AND prep_mins >= 0 AND prep_mins <= 600
            """
        )
        row = (await self.session.execute(stmt, params)).one()
        avg_prep = row.avg_prep
        n = int(row.n or 0)
        if avg_prep is None or n == 0:
            return None, 0
        return float(avg_prep), n

    async def get_delivery_avg_prep_minutes_today(
        self,
        *,
        tenant_id: str,
        source: str | None,
    ) -> tuple[float | None, int]:
        return await self.get_delivery_avg_prep_minutes_for_date(
            tenant_id=tenant_id,
            source=source,
            target_date=today_local_date(),
        )

    async def get_table_heatmap(
        self,
        *,
        tenant_id: str,
        start_dt: datetime,
        end_dt: datetime,
    ) -> list[tuple[int, int, object, object]]:
        stmt = (
            select(
                OrderORM.table_number,
                func.count(OrderORM.id).label("order_count"),
                func.coalesce(func.sum(OrderORM.net_value), 0).label("total_revenue"),
                func.coalesce(func.avg(OrderORM.net_value), 0).label("avg_ticket"),
            )
            .where(
                OrderORM.tenant_id == tenant_id,
                or_(
                    and_(OrderORM.source == OrderSource.GOOMER, OrderORM.table_number.is_not(None)),
                    and_(OrderORM.source == OrderSource.SAIPOS, OrderORM.table_number.is_not(None)),
                ),
                OrderORM.created_at >= start_dt,
                OrderORM.created_at < end_dt,
                OrderORM.status != "cancelled",
            )
            .group_by(OrderORM.table_number)
            .order_by(func.count(OrderORM.id).desc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [(int(row.table_number), int(row.order_count), row.total_revenue, row.avg_ticket) for row in rows]
