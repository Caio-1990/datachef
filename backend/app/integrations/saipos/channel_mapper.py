"""Identificação de canal a partir do payload Saipos (fonte ERP).

Saipos alimenta apenas iFood, Goomer (incl. Abrahão) e bucket ``outros``.
Vendas Accon vindas do Saipos são ignoradas (API direta Accon).
Campo principal: ``partner_sale.desc_partner_sale`` (fallback ``desc_store_partner``).
"""

from __future__ import annotations

import re
from typing import Literal

SaiposChannel = Literal["ifood", "goomer", "outros"]

PARTNER_MAPPING: dict[SaiposChannel, tuple[str, ...]] = {
    "ifood": ("ifood", "i-food", "i food"),
    "goomer": ("goomer", "abrahão", "abraao", "abrahao"),
}


def _norm_text(value: object) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s


def _partner_sale_desc_normalized(sale: dict) -> str:
    partner = sale.get("partner_sale")
    if not isinstance(partner, dict):
        return ""
    raw = partner.get("desc_partner_sale")
    if raw is None or str(raw).strip() == "":
        raw = partner.get("desc_store_partner")
    return _norm_text(raw)


def identify_channel(sale: dict) -> SaiposChannel | None:
    """
    Retorna canal canônico para persistir em ``orders.source``, ou ``None`` para ignorar a venda.

    - Accon/Acco no texto do parceiro → ``None`` (não importar; já existe API Accon).
    - Sem descrição de parceiro → ``outros``.
    - Substrings em ``PARTNER_MAPPING`` para ifood / goomer (Abrahão → goomer).
    - Demais textos → ``outros``.
    """
    d = _partner_sale_desc_normalized(sale)
    if not d:
        return "outros"
    if "accon" in d or "acco" in d:
        return None
    for channel, keywords in PARTNER_MAPPING.items():
        if any(kw in d for kw in keywords):
            return channel
    return "outros"
