"""Fórmulas e constantes — analytics de operação iFood Portal (Story 4.2).

Dimensão temporal: ordered_at (America/Sao_Paulo fallback; timezone da store quando filtrada).
Pedido = 1 registro em ifood_portal_orders (chave tenant+store+uuid).
Taxa de cancelamento operacional ≠ taxa da página Cancelamentos (ocorrências).
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

PROJECT_TZ = ZoneInfo("America/Sao_Paulo")
DEFAULT_STORE_TZ = "America/Sao_Paulo"

DISCLAIMER_PT = (
    "Indicadores operacionais dos pedidos importados do Portal iFood. "
    "Total pago pelos clientes nao e faturamento liquido nem repasse bancario. "
    "A taxa de cancelamento desta pagina usa o status do arquivo de pedidos e "
    "pode diferir da taxa analitica de ocorrencias em Cancelamentos."
)

# Status persistidos pelo mapper (Story 4.1) — ASCII upper.
STATUS_COMPLETED = "CONCLUIDO"
STATUS_CANCELLED = frozenset({"CANCELADO", "CANCELAMENTO PARCIAL"})

# Atraso: delivery_delay_seconds persistido; >0 atrasado; 0 pontual; null desconhecido.
# Espera do entregador e tempo total de ciclo NAO estao persistidos — KPIs retornam null.
WAIT_TIME_PERSISTED = False
TOTAL_CYCLE_TIME_PERSISTED = False

# Granularidade de tendencia (periodo inclusivo em dias).
TREND_HOUR_MAX_DAYS = 2
TREND_DAY_MAX_DAYS = 90

WEEKDAY_LABELS_PT: dict[int, str] = {
    0: "Segunda-feira",
    1: "Terca-feira",
    2: "Quarta-feira",
    3: "Quinta-feira",
    4: "Sexta-feira",
    5: "Sabado",
    6: "Domingo",
}

NOT_INFORMED_LABEL = "Nao informado"

OWN_DELIVERY_TOKENS = frozenset(
    {
        "ENTREGA PROPRIA",
        "ENTREGA_PROPRIA",
        "PROPRIA",
        "OWN_DELIVERY",
    }
)


def coverage_meta(*, available_count: int, total_count: int) -> dict[str, Decimal | int | None]:
    pct: Decimal | None
    if total_count <= 0:
        pct = None
    else:
        pct = (Decimal(available_count) / Decimal(total_count)) * Decimal("100")
    return {
        "available_count": available_count,
        "total_count": total_count,
        "coverage_percentage": pct,
    }


def percent_of(part: Decimal | int, whole: Decimal | int) -> Decimal | None:
    w = Decimal(str(whole))
    if w == 0:
        return None
    return (Decimal(str(part)) / w) * Decimal("100")


def average_decimal(*, total: Decimal, count: int) -> Decimal | None:
    if count <= 0:
        return None
    return total / Decimal(count)


def average_int(*, total: int | Decimal, count: int) -> Decimal | None:
    if count <= 0:
        return None
    return Decimal(str(total)) / Decimal(count)


def ticket_medio(
    *,
    sum_customer_paid: Decimal,
    orders_with_paid: int,
) -> Decimal | None:
    """SUM(customer_paid_total) / COUNT(pedidos com customer_paid_total nao nulo)."""
    return average_decimal(total=sum_customer_paid, count=orders_with_paid)


def operational_cancellation_rate(
    *,
    cancelled_orders: int,
    total_orders: int,
) -> Decimal | None:
    if total_orders <= 0:
        return None
    return (Decimal(cancelled_orders) / Decimal(total_orders)) * Decimal("100")


def delay_rate(
    *,
    delayed_count: int,
    known_delay_count: int,
) -> Decimal | None:
    """Atrasados / pedidos com informacao de atraso conhecida."""
    if known_delay_count <= 0:
        return None
    return (Decimal(delayed_count) / Decimal(known_delay_count)) * Decimal("100")


def is_cancelled_status(status: str | None) -> bool:
    if not status:
        return False
    return status.strip().upper() in STATUS_CANCELLED


def is_promoted(
    *,
    store_promotion_value: Decimal | None,
    ifood_promotion_value: Decimal | None,
    network_promotion_value: Decimal | None = None,
) -> bool:
    """Deterministico: qualquer valor promocional > 0."""
    for v in (store_promotion_value, ifood_promotion_value, network_promotion_value):
        if v is not None and Decimal(str(v)) > 0:
            return True
    return False


def is_own_delivery(logistics_product: str | None) -> bool:
    if not logistics_product:
        return False
    token = "".join(
        ch for ch in logistics_product.upper().replace("-", " ") if ch.isalnum() or ch.isspace()
    ).strip()
    compact = " ".join(token.split())
    if compact in OWN_DELIVERY_TOKENS:
        return True
    return "ENTREGA PROPRIA" in compact or compact.endswith("PROPRIA")


def resolve_trend_granularity(
    ordered_from: datetime | None,
    ordered_to: datetime | None,
    requested: str | None = None,
) -> str:
    if requested in {"hour", "day", "week", "month"}:
        if requested == "hour":
            # Limite de seguranca mesmo se solicitado.
            if ordered_from and ordered_to:
                days = (ordered_to.date() - ordered_from.date()).days + 1
                if days > TREND_HOUR_MAX_DAYS:
                    return "day"
        return requested
    if ordered_from is None or ordered_to is None:
        return "day"
    days = (ordered_to.date() - ordered_from.date()).days + 1
    if days <= TREND_HOUR_MAX_DAYS:
        return "hour"
    if days <= TREND_DAY_MAX_DAYS:
        return "day"
    if days <= 370:
        return "week"
    return "month"


def period_days(ordered_from: datetime | None, ordered_to: datetime | None) -> int | None:
    if ordered_from is None or ordered_to is None:
        return None
    return (ordered_to.date() - ordered_from.date()).days + 1
