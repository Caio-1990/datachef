"""Mapeamento Saipos (mesa em notes)."""

from app.integrations.saipos.mapper import extract_table_number, map_saipos_to_order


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
