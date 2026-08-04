"""Classificador determinístico de lançamentos financeiros (Story 5.1)."""

from __future__ import annotations

from unicodedata import combining, normalize

from app.models.ifood_portal_financial_entry import (
    CLASSIFIER_VERSION,
    IfoodPortalFinancialCategory,
)

# Ordem importa: regras mais específicas primeiro.
_RULES: tuple[tuple[str, tuple[str, ...]], ...] = (
    (
        IfoodPortalFinancialCategory.ADVERTISING,
        ("pacote de anuncio", "pacote de anuncios", "anuncio", "ads", "publicidade"),
    ),
    (
        IfoodPortalFinancialCategory.TRANSACTION_FEE,
        ("taxa de transacao", "taxa transacao", "comissao de transacao"),
    ),
    (
        IfoodPortalFinancialCategory.SERVICE_FEE,
        ("taxa de servico", "taxa servico"),
    ),
    (
        IfoodPortalFinancialCategory.IFOOD_FEE,
        ("taxa ifood", "comissao ifood", "taxa de comissao"),
    ),
    (
        IfoodPortalFinancialCategory.LOGISTICS,
        ("frete", "logistica", "entrega sob demanda", "taxa de entrega"),
    ),
    (
        IfoodPortalFinancialCategory.STORE_PROMOTION,
        (
            "promocao custeada pela loja",
            "incentivo promocional da loja",
            "promocao da loja",
            "custeada pela loja",
        ),
    ),
    (
        IfoodPortalFinancialCategory.IFOOD_SUBSIDY,
        (
            "promocao custeada pelo ifood",
            "subsidio ifood",
            "incentivo promocional do ifood",
            "custeada pelo ifood",
            "subsidio",
        ),
    ),
    (
        IfoodPortalFinancialCategory.REIMBURSEMENT,
        ("ressarcimento", "indenizacao"),
    ),
    (
        IfoodPortalFinancialCategory.REFUND,
        ("reembolso",),
    ),
    (
        IfoodPortalFinancialCategory.RETENTION,
        ("retencao",),
    ),
    (
        IfoodPortalFinancialCategory.CANCELLATION,
        ("cancelamento", "cancelamento total", "cancelamento parcial"),
    ),
    (
        IfoodPortalFinancialCategory.ADJUSTMENT,
        ("ajuste", "correcao", "ocorencia", "ocorrencia"),
    ),
    (
        IfoodPortalFinancialCategory.FINANCIAL_INFLOW,
        ("entrada financeira", "repasse", "venda"),
    ),
    (
        IfoodPortalFinancialCategory.OTHER,
        ("desconto", "cobranca"),
    ),
)


def _fold(text: str) -> str:
    nfkd = normalize("NFKD", text.lower().strip())
    return "".join(c for c in nfkd if not combining(c))


def classify_financial_entry(
    *,
    trigger_event: str,
    entry_type: str,
    entry_description: str,
) -> tuple[str, str]:
    """
    Retorna (normalized_category, classification_rule_version).
    Desconhecido → unclassified (lançamento ainda é persistido).
    """
    haystack = _fold(f"{trigger_event} {entry_type} {entry_description}")
    for category, needles in _RULES:
        for needle in needles:
            if needle in haystack:
                return category, CLASSIFIER_VERSION
    return IfoodPortalFinancialCategory.UNCLASSIFIED, CLASSIFIER_VERSION
