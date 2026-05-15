"""Mapeamento Saipos (mesa em notes)."""

from app.integrations.saipos.constants import normalize_saipos_jwt
from app.integrations.saipos.mapper import extract_table_number, map_saipos_to_order, saipos_sale_to_pipeline_statuses


def test_extract_table_number() -> None:
    assert extract_table_number("Referência Mesa: 19") == 19
    assert extract_table_number("referência mesa: 7\n") == 7
    assert extract_table_number("") is None
    assert extract_table_number(None) is None


def test_map_saipos_to_order_table_notes() -> None:
    notes = "Referência Mesa: 3 — cliente VIP"
    sale = {"notes": notes, "id_sale": 1}
    out = map_saipos_to_order(sale)
    assert out["table_number"] == 3
    assert out["table_notes"] == notes


def test_saipos_status_from_desc_status_sale() -> None:
    sale = {"desc_status_sale": "Em preparo", "canceled": "N"}
    fi, od = saipos_sale_to_pipeline_statuses(sale)
    assert fi == "STARTED"
    assert od == "PREPARING"


def test_saipos_status_cancelled() -> None:
    sale = {"desc_status_sale": "Entregue", "canceled": "S"}
    assert saipos_sale_to_pipeline_statuses(sale) == ("CANCELLED", "CANCELLED")


def test_normalize_saipos_jwt_strips_bearer_and_newlines() -> None:
    raw = " Bearer abc.def.ghi\n"
    assert normalize_saipos_jwt(raw) == "abc.def.ghi"
