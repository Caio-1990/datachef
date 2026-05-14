"""Identificação de canal a partir do payload Saipos (anti-duplicação com Accon/iFood/Goomer)."""

from __future__ import annotations

import logging
import re
from typing import Literal

logger = logging.getLogger(__name__)

SaiposChannel = Literal["ifood", "accon", "goomer", "saipos"]

PARTNER_MAPPING = {
    "ifood": ["ifood", "i-food", "i food"],
    "accon": ["accon", "accon delivery", "acco"],
    "goomer": ["goomer", "abrahão", "abraao"],
}

_PRESENCIAL_SALE_TYPES = frozenset({2, 3, 4})


def _norm_text(value: object) -> str:
    if value is None:
        return ""
    s = str(value).strip().lower()
    s = re.sub(r"\s+", " ", s)
    return s


def identify_channel(sale: dict) -> str:
    """Identifica o canal de venda baseado em desc_store_partner e id_sale_type."""
    partner = sale.get("partner_sale")
    raw = ""
    if isinstance(partner, dict):
        raw = partner.get("desc_store_partner") or ""
    partner_name = str(raw).lower()

    for channel, keywords in PARTNER_MAPPING.items():
        if any(keyword in partner_name for keyword in keywords):
            return channel

    sale_type = sale.get("id_sale_type")
    try:
        st = int(sale_type) if sale_type is not None else None
    except (TypeError, ValueError):
        st = None
    if st in _PRESENCIAL_SALE_TYPES:
        return "saipos_presencial"
    if st == 1:
        return "saipos_delivery_proprio"

    return "saipos_presencial"


def resolve_saipos_channel(*, sale: dict) -> SaiposChannel:
    """
    Usa ``partner_sale.desc_store_partner`` e ``id_sale_type`` conforme especificação.
    Mapeamento flexível em ``PARTNER_MAPPING``; presencial vs delivery próprio via ``identify_channel``.
    """
    partner = sale.get("partner_sale")
    desc = ""
    if isinstance(partner, dict):
        desc = _norm_text(partner.get("desc_store_partner"))

    label = identify_channel(sale)
    if label in ("ifood", "accon", "goomer"):
        return label  # type: ignore[return-value]

    if desc:
        matched = any(kw in desc for kws in PARTNER_MAPPING.values() for kw in kws)
        if not matched:
            logger.warning("Saipos: desc_store_partner nao reconhecido desc=%r id_sale=%s", desc, sale.get("id_sale"))

    return "saipos"
