from app.integrations.food_delivery.notes_parser import parse_origin_from_notes


def test_pago_site_online_maps_to_accon_with_id():
    notes = "(Id. 725575225) - Formas de pagamento: Pago Site Online (R$ 33.99)"
    src, ext = parse_origin_from_notes(notes)
    assert src == "accon"
    assert ext == "725575225"


def test_id_pattern_without_site_maps_to_ifood():
    notes = "(Id. 376362078) - Formas de pagamento: Master Débito (R$ 32.98)"
    src, ext = parse_origin_from_notes(notes)
    assert src == "ifood"
    assert ext == "376362078"


def test_empty_notes():
    assert parse_origin_from_notes("") == (None, None)
    assert parse_origin_from_notes("   ") == (None, None)


def test_goomer_keyword():
    notes = "Pedido goomer ref 1"
    src, ext = parse_origin_from_notes(notes)
    assert src == "goomer"


def test_acco_text_maps_to_accon():
    src, _ = parse_origin_from_notes("Canal ACCO teste")
    assert src == "accon"
