"""Fuso horário dos relatórios e filtros por dia calendário (America/Sao_Paulo).

Timestamps no banco permanecem em UTC; aqui só definimos como interpretar datas
de calendário e limites de período nas leituras.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time, timedelta
from zoneinfo import ZoneInfo

REPORT_TZ_NAME = "America/Sao_Paulo"
REPORT_TZ = ZoneInfo(REPORT_TZ_NAME)


def today_local_date() -> date:
    return datetime.now(REPORT_TZ).date()


def yesterday_local_date() -> date:
    return today_local_date() - timedelta(days=1)


def local_date_range_to_utc_half_open(resolved_start: date, resolved_end: date) -> tuple[datetime, datetime]:
    """Dias [resolved_start, resolved_end] em REPORT_TZ → intervalo UTC [início, fim) para SQL."""
    start_local = datetime.combine(resolved_start, time.min, tzinfo=REPORT_TZ)
    end_next_local = datetime.combine(resolved_end + timedelta(days=1), time.min, tzinfo=REPORT_TZ)
    return start_local.astimezone(UTC), end_next_local.astimezone(UTC)


def resolve_analytics_period(
    start_date: date | None,
    end_date: date | None,
    *,
    default_lookback_days: int = 29,
) -> tuple[date, date, datetime, datetime]:
    today = today_local_date()
    resolved_end = end_date or today
    resolved_start = start_date or (resolved_end - timedelta(days=default_lookback_days))
    if resolved_start > resolved_end:
        resolved_start = resolved_end
    start_dt, end_dt = local_date_range_to_utc_half_open(resolved_start, resolved_end)
    return resolved_start, resolved_end, start_dt, end_dt


def resolve_orders_period(
    start_date: date | None,
    end_date: date | None,
    *,
    default_lookback_days: int = 29,
) -> tuple[date, date, datetime, datetime]:
    """Pedidos/vendas: end_date padrão e máximo = ontem (Saipos/Accon sincronizam 1x/dia)."""
    yesterday = yesterday_local_date()
    resolved_end = min(end_date or yesterday, yesterday)
    resolved_start = start_date or (resolved_end - timedelta(days=default_lookback_days))
    if resolved_start > resolved_end:
        resolved_start = resolved_end
    start_dt, end_dt = local_date_range_to_utc_half_open(resolved_start, resolved_end)
    return resolved_start, resolved_end, start_dt, end_dt
