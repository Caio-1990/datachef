import logging
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reporting_timezone import REPORT_TZ, resolve_analytics_period, today_local_date
from app.repositories.analytics_repository import AnalyticsRepository

logger = logging.getLogger(__name__)


def _to_float(value: Decimal | float | int) -> float:
    return round(float(value), 2)


def _to_bucket_iso(value: datetime) -> str:
    return value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


_PT_MONTH_ABBREV = (
    "Jan",
    "Fev",
    "Mar",
    "Abr",
    "Mai",
    "Jun",
    "Jul",
    "Ago",
    "Set",
    "Out",
    "Nov",
    "Dez",
)


class AnalyticsService:
    def __init__(self, session: AsyncSession) -> None:
        self.repository = AnalyticsRepository(session)

    @staticmethod
    def _subtract_months(year: int, month: int, n: int) -> tuple[int, int]:
        idx = year * 12 + month - 1 - n
        return idx // 12, idx % 12 + 1

    @staticmethod
    def _add_months(year: int, month: int, n: int) -> tuple[int, int]:
        idx = year * 12 + month - 1 + n
        return idx // 12, idx % 12 + 1

    @staticmethod
    def resolve_period(start_date: date | None, end_date: date | None) -> tuple[date, date, datetime, datetime]:
        return resolve_analytics_period(start_date, end_date)

    async def get_dashboard_overview(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        source: str | None,
        status: str | None,
    ) -> dict:
        resolved_start, resolved_end, start_dt, end_dt = self.resolve_period(start_date, end_date)
        raw = await self.repository.get_overview(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            status=status,
        )
        orders_count = int(raw["orders_count"] or 0)
        cancelled = int(raw["cancelled_count"] or 0)
        avg_ticket = _to_float(raw.get("avg_ticket") or 0)
        cancellation_rate = _to_float((cancelled * 100 / orders_count) if orders_count else 0)
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "filters": {"source": source, "status": status},
            "kpis": {
                "gross_revenue": _to_float(raw["gross_revenue"]),
                "net_revenue": _to_float(raw["net_revenue"]),
                "commission_total": _to_float(raw["commission_total"]),
                "avg_ticket": avg_ticket,
                "orders_count": orders_count,
                "cancellation_rate": cancellation_rate,
            },
            "updated_at": _to_bucket_iso(datetime.now(UTC)),
        }

    async def get_orders_summary(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        source: str | None,
        group_by: str,
    ) -> dict:
        resolved_start, resolved_end, start_dt, end_dt = self.resolve_period(start_date, end_date)
        status_distribution = await self.repository.get_status_distribution(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        total_orders = sum(item[1] for item in status_distribution)
        timeseries = await self.repository.get_orders_timeseries(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            group_by=group_by,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "group_by": "hour" if group_by == "hour" else "day",
            "filters": {"source": source},
            "totals": {"orders_count": total_orders},
            "status_distribution": [
                {
                    "status": str(status),
                    "orders_count": count,
                    "percentage": _to_float((count * 100 / total_orders) if total_orders else 0),
                }
                for status, count in status_distribution
            ],
            "timeseries": [{"bucket": _to_bucket_iso(bucket), "orders_count": count} for bucket, count in timeseries],
        }

    async def get_revenue_by_period(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        source: str | None,
        group_by: str,
    ) -> dict:
        gb = group_by if group_by in ("day", "week") else "day"
        resolved_start, resolved_end, start_dt, end_dt = self.resolve_period(start_date, end_date)
        rows = await self.repository.get_revenue_timeseries(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            group_by=gb,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "group_by": gb,
            "filters": {"source": source},
            "series": [
                {
                    "bucket": _to_bucket_iso(bucket),
                    "gross_revenue": _to_float(gross),
                    "orders_count": int(orders),
                }
                for bucket, gross, orders in rows
            ],
        }

    async def get_revenue_by_month(
        self,
        *,
        tenant_id: str,
        source: str | None,
        months: int,
    ) -> dict:
        months_n = max(1, min(months, 36))
        today = today_local_date()
        y, m = today.year, today.month
        oy, om = self._subtract_months(y, m, months_n - 1)
        range_start = datetime.combine(date(oy, om, 1), time.min, tzinfo=REPORT_TZ).astimezone(UTC)
        ny, nm = self._add_months(y, m, 1)
        range_end_exclusive = datetime.combine(date(ny, nm, 1), time.min, tzinfo=REPORT_TZ).astimezone(UTC)
        rows = await self.repository.get_revenue_per_calendar_month(
            tenant_id=tenant_id,
            source=source,
            range_start=range_start,
            range_end_exclusive=range_end_exclusive,
        )
        revenue_by_ym: dict[tuple[int, int], float] = {}
        for bucket, gross in rows:
            bd = bucket.astimezone(REPORT_TZ) if bucket.tzinfo else bucket.replace(tzinfo=UTC).astimezone(REPORT_TZ)
            revenue_by_ym[(bd.year, bd.month)] = float(gross)

        series: list[dict] = []
        for k in range(months_n):
            yy, mm = self._subtract_months(y, m, months_n - 1 - k)
            label = f"{_PT_MONTH_ABBREV[mm - 1]}/{yy % 100:02d}"
            gross = revenue_by_ym.get((yy, mm), 0.0)
            series.append(
                {
                    "month": label,
                    "gross_revenue": _to_float(gross),
                    "is_current_month": yy == y and mm == m,
                }
            )
        return {
            "months": months_n,
            "filters": {"source": source},
            "series": series,
        }

    async def get_sales_analytics(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        source: str | None,
        top_n: int,
    ) -> dict:
        resolved_start, resolved_end, start_dt, end_dt = self.resolve_period(start_date, end_date)
        sales_by_source = await self.repository.get_sales_by_source(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        top_by_volume = await self.repository.get_top_items_by_volume(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            top_n=top_n,
        )
        top_by_revenue = await self.repository.get_top_items_by_revenue(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            top_n=top_n,
        )
        period_delta = end_dt - start_dt
        prev_end_dt = start_dt
        prev_start_dt = start_dt - period_delta
        item_names = [row.item_name for row in top_by_volume]
        prev_qty_map = await self.repository.get_item_quantities_for_names(
            tenant_id=tenant_id,
            start_dt=prev_start_dt,
            end_dt=prev_end_dt,
            source=source,
            item_names=item_names,
        )

        def growth_pct_for(current_qty: float, item_name: str) -> float | None:
            prev_qty = prev_qty_map.get(item_name, 0.0)
            if prev_qty > 0:
                return _to_float((current_qty - prev_qty) / prev_qty * 100)
            return None

        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "filters": {"source": source},
            "sales_by_source": [
                {
                    "source": str(row.source),
                    "gross_revenue": _to_float(row.gross_revenue),
                    "net_revenue": _to_float(row.net_revenue),
                    "commission_total": _to_float(row.commission_total),
                    "orders_count": int(row.orders_count),
                    "avg_ticket": _to_float((row.gross_revenue / row.orders_count) if row.orders_count else 0),
                }
                for row in sales_by_source
            ],
            "top_items_by_volume": [
                {
                    "item_name": row.item_name,
                    "quantity": _to_float(row.quantity),
                    "growth_pct": growth_pct_for(float(row.quantity), row.item_name),
                }
                for row in top_by_volume
            ],
            "top_items_by_revenue": [
                {"item_name": row.item_name, "revenue": _to_float(row.revenue)}
                for row in top_by_revenue
            ],
        }

    async def get_cancellations_analytics(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        source: str | None,
        group_by: str,
    ) -> dict:
        resolved_start, resolved_end, start_dt, end_dt = self.resolve_period(start_date, end_date)
        cancelled_orders, total_orders, gross_lost_value = await self.repository.get_cancellations_summary(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        by_time = await self.repository.get_cancellations_timeseries(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            group_by=group_by,
        )
        by_source = await self.repository.get_cancellations_by_source(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "filters": {"source": source},
            "summary": {
                "cancelled_orders": cancelled_orders,
                "total_orders": total_orders,
                "cancellation_rate": _to_float((cancelled_orders * 100 / total_orders) if total_orders else 0),
                "gross_lost_value": _to_float(gross_lost_value),
            },
            "timeseries": [
                {
                    "bucket": _to_bucket_iso(row.bucket),
                    "cancelled_orders": int(row.cancelled_orders),
                    "total_orders": int(row.total_orders),
                    "cancellation_rate": _to_float((row.cancelled_orders * 100 / row.total_orders) if row.total_orders else 0),
                    "gross_lost_value": _to_float(row.gross_lost_value),
                }
                for row in by_time
            ],
            "by_source": [
                {
                    "source": str(row.source),
                    "cancelled_orders": int(row.cancelled_orders),
                    "cancellation_rate": _to_float((row.cancelled_orders * 100 / row.total_orders) if row.total_orders else 0),
                    "gross_lost_value": _to_float(row.gross_lost_value),
                }
                for row in by_source
            ],
        }

    async def get_performance_analytics(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
        source: str | None,
        hour_from: int | None,
        hour_to: int | None,
    ) -> dict:
        resolved_start, resolved_end, start_dt, end_dt = self.resolve_period(start_date, end_date)
        status_snapshot = await self.repository.get_performance_status_snapshot(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        hourly_distribution = await self.repository.get_performance_hourly_distribution(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        source_mix = await self.repository.get_performance_source_mix(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        total_mix = sum(row.orders_count for row in source_mix)
        return {
            "period": {"start_date": resolved_start, "end_date": resolved_end},
            "filters": {"source": source, "hour_from": hour_from, "hour_to": hour_to},
            "status_snapshot": [
                {"status": str(status), "orders_count": count} for status, count in status_snapshot
            ],
            "hourly_distribution": [{"hour": hour, "orders_count": count} for hour, count in hourly_distribution],
            "source_mix": [
                {
                    "source": str(row.source),
                    "orders_count": int(row.orders_count),
                    "percentage": _to_float((row.orders_count * 100 / total_mix) if total_mix else 0),
                }
                for row in source_mix
            ],
        }

    async def get_table_heatmap(
        self,
        *,
        tenant_id: str,
        start_date: date | None,
        end_date: date | None,
    ) -> list[dict[str, float | int]]:
        _, _, start_dt, end_dt = self.resolve_period(start_date, end_date)
        try:
            rows = await self.repository.get_table_heatmap(tenant_id=tenant_id, start_dt=start_dt, end_dt=end_dt)
        except ProgrammingError as exc:
            # Ex.: colunas `table_number` / `table_notes` ainda não criadas (Alembic 20260514_01).
            detail = str(getattr(exc, "orig", None) or exc)
            logger.warning(
                "get_table_heatmap: consulta falhou (aplique `alembic upgrade head` se faltar migration de mesas): %s",
                detail,
            )
            return []
        return [
            {
                "table_number": int(tn),
                "order_count": int(oc),
                "total_revenue": _to_float(tr),
                "avg_ticket": _to_float(at),
            }
            for tn, oc, tr, at in rows
        ]
