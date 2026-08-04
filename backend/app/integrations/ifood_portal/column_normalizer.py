"""Normalização controlada de cabeçalhos de planilha (Story 3.3)."""

from __future__ import annotations

import re
import unicodedata

# Pontuação previsível removida após lower/trim — não confundir colunas distintas.
_PUNCT_RE = re.compile(r"[_\-./\\|:;,&()\[\]{}'\"`´]+")
_SPACE_RE = re.compile(r"\s+")
_INVISIBLE = {
    "\u200b",  # zero-width space
    "\u200c",
    "\u200d",
    "\ufeff",  # BOM
    "\u00a0",  # nbsp → space via replace below
}


def strip_accents(value: str) -> str:
    decomposed = unicodedata.normalize("NFKD", value)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch))


def normalize_header(value: object | None) -> str:
    """Normaliza cabeçalho para comparação (não altera o original guardado à parte)."""
    if value is None:
        return ""
    text = str(value)
    for ch in _INVISIBLE:
        text = text.replace(ch, "")
    text = text.replace("\u00a0", " ")
    text = text.replace("\r", " ").replace("\n", " ").replace("\t", " ")
    text = text.strip().lower()
    text = strip_accents(text)
    text = _PUNCT_RE.sub(" ", text)
    text = _SPACE_RE.sub(" ", text).strip()
    return text


def cell_to_str(value: object | None) -> str | None:
    if value is None:
        return None
    if isinstance(value, float) and value.is_integer():
        text = str(int(value))
    else:
        text = str(value).strip()
    if not text or text == "-":
        return None
    return text
