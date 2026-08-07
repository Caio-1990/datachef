"""Fórmulas — analytics de entregas iFood Portal (Story 7.1).

Reutiliza delay_rate / coverage_meta / ticket_medio / granularidade de Operação (4.2).
Não redefine atraso nem classificação de entrega própria de forma divergente.

Auditoria de campos (modelo ifood_portal_orders):
| Conceito                    | Persistido                    | Unidade   | Usável |
| --------------------------- | ----------------------------- | --------- | ------ |
| Produto logístico           | logistics_product             | string    | sim    |
| Tipo de entrega/modalidade  | delivery_type                 | string    | sim    |
| Responsável (derivado)      | logistics_product (%PROPRIA%) | —         | sim*   |
| Distância                   | distance_km                   | km        | sim    |
| Tempo realizado             | actual_delivery_seconds       | segundos  | sim    |
| Tempo prometido             | promised_delivery_seconds     | segundos  | info** |
| Atraso                      | delivery_delay_seconds        | segundos  | sim    |
| Taxa cobrada do cliente     | delivery_fee                  | Decimal   | sim    |
| ordered_at / store / status | ordered_at, store_id, status  | —         | sim    |

* Não existe coluna separada de responsável; mesma regra SQL da Operação.
** Campo populado pelo parser; NÃO usado para pontualidade nesta story
   (atraso usa delivery_delay_seconds; zero = no prazo/sem atraso informado; null = desconhecido).
"""

from __future__ import annotations

from decimal import Decimal

from app.services.ifood_portal_operations_formulas import (
    DEFAULT_STORE_TZ,
    NOT_INFORMED_LABEL,
    OWN_DELIVERY_TOKENS,
    PROJECT_TZ,
    WEEKDAY_LABELS_PT,
    coverage_meta,
    delay_rate,
    is_own_delivery,
    percent_of,
    resolve_trend_granularity,
    ticket_medio,
)

DISCLAIMER_PT = (
    "Os indicadores de entrega dependem dos campos disponiveis no relatorio de pedidos "
    "importado. Metricas sem cobertura suficiente sao sinalizadas. "
    "Taxa de entrega e o valor cobrado do cliente (nao custo logistico do restaurante). "
    "Atraso usa delivery_delay_seconds (>0 atrasado; 0 no prazo; null desconhecido). "
    "Nao calcula pontualidade contra tempo prometido nesta story."
)

DISTANCE_UNIT = "km"
DURATION_UNIT = "seconds"

# Faixas determinísticas de distância (km). Inclui null como "não informado".
DISTANCE_BANDS: list[tuple[str, Decimal | None, Decimal | None]] = [
    ("ate_1_km", Decimal("0"), Decimal("1")),
    ("1_a_3_km", Decimal("1"), Decimal("3")),
    ("3_a_5_km", Decimal("3"), Decimal("5")),
    ("5_a_8_km", Decimal("5"), Decimal("8")),
    ("acima_8_km", Decimal("8"), None),
    ("nao_informado", None, None),
]

DISTANCE_BAND_LABELS: dict[str, str] = {
    "ate_1_km": "Ate 1 km",
    "1_a_3_km": "Acima de 1 ate 3 km",
    "3_a_5_km": "Acima de 3 ate 5 km",
    "5_a_8_km": "Acima de 5 ate 8 km",
    "acima_8_km": "Acima de 8 km",
    "nao_informado": NOT_INFORMED_LABEL,
}

# Faixas de atraso (segundos). zero = no prazo; null = nao informado.
DELAY_BANDS: list[tuple[str, int | None, int | None]] = [
    ("on_time", 0, 0),  # == 0
    ("ate_5_min", 1, 300),
    ("5_a_10_min", 301, 600),
    ("10_a_20_min", 601, 1200),
    ("acima_20_min", 1201, None),
    ("nao_informado", None, None),
]

DELAY_BAND_LABELS: dict[str, str] = {
    "on_time": "No prazo ou adiantado (zero)",
    "ate_5_min": "Ate 5 minutos",
    "5_a_10_min": "5 a 10 minutos",
    "10_a_20_min": "10 a 20 minutos",
    "acima_20_min": "Acima de 20 minutos",
    "nao_informado": NOT_INFORMED_LABEL,
}

# Mediana: nao implementada nesta story (portabilidade SQLite/PG nos testes).
MEDIAN_SUPPORTED = False


def delivery_share_percent(*, delivery_orders: int, modality_known: int) -> Decimal | None:
    """Pedidos classificados como entrega / pedidos com modalidade conhecida."""
    return percent_of(delivery_orders, modality_known)


def avg_delay_among_delayed(*, delay_sum_seconds: Decimal | int, delayed_count: int) -> Decimal | None:
    """Media somente sobre atrasos positivos."""
    if delayed_count <= 0:
        return None
    return Decimal(str(delay_sum_seconds)) / Decimal(delayed_count)


def avg_delivery_fee(*, fee_sum: Decimal, fee_count: int) -> Decimal | None:
    """SUM(delivery_fee) / COUNT(delivery_fee nao nulo)."""
    if fee_count <= 0:
        return None
    return Decimal(str(fee_sum)) / Decimal(fee_count)


def optional_metric(
    *,
    value: Decimal | int | str | None,
    available_count: int,
    total_count: int,
) -> dict:
    available = available_count > 0 and value is not None
    return {
        "value": value if available else None,
        "available": available,
        "coverage": coverage_meta(available_count=available_count, total_count=total_count),
    }


__all__ = [
    "DEFAULT_STORE_TZ",
    "DELAY_BANDS",
    "DELAY_BAND_LABELS",
    "DISCLAIMER_PT",
    "DISTANCE_BANDS",
    "DISTANCE_BAND_LABELS",
    "DISTANCE_UNIT",
    "DURATION_UNIT",
    "MEDIAN_SUPPORTED",
    "NOT_INFORMED_LABEL",
    "OWN_DELIVERY_TOKENS",
    "PROJECT_TZ",
    "WEEKDAY_LABELS_PT",
    "avg_delay_among_delayed",
    "avg_delivery_fee",
    "coverage_meta",
    "delay_rate",
    "delivery_share_percent",
    "is_own_delivery",
    "optional_metric",
    "percent_of",
    "resolve_trend_granularity",
    "ticket_medio",
]
