from __future__ import annotations

import re

_ORIGIN_ID_RE = re.compile(r"\(Id\.\s*([^)]+)\)", re.IGNORECASE)


def parse_origin_from_notes(notes: str) -> tuple[str | None, str | None]:
    """Infere canal a partir das notas Foody (Open Delivery / marketplaces).

    Ordem de precedência:
    1. Pago Site Online -> canal Accon (valor canônico ``accon``, alinhado a ``OrderSource.ACCON``).
    2. Texto explícito goomer / ifood / accon(acco).
    3. Padrão ``(Id. 123...)`` sem Pago Site Online -> iFood (pedido marketplace na delegação Foody).
    """
    text = (notes or "").strip()
    lowered = text.lower()

    origin_external_id: str | None = None
    match = _ORIGIN_ID_RE.search(text)
    if match:
        candidate = match.group(1).strip()
        if candidate:
            origin_external_id = candidate

    if not text:
        return None, None

    if "pago site online" in lowered:
        return "accon", origin_external_id

    if "goomer" in lowered:
        return "goomer", origin_external_id
    if "ifood" in lowered:
        return "ifood", origin_external_id
    if "accon" in lowered or "acco" in lowered:
        return "accon", origin_external_id

    if origin_external_id:
        return "ifood", origin_external_id

    return None, origin_external_id
