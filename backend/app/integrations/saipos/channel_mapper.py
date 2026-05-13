"""Identificação de canal a partir do payload Saipos (anti-duplicação com Accon/iFood/Goomer)."""

from __future__ import annotations

import logging
import re
from typing import Literal

logger = logging.getLogger(__name__)

SaiposChannel = Literal["ifood", "accon", "goomer", "saipos"]

_PRESENCIAL_SALE_TYPES = frozenset({2, 3, 4})


def _norm_text(value: object) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s


def resolve_saipos_channel(*, sale: dict) -> SaiposChannel:
    """
    Usa ``partner_sale.desc_store_partner`` e ``id_sale_type`` conforme especificação.
    Valores de parceiro ainda não confirmados pela Saipos: heurística por substring.
    """
    partner = sale.get("partner_sale")
    desc = ""
    if isinstance(partner, dict):
        desc = _norm_text(partner.get("desc_store_partner"))

    if desc:
        if "ifood" in desc:
            return "ifood"
        if "accon" in desc or "acco" in desc:
            return "accon"
        if "goomer" in desc:
            return "goomer"
        logger.warning("Saipos: desc_store_partner nao reconhecido desc=%r id_sale=%s", desc, sale.get("id_sale"))

    raw_type = sale.get("id_sale_type")
    try:
        st = int(raw_type) if raw_type is not None else None
    except (TypeError, ValueError):
        st = None
    if st in _PRESENCIAL_SALE_TYPES and not desc:
        return "saipos"
    return "saipos"
