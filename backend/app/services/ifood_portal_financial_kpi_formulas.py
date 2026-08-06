"""Constantes e fórmulas de KPIs financeiros iFood Portal (Story 5.2).

Competência = primeiro dia do mês (mensal). Não há granularidade diária inventada.
Não calcula repasse bancário / depósito / DRE contábil.
"""

from __future__ import annotations

from decimal import Decimal

from app.models.ifood_portal_financial_entry import IfoodPortalFinancialCategory as Cat

# Categorias cuja soma de `amount` (com sinal) representa entradas financeiras.
INFLOW_CATEGORIES: frozenset[str] = frozenset({Cat.FINANCIAL_INFLOW})

# Custos do canal: somados em valor absoluto |amount| para cards/gráficos de custo.
# NÃO inclui: adjustment, refund, reimbursement, ifood_subsidy, unclassified, other, financial_inflow.
CHANNEL_COST_CATEGORIES: frozenset[str] = frozenset(
    {
        Cat.STORE_PROMOTION,
        Cat.IFOOD_FEE,
        Cat.TRANSACTION_FEE,
        Cat.SERVICE_FEE,
        Cat.LOGISTICS,
        Cat.ADVERTISING,
        Cat.RETENTION,
        Cat.CANCELLATION,
    }
)

CATEGORY_LABELS_PT: dict[str, str] = {
    Cat.FINANCIAL_INFLOW: "Entradas financeiras",
    Cat.IFOOD_SUBSIDY: "Subsídios do iFood",
    Cat.STORE_PROMOTION: "Promoções custeadas pela loja",
    Cat.IFOOD_FEE: "Taxas iFood",
    Cat.TRANSACTION_FEE: "Taxas de transação",
    Cat.SERVICE_FEE: "Taxas de serviço",
    Cat.LOGISTICS: "Custos logísticos",
    Cat.ADVERTISING: "Anúncios",
    Cat.RETENTION: "Retenções",
    Cat.CANCELLATION: "Cancelamentos financeiros",
    Cat.ADJUSTMENT: "Ajustes",
    Cat.REFUND: "Reembolsos",
    Cat.REIMBURSEMENT: "Ressarcimentos",
    Cat.OTHER: "Outros",
    Cat.UNCLASSIFIED: "Não classificados",
}

DISCLAIMER_PT = (
    "Os valores representam os lançamentos presentes nos relatórios importados do iFood "
    "e não substituem a conciliação com o extrato bancário."
)


def sum_signed(amounts: list[Decimal] | None) -> Decimal:
    """Resultado líquido / totais por categoria: soma de amount com sinal original."""
    total = Decimal("0")
    for a in amounts or []:
        total += a if isinstance(a, Decimal) else Decimal(str(a))
    return total


def abs_cost_total(amounts: list[Decimal] | None) -> Decimal:
    """Custo do canal: soma dos |amount| das categorias de custo."""
    total = Decimal("0")
    for a in amounts or []:
        val = a if isinstance(a, Decimal) else Decimal(str(a))
        total += abs(val)
    return total


def channel_cost_percent(
    *,
    channel_costs_abs: Decimal,
    financial_inflows_positive: Decimal,
) -> Decimal | None:
    """
    custos absolutos do canal / entradas financeiras positivas.
    Retorna None se denominador zero. Não divide pelo resultado líquido.
    """
    if financial_inflows_positive <= 0:
        return None
    return (channel_costs_abs / financial_inflows_positive) * Decimal("100")


def percent_of(part: Decimal, whole: Decimal) -> Decimal | None:
    if whole == 0:
        return None
    return (part / whole) * Decimal("100")
