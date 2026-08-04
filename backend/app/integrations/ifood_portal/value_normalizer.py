"""Normalização de valores monetários e strings (Story 4.1)."""

from __future__ import annotations

import re
from decimal import Decimal, InvalidOperation

from app.integrations.ifood_portal.column_normalizer import cell_to_str

_CURRENCY_JUNK = re.compile(r"[R$\s]")


def normalize_text(value: object | None, *, preserve_leading_zeros: bool = False) -> str | None:
    """Trim; vazio/`-` → None. IDs como texto (não converter float)."""
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer() and not preserve_leading_zeros:
        text = str(int(value))
    elif isinstance(value, int) and not preserve_leading_zeros:
        text = str(value)
    else:
        # short ID / UUID: se Excel trouxe float, evita 123.0
        if isinstance(value, float) and value.is_integer():
            text = str(int(value))
        else:
            text = str(value).strip()
    text = text.strip()
    if not text or text == "-":
        return None
    return text


def normalize_short_id(value: object | None) -> str | None:
    """Preserva zeros à esquerda quando vier como string."""
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        # Excel pode perder zeros; melhor esforço
        return str(int(value))
    if isinstance(value, int):
        return str(value)
    text = str(value).strip()
    if not text or text == "-":
        return None
    # Não remover zeros à esquerda
    return text


def parse_money(value: object | None) -> Decimal | None:
    """None se vazio. Raises ValueError se inválido. Preserva sinal; (12,50) → negativo."""
    if value is None:
        return None
    if isinstance(value, Decimal):
        return value
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return Decimal(str(value))
    text = cell_to_str(value)
    if text is None:
        return None
    cleaned = _CURRENCY_JUNK.sub("", text)
    if not cleaned:
        return None
    negative = False
    if cleaned.startswith("(") and cleaned.endswith(")"):
        negative = True
        cleaned = cleaned[1:-1]
    # 1.234,56 → 1234.56 | 12,50 → 12.50 | 12.50 → 12.50
    if "," in cleaned and "." in cleaned:
        cleaned = cleaned.replace(".", "").replace(",", ".")
    elif "," in cleaned:
        cleaned = cleaned.replace(",", ".")
    try:
        amount = Decimal(cleaned)
    except InvalidOperation as exc:
        raise ValueError(f"valor monetario invalido: {text[:40]}") from exc
    return -amount if negative else amount


def mask_cnpj(value: object | None) -> str | None:
    """Mascarar CNPJ: mantém só dígitos finais. Não persiste completo."""
    text = cell_to_str(value)
    if text is None:
        return None
    digits = re.sub(r"\D", "", text)
    if len(digits) < 4:
        return "****"
    return f"**.***.***/****-{digits[-2:]}"


def parse_duration_minutes_to_seconds(value: object | None) -> int | None:
    """Planilha em minutos → segundos inteiros. None se vazio."""
    if value is None:
        return None
    if isinstance(value, (int, float)) and not isinstance(value, bool):
        return int(round(float(value) * 60))
    text = cell_to_str(value)
    if text is None:
        return None
    money = parse_money(text)
    if money is None:
        return None
    return int(round(float(money) * 60))
