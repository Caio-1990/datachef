"""Helpers de período e comparação — Visão Geral iFood Portal (Story 4.3).

Dimensão consolidada: mês civil.
- Operação/Cancelamentos: ordered_at no mês
- Financeiro: competence = 1º dia do mês
"""

from __future__ import annotations

from calendar import monthrange
from datetime import date, datetime, time, timedelta
from decimal import Decimal
from typing import Any, Literal

from fastapi import HTTPException, status

from app.services.ifood_portal_cancellation_formulas import PROJECT_TZ

DISCLAIMER_PT = (
    "Os indicadores financeiros sao apresentados por competencia mensal. "
    "Pedidos e cancelamentos sao agrupados pelo mes da data do pedido."
)

# Cobertura baixa (info/warning): < 20% dos pedidos com campo preenchido.
LOW_COVERAGE_PERCENT = Decimal("20")


Direction = Literal["up", "down", "flat"]


def parse_month_bound(raw: str | None) -> date | None:
    """Aceita YYYY-MM ou YYYY-MM-DD; normaliza para 1º dia do mês."""
    if raw is None or not str(raw).strip():
        return None
    text = str(raw).strip()[:10]
    try:
        if len(text) == 7 and text[4] == "-":
            y, m = int(text[:4]), int(text[5:7])
            return date(y, m, 1)
        parsed = date.fromisoformat(text)
        return date(parsed.year, parsed.month, 1)
    except ValueError as exc:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="month_from/month_to invalido. Use YYYY-MM.",
        ) from exc


def last_day_of_month(value: date) -> date:
    return date(value.year, value.month, monthrange(value.year, value.month)[1])


def month_ordered_bounds(month_from: date, month_to: date) -> tuple[datetime, datetime]:
    start = datetime.combine(month_from, time(0, 0, 0), tzinfo=PROJECT_TZ)
    end = datetime.combine(last_day_of_month(month_to), time(23, 59, 59, 999999), tzinfo=PROJECT_TZ)
    return start, end


def iter_months(month_from: date, month_to: date) -> list[date]:
    if month_to < month_from:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="month_to deve ser >= month_from.",
        )
    out: list[date] = []
    cur = date(month_from.year, month_from.month, 1)
    end = date(month_to.year, month_to.month, 1)
    while cur <= end:
        out.append(cur)
        if cur.month == 12:
            cur = date(cur.year + 1, 1, 1)
        else:
            cur = date(cur.year, cur.month + 1, 1)
    return out


def previous_month_period(month_from: date, month_to: date) -> tuple[date, date]:
    """Período imediatamente anterior com a mesma quantidade de meses."""
    months = iter_months(month_from, month_to)
    n = len(months)
    # Um mês antes de month_from
    y, m = month_from.year, month_from.month
    for _ in range(n):
        if m == 1:
            y, m = y - 1, 12
        else:
            m -= 1
    prev_from = date(y, m, 1)
    # prev_to = mês imediatamente anterior a month_from
    if month_from.month == 1:
        prev_to = date(month_from.year - 1, 12, 1)
    else:
        prev_to = date(month_from.year, month_from.month - 1, 1)
    return prev_from, prev_to


def compare_values(
    current: Decimal | int | None,
    previous: Decimal | int | None,
) -> dict[str, Any]:
    cur = None if current is None else Decimal(str(current))
    prev = None if previous is None else Decimal(str(previous))
    if cur is None or prev is None:
        return {
            "current": cur,
            "previous": prev,
            "absolute_change": None,
            "percent_change": None,
            "direction": None,
        }
    absolute = cur - prev
    if prev == 0:
        percent: Decimal | None = None
    else:
        percent = (absolute / abs(prev)) * Decimal("100")
    if absolute > 0:
        direction: Direction | None = "up"
    elif absolute < 0:
        direction = "down"
    else:
        direction = "flat"
    return {
        "current": cur,
        "previous": prev,
        "absolute_change": absolute,
        "percent_change": percent,
        "direction": direction,
    }


def month_label(value: date) -> str:
    return f"{value.month:02d}/{value.year}"
