"""Normalização de datas/horas — pedidos Portal (Story 4.1)."""

from __future__ import annotations

import re
from datetime import UTC, date, datetime
from zoneinfo import ZoneInfo

from app.integrations.ifood_portal.column_normalizer import cell_to_str

_DEFAULT_TZ = ZoneInfo("America/Sao_Paulo")

_DT_BR = re.compile(
    r"^(\d{2})/(\d{2})/(\d{4})(?:\s+(\d{2}):(\d{2})(?::(\d{2}))?)?$"
)
_DT_ISO = re.compile(
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2})(?::(\d{2}))?)?"
)


def parse_ordered_at(
    value: object | None,
    *,
    timezone_name: str = "America/Sao_Paulo",
) -> datetime:
    """
    Aceita datetime Excel nativo ou string BR/ISO.
    Interpreta naive como timezone da store (default America/Sao_Paulo)
    e retorna timestamptz em UTC.
    Raises ValueError se inválido ou ausente.
    """
    if value is None:
        raise ValueError("data/hora ausente")

    try:
        tz = ZoneInfo(timezone_name) if timezone_name else _DEFAULT_TZ
    except Exception:  # noqa: BLE001
        tz = _DEFAULT_TZ

    local_dt: datetime | None = None

    if isinstance(value, datetime):
        local_dt = value
    elif isinstance(value, date):
        local_dt = datetime(value.year, value.month, value.day)
    else:
        text = cell_to_str(value)
        if text is None:
            raise ValueError("data/hora ausente")
        m = _DT_BR.match(text)
        if m:
            d, mo, y = int(m.group(1)), int(m.group(2)), int(m.group(3))
            hh = int(m.group(4) or 0)
            mm = int(m.group(5) or 0)
            ss = int(m.group(6) or 0)
            local_dt = datetime(y, mo, d, hh, mm, ss)
        else:
            m = _DT_ISO.match(text)
            if m:
                y, mo, d = int(m.group(1)), int(m.group(2)), int(m.group(3))
                hh = int(m.group(4) or 0)
                mm = int(m.group(5) or 0)
                ss = int(m.group(6) or 0)
                local_dt = datetime(y, mo, d, hh, mm, ss)

    if local_dt is None:
        raise ValueError("data/hora invalida")

    if local_dt.tzinfo is None:
        local_dt = local_dt.replace(tzinfo=tz)
    return local_dt.astimezone(UTC)
