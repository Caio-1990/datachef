"""Testes do mapeamento de canal Saipos (anti-duplicacao)."""

import logging
from datetime import UTC, datetime

import pytest

from app.integrations.saipos.channel_mapper import identify_channel, resolve_saipos_channel
from app.integrations.saipos.mapper import generate_external_id
from app.integrations.saipos.utils import flatten_saipos_sales_items_rows, format_saipos_query_datetime, parse_saipos_datetime


def test_channel_ifood_from_partner_desc() -> None:
    sale = {"id_sale": 1, "partner_sale": {"desc_store_partner": "Loja iFood X", "cod_sale1": "abc"}}
    assert resolve_saipos_channel(sale=sale) == "ifood"


def test_channel_accon_variants() -> None:
    sale_accon = {"id_sale": 2, "partner_sale": {"desc_store_partner": "Parceiro Accon", "cod_sale1": "x"}}
    assert resolve_saipos_channel(sale=sale_accon) == "accon"
    sale_acco = {"id_sale": 3, "partner_sale": {"desc_store_partner": "ACCO delivery"}}
    assert resolve_saipos_channel(sale=sale_acco) == "accon"


def test_channel_goomer() -> None:
    sale = {"id_sale": 4, "partner_sale": {"desc_store_partner": "GOOMER Mesa"}}
    assert resolve_saipos_channel(sale=sale) == "goomer"


def test_channel_goomer_abrahao_variants() -> None:
    for desc in ("Mesa Abrahão", "Parceiro abraao", "GOOMER delivery"):
        sale = {"id_sale": 40, "partner_sale": {"desc_store_partner": desc}}
        assert resolve_saipos_channel(sale=sale) == "goomer"


def test_identify_channel_delivery_proprio() -> None:
    sale = {"id_sale": 41, "id_sale_type": 1, "partner_sale": {}}
    assert identify_channel(sale=sale) == "saipos_delivery_proprio"
    sale = {"id_sale": 5, "id_sale_type": 3, "partner_sale": {}}
    assert resolve_saipos_channel(sale=sale) == "saipos"


def test_channel_unknown_partner_logs_warning(caplog: pytest.LogCaptureFixture) -> None:
    caplog.set_level(logging.WARNING)
    sale = {"id_sale": 99, "partner_sale": {"desc_store_partner": "Uber Eats"}}
    assert resolve_saipos_channel(sale=sale) == "saipos"
    assert any("desc_store_partner nao reconhecido" in r.message for r in caplog.records)


def test_generate_external_id_ifood_with_partner_id() -> None:
    sale = {"id_sale": 1, "partner_sale": {"cod_sale1": "P42"}}
    assert generate_external_id(sale, "ifood") == "ifood_P42"


def test_generate_external_id_presencial_fallback() -> None:
    sale = {"id_sale": 777}
    assert generate_external_id(sale, "saipos") == "saipos_777"


def test_format_saipos_query_datetime_utc_to_br() -> None:
    dt = datetime(2024, 1, 15, 22, 0, 0, tzinfo=UTC)
    assert format_saipos_query_datetime(dt) == "2024-01-15T19:00:00"


def test_parse_saipos_naive_as_brasilia() -> None:
    out = parse_saipos_datetime("2024-07-01T07:28:18")
    assert out.tzinfo == UTC
    assert out.hour == 10 and out.minute == 28


def test_flatten_saipos_sales_items_nested() -> None:
    raw = [{"id_sale": 1, "items": [{"id_sale_item": 10, "desc_sale_item": "X", "quantity": 2, "unit_price": 5.0}]}]
    flat = flatten_saipos_sales_items_rows(raw)
    assert len(flat) == 1
    assert flat[0]["id_sale"] == 1
    assert flat[0]["desc_sale_item"] == "X"
