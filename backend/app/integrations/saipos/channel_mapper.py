"""Identificação de canal a partir do payload Saipos (fonte ERP).

Saipos alimenta apenas iFood, Goomer (incl. Abrahão) e bucket ``outros``.
Vendas Accon vindas do Saipos são ignoradas (API direta Accon).

- ``desc_partner_sale`` não vazio: define o canal (evita ``desc_store_partner`` genérico
  tipo "Loja iFood" conflitar com Goomer no mesmo registro).
- ``desc_partner_sale`` vazio: usa todos os textos do bloco ``partner_sale`` (ex.: canal
  só em ``desc_store_partner``).
- Detecção de Accon usa o texto combinado do parceiro.
"""

from __future__ import annotations

import re
import unicodedata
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


def _fold_ascii(s: str) -> str:
    """Remove acentos para casar 'Abrahão' / 'Abrahao' de forma robusta."""
    nfd = unicodedata.normalize("NFD", s)
    return "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")


def _partner_sale_combined_normalized(sale: dict) -> str:
    partner = sale.get("partner_sale")
    parts: list[str] = []
    if isinstance(partner, dict):
        for key in (
            "desc_partner_sale",
            "desc_store_partner",
            "nm_partner",
            "desc_partner",
            "nm_store_partner",
        ):
            raw = partner.get(key)
            if raw is not None and str(raw).strip():
                parts.append(str(raw))
    return _fold_ascii(_norm_text(" ".join(parts)))


def _desc_partner_sale_primary_normalized(sale: dict) -> str:
    partner = sale.get("partner_sale")
    if not isinstance(partner, dict):
        return ""
    raw = partner.get("desc_partner_sale")
    if raw is None or str(raw).strip() == "":
        return ""
    return _fold_ascii(_norm_text(raw))


def identify_channel(sale: dict) -> SaiposChannel | None:
    """
    Retorna canal canônico para persistir em ``orders.source``, ou ``None`` para ignorar a venda.

    - Accon/Acco no texto combinado do parceiro → ``None``.
    - Sem texto de parceiro → ``outros``.
    - Com ``desc_partner_sale`` preenchido: classifica só por esse campo (exceto Accon acima).
    - Sem ``desc_partner_sale``: classifica pelo texto combinado de ``partner_sale``.
    """
    combined = _partner_sale_combined_normalized(sale)
    if not combined:
        return "outros"
    if "accon" in combined or "acco" in combined:
        return None

    primary = _desc_partner_sale_primary_normalized(sale)
    bag = primary if primary else combined

    for channel, keywords in PARTNER_MAPPING.items():
        if any(_fold_ascii(_norm_text(kw)) in bag for kw in keywords):
            return channel
    return "outros"
