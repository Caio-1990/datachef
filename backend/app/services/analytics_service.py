import logging
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal

from sqlalchemy.exc import ProgrammingError
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.reporting_timezone import (
    REPORT_TZ,
    local_date_range_to_utc_half_open,
    resolve_orders_period,
    today_local_date,
    yesterday_local_date,
)
from app.repositories.analytics_repository import AnalyticsRepository

logger = logging.getLogger(__name__)


def _to_float(value: Decimal | float | int) -> float:
    return round(float(value), 2)


def _previous_period_utc_bounds(resolved_start: date, resolved_end: date) -> tuple[datetime, datetime]:
    """Período anterior com o mesmo número de dias corridos (calendário BRT)."""
    inclusive_days = (resolved_end - resolved_start).days + 1
    prev_end_date = resolved_start - timedelta(days=1)
    prev_start_date = prev_end_date - timedelta(days=inclusive_days - 1)
    return local_date_range_to_utc_half_open(prev_start_date, prev_end_date)


def _growth_pct(current: float, previous: float) -> float:
    if previous > 0:
        return _to_float((current - previous) / previous * 100)
    if current > 0:
        return 100.0
    return 0.0


def _to_bucket_iso(value: datetime) -> str:
    return value.astimezone(UTC).replace(microsecond=0).isoformat().replace("+00:00", "Z")


def _normalize_sales_channel(source: str) -> str:
    """Saipos é fonte ERP; no gráfico legado ``saipos`` entra em ``outros``."""
    key = source.strip().lower()
    if key == "saipos":
        return "outros"
    return key


def _merge_sales_by_source_for_display(rows: list) -> list:
    merged: dict[str, dict[str, float | int]] = {}
    for row in rows:
        src = _normalize_sales_channel(str(row.source))
        bucket = merged.setdefault(
            src,
            {"gross_revenue": 0.0, "net_revenue": 0.0, "commission_total": 0.0, "orders_count": 0},
        )
        bucket["gross_revenue"] = float(bucket["gross_revenue"]) + float(row.gross_revenue or 0)
        bucket["net_revenue"] = float(bucket["net_revenue"]) + float(row.net_revenue or 0)
        bucket["commission_total"] = float(bucket["commission_total"]) + float(row.commission_total or 0)
        bucket["orders_count"] = int(bucket["orders_count"]) + int(row.orders_count or 0)

    class _Row:
        def __init__(self, source: str, data: dict[str, float | int]) -> None:
            self.source = source
            self.gross_revenue = data["gross_revenue"]
            self.net_revenue = data["net_revenue"]
            self.commission_total = data["commission_total"]
            self.orders_count = data["orders_count"]

    return [_Row(source, data) for source, data in sorted(merged.items())]


_WEEKDAY_LABELS_PT = ("Seg", "Ter", "Qua", "Qui", "Sex", "Sáb", "Dom")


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
        return resolve_orders_period(start_date, end_date)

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
        prep_date = yesterday_local_date()
        avg_prep, prep_n = await self.repository.get_delivery_avg_prep_minutes_for_date(
            tenant_id=tenant_id,
            source=source,
            target_date=prep_date,
        )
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
            "delivery_prep": {
                "reference_date": prep_date,
                "avg_minutes": _to_float(avg_prep) if avg_prep is not None else None,
                "sample_count": int(prep_n),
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
        weekday_raw = await self.repository.get_orders_weekday_distribution(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        weekday_counts = {dow: count for dow, count in weekday_raw}
        weekday_distribution = [
            {
                "weekday": dow,
                "label": _WEEKDAY_LABELS_PT[dow - 1],
                "orders_count": int(weekday_counts.get(dow, 0)),
            }
            for dow in range(1, 8)
        ]
        hourly_raw = await self.repository.get_performance_hourly_distribution(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=None,
            hour_to=None,
        )
        hourly_by_hour = {hour: count for hour, count in hourly_raw}
        hourly_distribution = [
            {"hour": hour, "orders_count": int(hourly_by_hour.get(hour, 0))} for hour in range(24)
        ]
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
            "weekday_distribution": weekday_distribution,
            "hourly_distribution": hourly_distribution,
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
        sales_by_source_raw = await self.repository.get_sales_by_source(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
        )
        sales_by_source = _merge_sales_by_source_for_display(sales_by_source_raw)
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
        prev_start_dt, prev_end_dt = _previous_period_utc_bounds(resolved_start, resolved_end)
        volume_names = [row.item_name for row in top_by_volume]
        revenue_names = [row.item_name for row in top_by_revenue]
        item_names_union = list(dict.fromkeys([*volume_names, *revenue_names]))
        prev_metrics = await self.repository.get_item_metrics_for_names(
            tenant_id=tenant_id,
            start_dt=prev_start_dt,
            end_dt=prev_end_dt,
            source=source,
            item_names=item_names_union,
        )
        current_metrics = await self.repository.get_item_metrics_for_names(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            item_names=item_names_union,
        )

        def growth_qty_for(current_qty: float, item_name: str) -> float:
            prev_qty, _ = prev_metrics.get(item_name, (0.0, 0.0))
            return _growth_pct(current_qty, prev_qty)

        def growth_revenue_for(current_revenue: float, item_name: str) -> float:
            _, prev_rev = prev_metrics.get(item_name, (0.0, 0.0))
            return _growth_pct(current_revenue, prev_rev)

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
                    "growth_pct": growth_qty_for(float(row.quantity), row.item_name),
                }
                for row in top_by_volume
            ],
            "top_items_by_revenue": [
                {
                    "item_name": row.item_name,
                    "revenue": _to_float(row.revenue),
                    "quantity": _to_float(current_metrics.get(row.item_name, (0.0, 0.0))[0]),
                    "growth_pct": growth_revenue_for(float(row.revenue), row.item_name),
                }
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
        order_status_rows = await self.repository.get_performance_status_snapshot(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        delivery_status_rows = await self.repository.get_delivery_performance_status_counts(
            tenant_id=tenant_id,
            start_dt=start_dt,
            end_dt=end_dt,
            source=source,
            hour_from=hour_from,
            hour_to=hour_to,
        )
        merged_counts: dict[str, int] = {}
        for status, cnt in order_status_rows:
            merged_counts[str(status)] = merged_counts.get(str(status), 0) + int(cnt)
        for status, cnt in delivery_status_rows:
            merged_counts[str(status)] = merged_counts.get(str(status), 0) + int(cnt)
        status_snapshot = sorted(merged_counts.items(), key=lambda x: x[0])
        avg_prep, prep_n = await self.repository.get_delivery_avg_prep_minutes_for_date(
            tenant_id=tenant_id,
            source=source,
            target_date=today_local_date(),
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
            "delivery_avg_prep_minutes_today": _to_float(avg_prep) if avg_prep is not None else None,
            "delivery_prep_sample_count_today": int(prep_n),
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
