"""Normalização de datas/horas — pedidos e financeiro Portal."""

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
    r"^(\d{4})-(\d{2})-(\d{2})(?:[T\s](\d{2}):(\d{2})(?::(\d{2}))?(?:\.\d+)?(?:Z|[+-]\d{2}:?\d{2})?)?$"
)
_COMPETENCE_YM = re.compile(r"^(\d{4})-(\d{2})$")
_COMPETENCE_MY = re.compile(r"^(\d{2})/(\d{4})$")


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
        # ISO com offset/Z
        if "T" in text or text.endswith("Z") or "+" in text[10:]:
            try:
                iso = text.replace("Z", "+00:00")
                local_dt = datetime.fromisoformat(iso)
            except ValueError:
                local_dt = None
        if local_dt is None:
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


def parse_competence(value: object | None) -> date:
    """
    Competência mensal → date no primeiro dia do mês (YYYY-MM-01).
    Aceita: '2026-07', '07/2026', '2026-07-01', date/datetime Excel.
    Raises ValueError se inválido/ausente.
    """
    if value is None:
        raise ValueError("competencia ausente")

    if isinstance(value, datetime):
        return date(value.year, value.month, 1)
    if isinstance(value, date):
        return date(value.year, value.month, 1)

    text = cell_to_str(value)
    if text is None:
        raise ValueError("competencia ausente")

    m = _COMPETENCE_YM.match(text)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if not (1 <= mo <= 12):
            raise ValueError("competencia invalida")
        return date(y, mo, 1)

    m = _COMPETENCE_MY.match(text)
    if m:
        mo, y = int(m.group(1)), int(m.group(2))
        if not (1 <= mo <= 12):
            raise ValueError("competencia invalida")
        return date(y, mo, 1)

    m = _DT_ISO.match(text)
    if m:
        y, mo = int(m.group(1)), int(m.group(2))
        if not (1 <= mo <= 12):
            raise ValueError("competencia invalida")
        return date(y, mo, 1)

    m = _DT_BR.match(text)
    if m:
        mo, y = int(m.group(2)), int(m.group(3))
        if not (1 <= mo <= 12):
            raise ValueError("competencia invalida")
        return date(y, mo, 1)

    raise ValueError("competencia invalida")


def parse_optional_date(value: object | None) -> date | None:
    """Date opcional; None se vazio. Raises ValueError se presente e inválido."""
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = cell_to_str(value)
    if text is None:
        return None
    m = _DT_ISO.match(text)
    if m:
        return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
    m = _DT_BR.match(text)
    if m:
        return date(int(m.group(3)), int(m.group(2)), int(m.group(1)))
    raise ValueError("data invalida")


def parse_optional_datetime_utc(
    value: object | None,
    *,
    timezone_name: str = "America/Sao_Paulo",
) -> datetime | None:
    """Datetime opcional → UTC. None se vazio."""
    if value is None:
        return None
    if not isinstance(value, (datetime, date)) and cell_to_str(value) is None:
        return None
    return parse_ordered_at(value, timezone_name=timezone_name)