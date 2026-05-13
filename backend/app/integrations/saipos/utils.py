"""Utilitários de data/hora e normalização de payloads Saipos (timezone America/Sao_Paulo)."""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

BR_TZ = ZoneInfo("America/Sao_Paulo")


def format_saipos_query_datetime(dt: datetime) -> str:
    """
    Converte instante (UTC ou outro fuso) para string de filtro da API:
    ``YYYY-MM-DDTHH:MM:SS`` no relógio de São Paulo (sem sufixo de offset), como nos exemplos oficiais.
    """
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=UTC)
    local = dt.astimezone(BR_TZ)
    return local.strftime("%Y-%m-%dT%H:%M:%S")


def parse_saipos_datetime(raw: object | None) -> datetime:
    """
    Converte datetime retornado pela Saipos (em geral naive, horário de Brasília) para UTC aware.
    Aceita ``T`` ou espaço entre data e hora.
    """
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return datetime.now(BR_TZ).astimezone(UTC)
    s = str(raw).strip()
    if s.endswith("Z") or s.endswith("z"):
        s = s[:-1] + "+00:00"
    elif " " in s and "T" not in s:
        s = s.replace(" ", "T", 1)
    try:
        dt = datetime.fromisoformat(s)
    except ValueError:
        return datetime.now(BR_TZ).astimezone(UTC)
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=BR_TZ)
    return dt.astimezone(UTC)


def flatten_saipos_sales_items_rows(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """
    Expande respostas onde cada elemento é um bloco com ``id_sale`` e lista ``items``
    (formato documentado) em linhas planas com ``id_sale`` em cada item.
    Se não houver ``items``, mantém a linha como está (formato flat legado).
    """
    out: list[dict[str, Any]] = []
    for row in rows:
        if not isinstance(row, dict):
            continue
        sid = row.get("id_sale")
        nested = row.get("items")
        if isinstance(nested, list) and nested:
            for it in nested:
                if isinstance(it, dict):
                    merged = {**it, "id_sale": sid if sid is not None else it.get("id_sale")}
                    out.append(merged)
        else:
            out.append(row)
    return out
