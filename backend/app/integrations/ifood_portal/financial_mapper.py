"""Mapeamento de linha → lançamento financeiro (Story 5.1)."""

from __future__ import annotations

import hashlib
import re
import uuid
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal

from app.integrations.ifood_portal.datetime_normalizer import (
    parse_competence,
    parse_optional_date,
    parse_optional_datetime_utc,
)
from app.integrations.ifood_portal.error_codes import IfoodPortalFinancialErrorCode
from app.integrations.ifood_portal.financial_classifier import classify_financial_entry
from app.integrations.ifood_portal.value_normalizer import (
    mask_cnpj,
    normalize_short_id,
    normalize_text,
    parse_money,
)
from app.models.ifood_portal_financial_entry import IfoodPortalOrderLinkStatus

_CTRL = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f]")


@dataclass
class MappedFinancialProps:
    competence: date
    trigger_event: str
    entry_type: str
    entry_description: str
    amount: Decimal
    external_store_id: str
    external_store_uuid: str | None = None
    ifood_order_uuid: str | None = None
    ifood_order_short_id: str | None = None
    accrual_period_start: date | None = None
    accrual_period_end: date | None = None
    event_date: date | None = None
    expected_payout_date: date | None = None
    billing_at: datetime | None = None
    calculation_base: Decimal | None = None
    fee_percent: Decimal | None = None
    transaction_amount: Decimal | None = None
    basket_final_value: Decimal | None = None
    cancellation_reason: str | None = None
    occurrence_description: str | None = None
    transaction_owner: str | None = None
    sales_channel: str | None = None
    impacts_payout: str | None = None
    balance_id: str | None = None
    payment_method: str | None = None
    payment_brand: str | None = None
    store_cnpj_masked: str | None = None
    normalized_category: str = ""
    classification_rule_version: str = ""
    financial_fingerprint: str = ""
    # preenchido no service após lookup
    order_link_status: str = IfoodPortalOrderLinkStatus.NO_ORDER_REFERENCE
    ifood_portal_order_id: str | None = None


@dataclass
class MapFinancialError:
    code: IfoodPortalFinancialErrorCode
    message: str
    field_name: str | None = None
    preview: str | None = None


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


def _sanitize_desc(value: str | None, *, max_len: int = 500) -> str | None:
    if value is None:
        return None
    text = _CTRL.sub("", value).strip()
    if not text:
        return None
    return text[:max_len]


def _opt_money(
    row: tuple[object | None, ...],
    col_map: dict[str, int],
    key: str,
) -> Decimal | None:
    raw = _cell(row, col_map, key)
    if raw is None or (isinstance(raw, str) and not raw.strip()):
        return None
    return parse_money(raw)


def compute_financial_fingerprint(
    *,
    tenant_id: str,
    store_id: str,
    competence: date,
    ifood_order_uuid: str | None,
    trigger_event: str,
    entry_type: str,
    entry_description: str,
    amount: Decimal,
    accrual_period_start: date | None,
    accrual_period_end: date | None,
    expected_payout_date: date | None,
    billing_at: datetime | None,
) -> str:
    """Fingerprint de negócio — NÃO inclui source_row_number; NÃO é UNIQUE."""
    parts = [
        tenant_id,
        store_id,
        competence.isoformat(),
        ifood_order_uuid or "",
        trigger_event,
        entry_type,
        entry_description,
        format(amount, "f"),
        accrual_period_start.isoformat() if accrual_period_start else "",
        accrual_period_end.isoformat() if accrual_period_end else "",
        expected_payout_date.isoformat() if expected_payout_date else "",
        billing_at.isoformat() if billing_at else "",
    ]
    payload = "|".join(parts)
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def map_financial_row(
    row: tuple[object | None, ...],
    *,
    col_map: dict[str, int],
    timezone_name: str = "America/Sao_Paulo",
) -> tuple[MappedFinancialProps | None, MapFinancialError | None]:
    try:
        raw_comp = _cell(row, col_map, "competence")
        if raw_comp is None or (isinstance(raw_comp, str) and not str(raw_comp).strip()):
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_COMPETENCE_MISSING,
                "Competencia ausente.",
                field_name="competence",
            )
        try:
            competence = parse_competence(raw_comp)
        except ValueError:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_COMPETENCE_INVALID,
                "Competencia invalida.",
                field_name="competence",
                preview=_preview(raw_comp),
            )

        store_id = normalize_text(_cell(row, col_map, "external_store_id_short"))
        if store_id is None:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_STORE_MISSING,
                "Loja (loja_id_curto) ausente.",
                field_name="external_store_id_short",
            )

        trigger = _sanitize_desc(
            normalize_text(_cell(row, col_map, "generating_fact")), max_len=200
        )
        if trigger is None:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_TRIGGER_MISSING,
                "Fato gerador ausente.",
                field_name="generating_fact",
            )

        entry_type = _sanitize_desc(normalize_text(_cell(row, col_map, "entry_type")), max_len=200)
        if entry_type is None:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_TYPE_MISSING,
                "Tipo de lancamento ausente.",
                field_name="entry_type",
            )

        description = _sanitize_desc(
            normalize_text(_cell(row, col_map, "entry_description")), max_len=500
        )
        if description is None:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_DESCRIPTION_MISSING,
                "Descricao do lancamento ausente.",
                field_name="entry_description",
            )

        try:
            amount = parse_money(_cell(row, col_map, "amount"))
        except ValueError:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_AMOUNT_INVALID,
                "Valor invalido.",
                field_name="amount",
                preview=_preview(_cell(row, col_map, "amount")),
            )
        if amount is None:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_AMOUNT_INVALID,
                "Valor ausente.",
                field_name="amount",
            )

        raw_order_uuid = normalize_text(_cell(row, col_map, "ifood_order_uuid"))
        order_uuid: str | None = None
        if raw_order_uuid is not None:
            try:
                order_uuid = str(uuid.UUID(raw_order_uuid))
            except ValueError:
                return None, MapFinancialError(
                    IfoodPortalFinancialErrorCode.FINANCIAL_ORDER_UUID_INVALID,
                    "UUID do pedido associado invalido.",
                    field_name="ifood_order_uuid",
                    preview=_preview(raw_order_uuid),
                )

        try:
            accrual_start = parse_optional_date(_cell(row, col_map, "apuration_start"))
            accrual_end = parse_optional_date(_cell(row, col_map, "apuration_end"))
            expected_payout = parse_optional_date(_cell(row, col_map, "expected_payout_date"))
            billing_at = parse_optional_datetime_utc(
                _cell(row, col_map, "billing_at"), timezone_name=timezone_name
            )
            assoc_created = parse_optional_datetime_utc(
                _cell(row, col_map, "associated_order_created_at"),
                timezone_name=timezone_name,
            )
        except ValueError as exc:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_ROW_PARSE_ERROR,
                "Data auxiliar invalida.",
                preview=_preview(str(exc)),
            )

        try:
            calc_base = _opt_money(row, col_map, "calculation_base")
            fee_pct = _opt_money(row, col_map, "fee_percent")
            tx_amount = _opt_money(row, col_map, "transaction_amount")
            basket = _opt_money(row, col_map, "basket_final_value")
        except ValueError:
            return None, MapFinancialError(
                IfoodPortalFinancialErrorCode.FINANCIAL_AMOUNT_INVALID,
                "Valor auxiliar invalido.",
                field_name="calculation_base",
            )

        category, rule_ver = classify_financial_entry(
            trigger_event=trigger,
            entry_type=entry_type,
            entry_description=description,
        )

        event_date = assoc_created.date() if assoc_created else None

        props = MappedFinancialProps(
            competence=competence,
            trigger_event=trigger,
            entry_type=entry_type,
            entry_description=description,
            amount=amount,
            external_store_id=store_id,
            external_store_uuid=normalize_text(_cell(row, col_map, "external_store_id_uuid")),
            ifood_order_uuid=order_uuid,
            ifood_order_short_id=normalize_short_id(
                _cell(row, col_map, "ifood_order_short_id")
            ),
            accrual_period_start=accrual_start,
            accrual_period_end=accrual_end,
            event_date=event_date,
            expected_payout_date=expected_payout,
            billing_at=billing_at,
            calculation_base=calc_base,
            fee_percent=fee_pct,
            transaction_amount=tx_amount,
            basket_final_value=basket,
            cancellation_reason=_sanitize_desc(
                normalize_text(_cell(row, col_map, "cancellation_reason")), max_len=255
            ),
            occurrence_description=_sanitize_desc(
                normalize_text(_cell(row, col_map, "occurrence_description")), max_len=500
            ),
            transaction_owner=_sanitize_desc(
                normalize_text(_cell(row, col_map, "transaction_owner")), max_len=120
            ),
            sales_channel=_sanitize_desc(
                normalize_text(_cell(row, col_map, "sales_channel")), max_len=80
            ),
            impacts_payout=_sanitize_desc(
                normalize_text(_cell(row, col_map, "impacts_payout")), max_len=20
            ),
            balance_id=normalize_text(_cell(row, col_map, "balance_id")),
            payment_method=_sanitize_desc(
                normalize_text(_cell(row, col_map, "payment_method")), max_len=120
            ),
            payment_brand=_sanitize_desc(
                normalize_text(_cell(row, col_map, "payment_brand")), max_len=80
            ),
            store_cnpj_masked=mask_cnpj(_cell(row, col_map, "store_cnpj")),
            normalized_category=category,
            classification_rule_version=rule_ver,
            order_link_status=(
                IfoodPortalOrderLinkStatus.NO_ORDER_REFERENCE
                if order_uuid is None
                else IfoodPortalOrderLinkStatus.ORDER_NOT_FOUND
            ),
        )
        return props, None
    except Exception:  # noqa: BLE001
        return None, MapFinancialError(
            IfoodPortalFinancialErrorCode.FINANCIAL_ROW_PARSE_ERROR,
            "Erro ao interpretar linha financeira.",
        )


def props_to_insert_dict(props: MappedFinancialProps) -> dict:
    return {
        "competence": props.competence,
        "accrual_period_start": props.accrual_period_start,
        "accrual_period_end": props.accrual_period_end,
        "event_date": props.event_date,
        "payment_date": None,  # não inferido; layout sem coluna de pagamento efetivo
        "expected_payout_date": props.expected_payout_date,
        "billing_at": props.billing_at,
        "ifood_order_uuid": props.ifood_order_uuid,
        "ifood_order_short_id": props.ifood_order_short_id,
        "ifood_portal_order_id": props.ifood_portal_order_id,
        "order_link_status": props.order_link_status,
        "external_store_id": props.external_store_id,
        "external_store_uuid": props.external_store_uuid,
        "trigger_event": props.trigger_event,
        "entry_type": props.entry_type,
        "entry_description": props.entry_description,
        "amount": props.amount,
        "currency": "BRL",
        "calculation_base": props.calculation_base,
        "fee_percent": props.fee_percent,
        "transaction_amount": props.transaction_amount,
        "basket_final_value": props.basket_final_value,
        "normalized_category": props.normalized_category,
        "classification_rule_version": props.classification_rule_version,
        "cancellation_reason": props.cancellation_reason,
        "occurrence_description": props.occurrence_description,
        "transaction_owner": props.transaction_owner,
        "sales_channel": props.sales_channel,
        "impacts_payout": props.impacts_payout,
        "balance_id": props.balance_id,
        "payment_method": props.payment_method,
        "payment_brand": props.payment_brand,
        "store_cnpj_masked": props.store_cnpj_masked,
        "financial_fingerprint": props.financial_fingerprint,
    }
