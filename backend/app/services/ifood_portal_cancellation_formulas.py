"""Fórmulas e constantes — analytics de cancelamentos iFood Portal (Story 6.2).

Dimensão temporal padrão: ordered_at (cancelled_at não é preenchido no layout atual).
Valor oficial: cancellation_value_with_delivery (nunca somar com cancellation_value).
Pedidos afetados (KPI principal): COUNT DISTINCT ifood_portal_order_id (somente vinculados).
Unresolved: métrica separada; não entra no numerador da taxa.
"""

from __future__ import annotations

from datetime import date, datetime, timedelta
from decimal import Decimal
from zoneinfo import ZoneInfo

from app.models.ifood_portal_cancellation import IfoodPortalCancellationMatchMethod as Match

DISCLAIMER_PT = (
    "O valor cancelado não representa necessariamente a perda financeira líquida. "
    "Ressarcimentos, retenções, ajustes e reembolsos devem ser analisados na conciliação financeira."
)

# Prazo próximo: até N dias corridos (America/Sao_Paulo).
CONTEST_DUE_SOON_DAYS = 3
PROJECT_TZ = ZoneInfo("America/Sao_Paulo")

LINKED_MATCH_METHODS: frozenset[str] = frozenset(
    {Match.EXACT, Match.TIME_WINDOW}
)

MATCH_LABELS_PT: dict[str, str] = {
    Match.EXACT: "Exato",
    Match.TIME_WINDOW: "Janela temporal",
    Match.UNRESOLVED: "Não resolvido",
}


def official_cancellation_amount(
    *,
    cancellation_value_with_delivery: Decimal | None,
    cancellation_value: Decimal | None = None,
) -> Decimal:
    """Valor oficial da ocorrência: with_delivery (obrigatório no layout). Nunca soma os dois."""
    if cancellation_value_with_delivery is not None:
        return (
            cancellation_value_with_delivery
            if isinstance(cancellation_value_with_delivery, Decimal)
            else Decimal(str(cancellation_value_with_delivery))
        )
    if cancellation_value is not None:
        return (
            cancellation_value
            if isinstance(cancellation_value, Decimal)
            else Decimal(str(cancellation_value))
        )
    return Decimal("0")


def cancellation_rate(
    *,
    distinct_linked_affected_orders: int,
    total_orders: int,
) -> Decimal | None:
    """pedidos distintos vinculados com cancelamento / pedidos totais. Null se denominador 0."""
    if total_orders <= 0:
        return None
    return (Decimal(distinct_linked_affected_orders) / Decimal(total_orders)) * Decimal("100")


def percent_of(part: Decimal | int, whole: Decimal | int) -> Decimal | None:
    w = Decimal(str(whole))
    if w == 0:
        return None
    return (Decimal(str(part)) / w) * Decimal("100")


def average_value(*, total: Decimal, occurrences: int) -> Decimal | None:
    if occurrences <= 0:
        return None
    return total / Decimal(occurrences)


def contest_deadline_bucket(
    deadline: date | None,
    *,
    today: date | None = None,
    due_soon_days: int = CONTEST_DUE_SOON_DAYS,
) -> str:
    """future | due_soon | expired | no_deadline (data civil em America/Sao_Paulo)."""
    if deadline is None:
        return "no_deadline"
    ref = today or datetime.now(PROJECT_TZ).date()
    if deadline < ref:
        return "expired"
    if deadline <= ref + timedelta(days=due_soon_days):
        return "due_soon"
    return "future"


def contestable_rate(
    *,
    contestable_count: int,
    known_contestability_count: int,
) -> Decimal | None:
    """contestáveis / ocorrências com contestabilidade conhecida."""
    if known_contestability_count <= 0:
        return None
    return (Decimal(contestable_count) / Decimal(known_contestability_count)) * Decimal("100")
