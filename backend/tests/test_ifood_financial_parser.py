from decimal import Decimal

from app.services.ifood_financial_parser import IfoodFinancialParser


def test_parse_with_explicit_fields() -> None:
    event = {
        "grossValue": "120.50",
        "commissionValue": "12.05",
        "platformDiscount": "5.00",
        "storeDiscount": "3.00",
    }

    parsed = IfoodFinancialParser.parse(event)

    assert parsed.gross_value == Decimal("120.50")
    assert parsed.commission_value == Decimal("12.05")
    assert parsed.platform_discount == Decimal("5.00")
    assert parsed.store_discount == Decimal("3.00")


def test_parse_with_nested_order_totals() -> None:
    event = {
        "order": {
            "total": {
                "subTotal": 200,
                "marketplaceFee": "22.50",
                "platformDiscount": "10",
                "storeDiscount": "4.25",
            }
        }
    }

    parsed = IfoodFinancialParser.parse(event)

    assert parsed.gross_value == Decimal("200")
    assert parsed.commission_value == Decimal("22.50")
    assert parsed.platform_discount == Decimal("10")
    assert parsed.store_discount == Decimal("4.25")


def test_parse_with_discount_list_split() -> None:
    event = {
        "grossValue": "150",
        "discounts": [
            {"value": "6", "sponsor": "ifood"},
            {"value": "4", "sponsor": "merchant"},
            {"value": "2", "sponsorshipValues": {"ifood": "1.25", "merchant": "0.75"}},
        ],
    }

    parsed = IfoodFinancialParser.parse(event)

    assert parsed.gross_value == Decimal("150")
    assert parsed.platform_discount == Decimal("7.25")
    assert parsed.store_discount == Decimal("4.75")
