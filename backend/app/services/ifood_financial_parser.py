from dataclasses import dataclass
from decimal import Decimal, InvalidOperation
from typing import Any


@dataclass(frozen=True)
class IfoodFinancialBreakdown:
    gross_value: Decimal
    commission_value: Decimal
    platform_discount: Decimal
    store_discount: Decimal


class IfoodFinancialParser:
    @classmethod
    def parse(cls, event: dict[str, Any]) -> IfoodFinancialBreakdown:
        gross_value = cls._extract_gross_value(event)
        commission_value = cls._extract_commission_value(event)
        platform_discount, store_discount = cls._extract_discount_split(event)
        return IfoodFinancialBreakdown(
            gross_value=gross_value,
            commission_value=commission_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
        )

    @classmethod
    def _extract_gross_value(cls, event: dict[str, Any]) -> Decimal:
        return cls._first_decimal(
            event,
            paths=(
                ("grossValue",),
                ("total",),
                ("orderAmount",),
                ("total_price",),
                ("total", "grossValue"),
                ("total", "orderAmount"),
                ("total", "subTotal"),
                ("total", "amount"),
                ("order", "grossValue"),
                ("order", "total"),
                ("order", "orderAmount"),
                ("order", "total", "grossValue"),
                ("order", "total", "orderAmount"),
                ("order", "total", "subTotal"),
                ("order", "total", "amount"),
            ),
            default=Decimal("0"),
        )

    @classmethod
    def _extract_commission_value(cls, event: dict[str, Any]) -> Decimal:
        return cls._first_decimal(
            event,
            paths=(
                ("commissionValue",),
                ("commission",),
                ("marketplaceFee",),
                ("fees", "commission"),
                ("order", "commissionValue"),
                ("order", "commission"),
                ("order", "marketplaceFee"),
                ("order", "fees", "commission"),
                ("order", "total", "commission"),
                ("order", "total", "marketplaceFee"),
            ),
            default=Decimal("0"),
        )

    @classmethod
    def _extract_discount_split(cls, event: dict[str, Any]) -> tuple[Decimal, Decimal]:
        explicit_platform = cls._first_decimal(
            event,
            paths=(
                ("platformDiscount",),
                ("marketplaceDiscount",),
                ("order", "platformDiscount"),
                ("order", "marketplaceDiscount"),
                ("total", "platformDiscount"),
                ("total", "marketplaceDiscount"),
                ("order", "total", "platformDiscount"),
                ("order", "total", "marketplaceDiscount"),
            ),
            default=Decimal("0"),
        )
        explicit_store = cls._first_decimal(
            event,
            paths=(
                ("storeDiscount",),
                ("merchantDiscount",),
                ("order", "storeDiscount"),
                ("order", "merchantDiscount"),
                ("total", "storeDiscount"),
                ("total", "merchantDiscount"),
                ("order", "total", "storeDiscount"),
                ("order", "total", "merchantDiscount"),
            ),
            default=Decimal("0"),
        )

        listed_platform, listed_store = cls._sum_discounts_from_lists(event)
        platform_discount = explicit_platform if explicit_platform > 0 else listed_platform
        store_discount = explicit_store if explicit_store > 0 else listed_store
        return platform_discount, store_discount

    @classmethod
    def _sum_discounts_from_lists(cls, event: dict[str, Any]) -> tuple[Decimal, Decimal]:
        lists = cls._collect_discount_lists(event)
        platform = Decimal("0")
        store = Decimal("0")

        for discount_item in lists:
            if not isinstance(discount_item, dict):
                continue
            total = cls._item_total_discount(discount_item)
            if total <= 0:
                continue

            platform_share = cls._first_decimal_from_dict(
                discount_item,
                paths=(
                    ("ifood",),
                    ("platform",),
                    ("marketplace",),
                    ("sponsorshipValues", "ifood"),
                    ("sponsorshipValues", "platform"),
                    ("sponsorship", "ifood"),
                    ("sponsorship", "platform"),
                ),
                default=Decimal("0"),
            )
            store_share = cls._first_decimal_from_dict(
                discount_item,
                paths=(
                    ("merchant",),
                    ("store",),
                    ("seller",),
                    ("sponsorshipValues", "merchant"),
                    ("sponsorshipValues", "store"),
                    ("sponsorship", "merchant"),
                    ("sponsorship", "store"),
                ),
                default=Decimal("0"),
            )

            if platform_share > 0 or store_share > 0:
                platform += platform_share
                store += store_share
                continue

            sponsor = str(discount_item.get("sponsor") or discount_item.get("source") or "").lower()
            if sponsor in {"ifood", "platform", "marketplace"}:
                platform += total
            elif sponsor in {"merchant", "store", "seller"}:
                store += total
            else:
                # Quando o payload nao explicita patrocinador, assume desconto como da loja
                # para evitar subestimar impacto operacional no tenant.
                store += total
        return platform, store

    @classmethod
    def _collect_discount_lists(cls, event: dict[str, Any]) -> list[Any]:
        candidates = [
            cls._value_from_path(event, ("discounts",)),
            cls._value_from_path(event, ("benefits",)),
            cls._value_from_path(event, ("order", "discounts")),
            cls._value_from_path(event, ("order", "benefits")),
            cls._value_from_path(event, ("order", "total", "discounts")),
            cls._value_from_path(event, ("total", "discounts")),
        ]
        merged: list[Any] = []
        for value in candidates:
            if isinstance(value, list):
                merged.extend(value)
        return merged

    @classmethod
    def _item_total_discount(cls, discount_item: dict[str, Any]) -> Decimal:
        return cls._first_decimal_from_dict(
            discount_item,
            paths=(
                ("value",),
                ("amount",),
                ("discountValue",),
                ("total",),
            ),
            default=Decimal("0"),
        )

    @classmethod
    def _first_decimal(
        cls,
        payload: dict[str, Any],
        *,
        paths: tuple[tuple[str, ...], ...],
        default: Decimal,
    ) -> Decimal:
        for path in paths:
            value = cls._value_from_path(payload, path)
            as_decimal = cls._to_decimal(value)
            if as_decimal is not None:
                return as_decimal
        return default

    @classmethod
    def _first_decimal_from_dict(
        cls,
        payload: dict[str, Any],
        *,
        paths: tuple[tuple[str, ...], ...],
        default: Decimal,
    ) -> Decimal:
        for path in paths:
            value = cls._value_from_path(payload, path)
            as_decimal = cls._to_decimal(value)
            if as_decimal is not None:
                return as_decimal
        return default

    @staticmethod
    def _value_from_path(payload: dict[str, Any], path: tuple[str, ...]) -> Any:
        current: Any = payload
        for key in path:
            if not isinstance(current, dict):
                return None
            current = current.get(key)
        return current

    @staticmethod
    def _to_decimal(value: Any) -> Decimal | None:
        if value is None:
            return None
        if isinstance(value, Decimal):
            return value
        if isinstance(value, (int, float, str)):
            try:
                return Decimal(str(value))
            except (InvalidOperation, ValueError):
                return None
        return None
