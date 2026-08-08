"""Mapeamento de linha → cancelamento Portal (Story 6.1)."""

from __future__ import annotations

import hashlib
import re
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal
from unicodedata import combining, normalize

from app.integrations.ifood_portal.datetime_normalizer import (
    parse_optional_date,
    parse_ordered_at,
)
from app.integrations.ifood_portal.error_codes import IfoodPortalCancellationsErrorCode
from app.integrations.ifood_portal.value_normalizer import (
    normalize_short_id,
    normalize_text,
    parse_money,
)
from app.models.ifood_portal_cancellation import (
    IfoodPortalCancellationMatchMethod,
    IfoodPortalCancellationType,
)

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")

_YES = frozenset({"sim", "s", "yes", "true", "1"})
_NO = frozenset({"nao", "não", "n", "no", "false", "0", "-"})


@dataclass
class MapCancellationError:
    code: IfoodPortalCancellationsErrorCode
    message: str
    field_name: str | None = None
    preview: str | None = None


@dataclass
class MappedCancellationProps:
    ifood_order_short_id: str
    ordered_at: datetime
    external_store_id: str
    order_status: str
    cancellation_type: str
    is_total_cancellation: bool
    is_partial_cancellation: bool
    cancellation_reason: str
    cancellation_value_with_delivery: Decimal
    external_store_name: str | None = None
    brand_name: str | None = None
    cancellation_origin: str | None = None
    cancellation_value: Decimal | None = None
    order_value: Decimal | None = None
    cancelled_items_text: str | None = None
    shift: str | None = None
    hour_group: str | None = None
    impacted_super: str | None = None
    is_contestable: bool | None = None
    contest_deadline: date | None = None
    contest_status: str | None = None
    contest_block_reason: str | None = None
    negotiation_attempted: str | None = None
    store_requested_contest: str | None = None
    cancellation_fingerprint: str = ""
    # matching — preenchido no service
    ifood_portal_order_id: str | None = None
    ifood_order_uuid: str | None = None
    match_method: str = IfoodPortalCancellationMatchMethod.UNRESOLVED
    match_time_difference_seconds: int | None = None
    # warnings opcionais do map (ex.: prazo inválido)
    map_warnings: list[MapCancellationError] = field(default_factory=list)


def _cell(row: tuple[object | None, ...], col_map: dict[str, int], key: str) -> object | None:
    idx = col_map.get(key)
    if idx is None or idx >= len(row):
        return None
    return row[idx]


def _preview(value: object | None, max_len: int = 80) -> str | None:
    if value is None:
        return None
    text = _CTRL.sub("", str(value).strip())
    if not text:
        return None
    return text[: max_len - 1] + "…" if len(text) > max_len else text


def _sanitize(value: str | None, *, max_len: int) -> str | None:
    if value is None:
        return None
    text = _CTRL.sub("", value).strip()
    if not text or text == "-":
        return None
    return text[:max_len]


def _fold(text: str) -> str:
    """Normaliza para comparação: lower, sem acentos, espaços colapsados."""
    nfkd = normalize("NFKD", text.lower().strip())
    plain = "".join(c for c in nfkd if not combining(c))
    return " ".join(plain.split())


# Aliases evidenciados no dicionário + amostra real do Portal (Story H1 / 9.1).
# "CANCELADO" na coluna Status do pedido = cancelamento total (48/84 na amostra).
_TOTAL_ALIASES = frozenset(
    {
        "total",
        "tot",
        "cancelamento total",
        "cancelado",
    }
)
_PARTIAL_ALIASES = frozenset(
    {
        "parcial",
        "partial",
        "cancelamento parcial",
    }
)


def normalize_cancellation_type(status_raw: str) -> tuple[str, bool, bool]:
    """
    Status da planilha → (cancellation_type, is_total, is_partial).

    Valores legítimos do Portal (ex.: CANCELADO, CANCELAMENTO PARCIAL, TOTAL,
    PARCIAL) mapeiam de forma determinística. Valores desconhecidos retornam
    ``unknown`` (não rejeitam a linha); o caller deve registrar warning.
    Não inferir pelo valor monetário.
    """
    folded = _fold(status_raw)
    if folded in _TOTAL_ALIASES:
        return IfoodPortalCancellationType.TOTAL, True, False
    if folded in _PARTIAL_ALIASES:
        return IfoodPortalCancellationType.PARTIAL, False, True
    return IfoodPortalCancellationType.UNKNOWN, False, False


def is_known_cancellation_type(cancellation_type: str) -> bool:
    return cancellation_type in {
        IfoodPortalCancellationType.TOTAL,
        IfoodPortalCancellationType.PARTIAL,
    }


def parse_optional_bool_pt(value: object | None) -> bool | None:
    text = normalize_text(value)
    if text is None:
        return None
    folded = _fold(text)
    if folded in _YES:
        return True
    if folded in _NO:
        return False
    return None


def compute_cancellation_fingerprint(
    *,
    tenant_id: str,
    store_id: str,
    short_id: str,
    ordered_at: datetime,
    cancellation_type: str,
    reason: str,
    amount: Decimal,
    order_status: str,
) -> str:
    parts = [
        tenant_id,
        store_id,
        short_id,
        ordered_at.isoformat(),
        cancellation_type,
        reason,
        format(amount, "f"),
        order_status,
    ]
    return hashlib.sha256("|".join(parts).encode("utf-8")).hexdigest()


def map_cancellation_row(
    row: tuple[object | None, ...],
    *,
    col_map: dict[str, int],
    timezone_name: str = "America/Sao_Paulo",
) -> tuple[MappedCancellationProps | None, MapCancellationError | None]:
    warnings: list[MapCancellationError] = []
    try:
        store_id = normalize_text(_cell(row, col_map, "external_store_id"))
        if store_id is None:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_STORE_MISSING,
                "Id da loja ausente.",
                field_name="external_store_id",
            )

        short_id = normalize_short_id(_cell(row, col_map, "ifood_order_short_id"))
        if short_id is None:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_SHORT_ID_MISSING,
                "Id curto do pedido ausente.",
                field_name="ifood_order_short_id",
            )

        try:
            ordered_at = parse_ordered_at(
                _cell(row, col_map, "ordered_at"), timezone_name=timezone_name
            )
        except ValueError:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_ORDER_DATE_INVALID,
                "Data/hora do pedido invalida.",
                field_name="ordered_at",
                preview=_preview(_cell(row, col_map, "ordered_at")),
            )

        status_raw = _sanitize(normalize_text(_cell(row, col_map, "status")), max_len=80)
        if status_raw is None:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_STATUS_MISSING,
                "Status do pedido ausente.",
                field_name="status",
            )
        cancellation_type, is_total, is_partial = normalize_cancellation_type(status_raw)
        if cancellation_type == IfoodPortalCancellationType.UNKNOWN:
            warnings.append(
                MapCancellationError(
                    IfoodPortalCancellationsErrorCode.CANCELLATION_TYPE_INVALID,
                    "Tipo de cancelamento (status) nao mapeado para total/parcial; "
                    "ocorrencia persistida como unknown.",
                    field_name="status",
                    preview=_preview(status_raw),
                )
            )

        reason = _sanitize(normalize_text(_cell(row, col_map, "reason")), max_len=500)
        if reason is None:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_REASON_MISSING,
                "Motivo do cancelamento ausente.",
                field_name="reason",
            )

        try:
            amount = parse_money(_cell(row, col_map, "cancellation_total_with_delivery"))
        except ValueError:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_VALUE_INVALID,
                "Valor do cancelamento invalido.",
                field_name="cancellation_total_with_delivery",
                preview=_preview(_cell(row, col_map, "cancellation_total_with_delivery")),
            )
        if amount is None:
            return None, MapCancellationError(
                IfoodPortalCancellationsErrorCode.CANCELLATION_VALUE_INVALID,
                "Valor do cancelamento ausente.",
                field_name="cancellation_total_with_delivery",
            )

        try:
            order_value = parse_money(_cell(row, col_map, "order_value"))
        except ValueError:
            order_value = None
            warnings.append(
                MapCancellationError(
                    IfoodPortalCancellationsErrorCode.CANCELLATION_VALUE_INVALID,
                    "Valor do pedido opcional invalido; ignorado.",
                    field_name="order_value",
                    preview=_preview(_cell(row, col_map, "order_value")),
                )
            )

        contest_deadline: date | None = None
        raw_deadline = _cell(row, col_map, "contest_deadline")
        if raw_deadline is not None and normalize_text(raw_deadline) is not None:
            try:
                contest_deadline = parse_optional_date(raw_deadline)
            except ValueError:
                warnings.append(
                    MapCancellationError(
                        IfoodPortalCancellationsErrorCode.CANCELLATION_CONTEST_DEADLINE_INVALID,
                        "Prazo de contestacao invalido; campo ignorado.",
                        field_name="contest_deadline",
                        preview=_preview(raw_deadline),
                    )
                )

        props = MappedCancellationProps(
            ifood_order_short_id=short_id,
            ordered_at=ordered_at,
            external_store_id=store_id,
            order_status=status_raw,
            cancellation_type=cancellation_type,
            is_total_cancellation=is_total,
            is_partial_cancellation=is_partial,
            cancellation_reason=reason,
            cancellation_value_with_delivery=amount,
            external_store_name=_sanitize(
                normalize_text(_cell(row, col_map, "store_name_raw")), max_len=200
            ),
            brand_name=_sanitize(
                normalize_text(_cell(row, col_map, "brand_name")), max_len=200
            ),
            cancellation_origin=_sanitize(
                normalize_text(_cell(row, col_map, "origin")), max_len=120
            ),
            order_value=order_value,
            cancelled_items_text=_sanitize(
                normalize_text(_cell(row, col_map, "cancelled_items")), max_len=1000
            ),
            shift=_sanitize(normalize_text(_cell(row, col_map, "shift")), max_len=40),
            hour_group=_sanitize(
                normalize_text(_cell(row, col_map, "hour_group")), max_len=80
            ),
            impacted_super=_sanitize(
                normalize_text(_cell(row, col_map, "impacted_super")), max_len=40
            ),
            is_contestable=parse_optional_bool_pt(_cell(row, col_map, "contestable")),
            contest_deadline=contest_deadline,
            contest_status=_sanitize(
                normalize_text(_cell(row, col_map, "contest_status")), max_len=120
            ),
            contest_block_reason=_sanitize(
                normalize_text(_cell(row, col_map, "contest_block_reason")), max_len=255
            ),
            negotiation_attempted=_sanitize(
                normalize_text(_cell(row, col_map, "negotiation_attempted")), max_len=40
            ),
            store_requested_contest=_sanitize(
                normalize_text(_cell(row, col_map, "store_requested_contest")), max_len=40
            ),
            map_warnings=warnings,
        )
        return props, None
    except Exception:  # noqa: BLE001
        return None, MapCancellationError(
            IfoodPortalCancellationsErrorCode.CANCELLATION_ROW_PARSE_ERROR,
            "Erro ao interpretar linha de cancelamento.",
        )


def props_to_insert_dict(props: MappedCancellationProps) -> dict:
    return {
        "cancellation_fingerprint": props.cancellation_fingerprint,
        "external_store_id": props.external_store_id,
        "external_store_name": props.external_store_name,
        "brand_name": props.brand_name,
        "ifood_order_short_id": props.ifood_order_short_id,
        "ordered_at": props.ordered_at,
        "ifood_portal_order_id": props.ifood_portal_order_id,
        "ifood_order_uuid": props.ifood_order_uuid,
        "match_method": props.match_method,
        "match_time_difference_seconds": props.match_time_difference_seconds,
        "order_status": props.order_status,
        "cancellation_type": props.cancellation_type,
        "is_total_cancellation": props.is_total_cancellation,
        "is_partial_cancellation": props.is_partial_cancellation,
        "cancellation_reason": props.cancellation_reason,
        "cancellation_origin": props.cancellation_origin,
        "cancelled_at": None,  # layout sem coluna de cancelled_at
        "cancellation_value_with_delivery": props.cancellation_value_with_delivery,
        "cancellation_value": props.cancellation_value,
        "order_value": props.order_value,
        "cancelled_items_text": props.cancelled_items_text,
        "shift": props.shift,
        "hour_group": props.hour_group,
        "impacted_super": props.impacted_super,
        "is_contestable": props.is_contestable,
        "contest_deadline": props.contest_deadline,
        "contest_status": props.contest_status,
        "contest_block_reason": props.contest_block_reason,
        "negotiation_attempted": props.negotiation_attempted,
        "store_requested_contest": props.store_requested_contest,
    }
