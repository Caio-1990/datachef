"""Fórmulas — analytics de promoções iFood Portal (Story 8.1).

Auditoria de campos:
| Conceito | Persistido | Origem | Usável |
| --- | --- | --- | --- |
| Promoção loja (pedido) | store_promotion_value | pedidos | sim |
| Promoção iFood (pedido) | ifood_promotion_value | pedidos | sim |
| Promoção rede (pedido) | network_promotion_value | pedidos | sim (cobertura; soma opcional) |
| Indicador promocional | derivado (valores > 0) | pedidos | sim — mesma regra Operação |
| Tipo / campanha / cupom | — | — | **não** (ausentes no modelo) |
| items_value / customer_paid_total | próprios | pedidos | sim |
| ordered_at / store / status | próprios | pedidos | sim |
| store_promotion (conciliação) | normalized_category | financeiro | composição apenas |
| ifood_subsidy (conciliação) | normalized_category | financeiro | composição apenas |

Pedido promocionado (igual Operação 4.2):
  store_promotion_value > 0 OR ifood_promotion_value > 0 OR network_promotion_value > 0

Informação promocional conhecida: ao menos um dos três valores não-null.
Desconhecido: os três null.

Valor promocional observado no pedido (loja + iFood):
  COALESCE(store,0) + COALESCE(ifood,0)
  (network reportado à parte; não misturar com lançamentos financeiros)

Comparações ticket com/sem promoção são descritivas — causal_inference=false.
"""

from __future__ import annotations

from decimal import Decimal

from app.services.ifood_portal_operations_formulas import (
    DEFAULT_STORE_TZ,
    NOT_INFORMED_LABEL,
    PROJECT_TZ,
    STATUS_CANCELLED,
    WEEKDAY_LABELS_PT,
    coverage_meta,
    delay_rate,
    is_promoted,
    operational_cancellation_rate,
    percent_of,
    ticket_medio,
)
from app.services.ifood_portal_overview_formulas import (
    iter_months,
    month_label,
    month_ordered_bounds,
    parse_month_bound,
)

DISCLAIMER_PT = (
    "As comparacoes entre pedidos com e sem promocao sao descritivas e nao demonstram "
    "que a promocao causou a diferenca observada. "
    "Valores promocionais dos pedidos e lancamentos da conciliacao financeira possuem "
    "origens e momentos diferentes e podem nao coincidir. "
    "Nao calcula ROI, vendas incrementais nem atribuicao causal."
)

CAUSAL_INFERENCE = False

# Categorias financeiras reutilizadas (Story 5.2) — composição apenas.
FIN_STORE_PROMOTION = "store_promotion"
FIN_IFOOD_SUBSIDY = "ifood_subsidy"


def promotional_value_order_line(
    *,
    store_promotion_value: Decimal | None,
    ifood_promotion_value: Decimal | None,
) -> Decimal:
    """Soma loja+iFood com coalesce 0 apenas para componentes da linha."""
    s = Decimal("0") if store_promotion_value is None else Decimal(str(store_promotion_value))
    i = Decimal("0") if ifood_promotion_value is None else Decimal(str(ifood_promotion_value))
    return s + i


def promo_known(*, store, ifood, network) -> bool:
    return store is not None or ifood is not None or network is not None


def ticket_delta(
    *,
    ticket_with: Decimal | None,
    ticket_without: Decimal | None,
) -> tuple[Decimal | None, Decimal | None]:
    if ticket_with is None or ticket_without is None:
        return None, None
    absolute = ticket_with - ticket_without
    if ticket_without == 0:
        return absolute, None
    pct = (absolute / ticket_without) * Decimal("100")
    return absolute, pct


def promoted_share_percent(*, promoted: int, known: int) -> Decimal | None:
    return percent_of(promoted, known)


__all__ = [
    "CAUSAL_INFERENCE",
    "DEFAULT_STORE_TZ",
    "DISCLAIMER_PT",
    "FIN_IFOOD_SUBSIDY",
    "FIN_STORE_PROMOTION",
    "NOT_INFORMED_LABEL",
    "PROJECT_TZ",
    "STATUS_CANCELLED",
    "WEEKDAY_LABELS_PT",
    "coverage_meta",
    "delay_rate",
    "is_promoted",
    "iter_months",
    "month_label",
    "month_ordered_bounds",
    "operational_cancellation_rate",
    "parse_month_bound",
    "percent_of",
    "promo_known",
    "promoted_share_percent",
    "promotional_value_order_line",
    "ticket_delta",
    "ticket_medio",
]
