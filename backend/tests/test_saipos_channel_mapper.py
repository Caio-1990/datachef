"""Testes do mapeamento de canal Saipos (fonte ERP → orders.source)."""

from datetime import UTC, datetime

from app.integrations.saipos.channel_mapper import identify_channel
from app.integrations.saipos.mapper import generate_external_id
from app.integrations.saipos.utils import flatten_saipos_sales_items_rows, format_saipos_query_datetime, parse_saipos_datetime


def test_identify_desc_partner_sale_takes_precedence_over_desc_store() -> None:
    sale = {
        "id_sale": 1,
        "partner_sale": {"desc_partner_sale": "Goomer", "desc_store_partner": "iFood Loja X"},
    }
    assert identify_channel(sale) == "goomer"


def test_identify_ifood_from_desc_partner_sale() -> None:
    sale = {"id_sale": 123, "partner_sale": {"desc_partner_sale": "iFood"}}
    assert identify_channel(sale) == "ifood"


def test_identify_ifood_when_desc_partner_empty_but_store_has_ifood() -> None:
    sale = {"id_sale": 55, "partner_sale": {"desc_partner_sale": "", "desc_store_partner": "Loja iFood X"}}
    assert identify_channel(sale) == "ifood"


def test_identify_ifood_fallback_desc_store_partner() -> None:
    sale = {"id_sale": 1, "partner_sale": {"desc_store_partner": "Loja iFood X", "cod_sale1": "abc"}}
    assert identify_channel(sale) == "ifood"


def test_identify_accon_returns_none() -> None:
    sale_accon = {"id_sale": 999, "partner_sale": {"desc_partner_sale": "Accon"}}
    assert identify_channel(sale_accon) is None
    sale_acco = {"id_sale": 3, "partner_sale": {"desc_partner_sale": "ACCO delivery"}}
    assert identify_channel(sale_acco) is None


def test_identify_goomer() -> None:
    sale = {"id_sale": 456, "partner_sale": {"desc_partner_sale": "Goomer"}}
    assert identify_channel(sale) == "goomer"


def test_identify_abrahao_variants_map_to_goomer() -> None:
    for desc in ("Abrahão", "Parceiro abraao", "GOOMER Mesa", "Abrahao"):
        sale = {"id_sale": 789, "partner_sale": {"desc_partner_sale": desc}}
        assert identify_channel(sale) == "goomer"


def test_identify_empty_partner_desc_is_outros() -> None:
    sale = {"id_sale": 111, "partner_sale": {"desc_partner_sale": ""}}
    assert identify_channel(sale) == "outros"
    sale2 = {"id_sale": 41, "id_sale_type": 1, "partner_sale": {}}
    assert identify_channel(sale2) == "outros"


def test_identify_unknown_partner_is_outros() -> None:
    sale = {"id_sale": 99, "partner_sale": {"desc_partner_sale": "Uber Eats"}}
    assert identify_channel(sale) == "outros"


def test_generate_external_id_ifood_with_partner_id() -> None:
    sale = {"id_sale": 1, "partner_sale": {"cod_sale1": "P42"}}
    assert generate_external_id(sale, "ifood") == "ifood_P42"


def test_generate_external_id_outros() -> None:
    sale = {"id_sale": 777}
    assert generate_external_id(sale, "outros") == "outros_777"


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
