from __future__ import annotations

import argparse
import math
import random
import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from decimal import Decimal, ROUND_HALF_UP
from typing import TypeVar

from sqlalchemy import delete, select
from sqlalchemy.dialects.postgresql import insert

from app.db.session import SessionLocal
from app.models.order import OrderORM
from app.models.order_enums import CanonicalOrderStatus, OrderSource
from app.models.order_item import OrderItemORM
from app.models.order_status_history import OrderStatusHistoryORM
from app.models.tenant import TenantORM

NAMESPACE_ORDERS = uuid.UUID("9364d2b5-8b0a-41f1-bf8e-5d8a6e3661f3")
NAMESPACE_ORDER_ITEMS = uuid.UUID("f1a11279-f0a2-4d66-8c49-f2295c5899a3")
NAMESPACE_STATUS_HISTORY = uuid.UUID("d133b932-e5ff-4de5-972f-b1d4d991de9e")

SOURCE_WEIGHTS = {
    OrderSource.IFOOD: 0.42,
    OrderSource.GOOMER: 0.22,
    OrderSource.FOOD_DELIVERY: 0.20,
    OrderSource.ACCON: 0.16,
}

CHANNEL_PROFILE = {
    OrderSource.IFOOD: {"ticket_mean": Decimal("55.00"), "commission_rate": Decimal("0.17")},
    OrderSource.GOOMER: {"ticket_mean": Decimal("62.00"), "commission_rate": Decimal("0.14")},
    OrderSource.FOOD_DELIVERY: {"ticket_mean": Decimal("48.00"), "commission_rate": Decimal("0.15")},
    OrderSource.ACCON: {"ticket_mean": Decimal("73.00"), "commission_rate": Decimal("0.03")},
}

ITEM_CATALOG = [
    {"name": "Burger Artesanal", "price": Decimal("34.90")},
    {"name": "Pizza Margherita", "price": Decimal("49.90")},
    {"name": "Pizza Calabresa", "price": Decimal("52.00")},
    {"name": "Poke de Salmao", "price": Decimal("44.50")},
    {"name": "Combo Executivo", "price": Decimal("39.90")},
    {"name": "Yakissoba Frango", "price": Decimal("37.50")},
    {"name": "Frango Frito Crocante", "price": Decimal("42.00")},
    {"name": "Lasanha Bolonhesa", "price": Decimal("41.00")},
    {"name": "Suco Natural", "price": Decimal("12.50")},
    {"name": "Refrigerante Lata", "price": Decimal("8.00")},
    {"name": "Batata Frita Grande", "price": Decimal("18.00")},
    {"name": "Brownie de Chocolate", "price": Decimal("15.00")},
]

HOUR_WEIGHTS = {
    10: 0.04,
    11: 0.11,
    12: 0.18,
    13: 0.15,
    14: 0.07,
    15: 0.03,
    16: 0.03,
    17: 0.06,
    18: 0.11,
    19: 0.12,
    20: 0.08,
    21: 0.02,
}

T = TypeVar("T")


@dataclass(frozen=True)
class SeedOrder:
    id: str
    tenant_id: str
    external_id: str
    source: OrderSource
    status: CanonicalOrderStatus
    gross_value: Decimal
    commission_value: Decimal
    platform_discount: Decimal
    store_discount: Decimal
    net_value: Decimal
    items: list[dict]
    created_at: datetime
    updated_at: datetime


def _money(value: Decimal) -> Decimal:
    return value.quantize(Decimal("0.01"), rounding=ROUND_HALF_UP)


def _weighted_choice(rng: random.Random, weights: dict[T, float]) -> T:
    total = sum(weights.values())
    pick = rng.random() * total
    cumulative = 0.0
    for item, weight in weights.items():
        cumulative += weight
        if pick <= cumulative:
            return item
    return next(iter(weights))


def _daily_volume(rng: random.Random, day_index: int, day_date: date) -> int:
    weekend_factor = 0.85 if day_date.weekday() >= 5 else 1.0
    trend = 1.0 + 0.08 * math.sin((2 * math.pi * day_index) / 7)
    base = 30 * weekend_factor * trend
    jitter = rng.randint(-4, 6)
    return max(14, int(base) + jitter)


def _build_items(rng: random.Random, source: OrderSource) -> list[dict]:
    target = Decimal(str(rng.gauss(float(CHANNEL_PROFILE[source]["ticket_mean"]), 9.0)))
    target = max(Decimal("22.00"), _money(target))

    count = rng.choices([1, 2, 3, 4], weights=[0.28, 0.42, 0.22, 0.08], k=1)[0]
    chosen = [rng.choice(ITEM_CATALOG) for _ in range(count)]

    items: list[dict] = []
    accumulated = Decimal("0")
    for idx, base_item in enumerate(chosen):
        quantity = rng.choices([1, 2, 3], weights=[0.72, 0.22, 0.06], k=1)[0]
        unit_price = base_item["price"] * Decimal(str(rng.uniform(0.88, 1.18)))
        unit_price = _money(max(unit_price, Decimal("6.00")))
        total_price = _money(unit_price * quantity)
        accumulated += total_price
        items.append(
            {
                "item_external_id": f"{base_item['name'][:3].lower()}-{idx+1}",
                "item_name": base_item["name"],
                "quantity": quantity,
                "unit_price": str(unit_price),
                "total_price": str(total_price),
            }
        )

    adjust = _money(target - accumulated)
    if items and adjust != 0:
        last = items[-1]
        corrected = _money(Decimal(last["total_price"]) + adjust)
        if corrected > 0:
            last["total_price"] = str(corrected)
            qty = Decimal(str(last["quantity"]))
            last["unit_price"] = str(_money(corrected / qty))

    return items


def _sum_item_total(items: list[dict]) -> Decimal:
    total = Decimal("0")
    for item in items:
        total += Decimal(str(item["total_price"]))
    return _money(total)


def _build_order(
    *,
    rng: random.Random,
    tenant_id: str,
    day_date: date,
    sequence: int,
    source: OrderSource,
) -> SeedOrder:
    hour = _weighted_choice(rng, HOUR_WEIGHTS)
    minute = rng.randint(0, 59)
    second = rng.randint(0, 59)
    created_at = datetime.combine(day_date, time(hour=hour, minute=minute, second=second), tzinfo=UTC)
    updated_at = created_at + timedelta(minutes=rng.randint(1, 45))

    items = _build_items(rng, source)
    gross_value = _sum_item_total(items)
    cancelled = rng.random() < 0.08

    if cancelled:
        status = CanonicalOrderStatus.CANCELLED
        commission_value = Decimal("0")
        platform_discount = Decimal("0")
        store_discount = Decimal("0")
        net_value = Decimal("0")
    else:
        status = rng.choices(
            [CanonicalOrderStatus.DELIVERED, CanonicalOrderStatus.DISPATCHED, CanonicalOrderStatus.PREPARING],
            weights=[0.79, 0.14, 0.07],
            k=1,
        )[0]
        commission_rate = CHANNEL_PROFILE[source]["commission_rate"]
        commission_value = _money(gross_value * commission_rate)

        platform_discount = Decimal("0")
        if source in {OrderSource.IFOOD, OrderSource.GOOMER, OrderSource.FOOD_DELIVERY} and rng.random() < 0.18:
            platform_discount = _money(gross_value * Decimal(str(rng.uniform(0.02, 0.09))))

        store_discount = Decimal("0")
        if rng.random() < 0.14:
            store_discount = _money(gross_value * Decimal(str(rng.uniform(0.01, 0.07))))

        net_value = _money(max(Decimal("0"), gross_value - commission_value - platform_discount - store_discount))

    external_id = f"demo-{day_date:%Y%m%d}-{source.value}-{sequence:04d}"
    order_id = str(uuid.uuid5(NAMESPACE_ORDERS, f"{tenant_id}|{source.value}|{external_id}"))

    return SeedOrder(
        id=order_id,
        tenant_id=tenant_id,
        external_id=external_id,
        source=source,
        status=status,
        gross_value=gross_value,
        commission_value=commission_value,
        platform_discount=platform_discount,
        store_discount=store_discount,
        net_value=net_value,
        items=items,
        created_at=created_at,
        updated_at=updated_at,
    )


async def seed_demo_data(*, tenant_id: str, days: int, seed: int) -> None:
    rng = random.Random(seed)
    today = datetime.now(UTC).date()

    async with SessionLocal() as session:
        tenant_exists = await session.execute(select(TenantORM.id).where(TenantORM.id == tenant_id))
        if tenant_exists.scalar_one_or_none() is None:
            raise ValueError(f"Tenant '{tenant_id}' nao encontrado. Crie o tenant antes de rodar o seed.")

        total_orders = 0
        cancelled_orders = 0
        source_counter: dict[str, int] = {source.value: 0 for source in SOURCE_WEIGHTS}

        for day_index in range(days):
            day_date = today - timedelta(days=(days - 1 - day_index))
            volume = _daily_volume(rng, day_index, day_date)

            for sequence in range(volume):
                source = _weighted_choice(rng, SOURCE_WEIGHTS)
                order = _build_order(
                    rng=rng,
                    tenant_id=tenant_id,
                    day_date=day_date,
                    sequence=sequence,
                    source=source,
                )

                order_payload = {
                    "id": order.id,
                    "tenant_id": order.tenant_id,
                    "external_id": order.external_id,
                    "source": order.source,
                    "status": order.status,
                    "gross_value": order.gross_value,
                    "commission_value": order.commission_value,
                    "net_value": order.net_value,
                    "platform_discount": order.platform_discount,
                    "store_discount": order.store_discount,
                    "items": order.items,
                    "created_at": order.created_at,
                    "updated_at": order.updated_at,
                }
                upsert_stmt = insert(OrderORM).values(**order_payload)
                upsert_stmt = upsert_stmt.on_conflict_do_update(
                    index_elements=["tenant_id", "source", "external_id"],
                    set_=order_payload,
                )
                await session.execute(upsert_stmt)

                await session.execute(delete(OrderItemORM).where(OrderItemORM.order_id == order.id))
                if order.items:
                    item_rows = []
                    for idx, item in enumerate(order.items, start=1):
                        item_rows.append(
                            {
                                "id": str(uuid.uuid5(NAMESPACE_ORDER_ITEMS, f"{order.id}|item|{idx}")),
                                "order_id": order.id,
                                "item_external_id": item["item_external_id"],
                                "item_name": item["item_name"],
                                "quantity": Decimal(str(item["quantity"])),
                                "unit_price": Decimal(str(item["unit_price"])),
                                "total_price": Decimal(str(item["total_price"])),
                                "created_at": order.created_at,
                            }
                        )
                    await session.execute(insert(OrderItemORM).values(item_rows))

                await session.execute(delete(OrderStatusHistoryORM).where(OrderStatusHistoryORM.order_id == order.id))
                history_row = {
                    "id": str(uuid.uuid5(NAMESPACE_STATUS_HISTORY, f"{order.id}|status|1")),
                    "order_id": order.id,
                    "from_status": None,
                    "to_status": order.status,
                    "changed_at": order.updated_at,
                    "source_event": {
                        "seed": True,
                        "external_id": order.external_id,
                        "channel": order.source.value,
                        "generated_at": datetime.now(UTC).isoformat(),
                    },
                }
                await session.execute(insert(OrderStatusHistoryORM).values(history_row))

                total_orders += 1
                source_counter[order.source.value] += 1
                if order.status == CanonicalOrderStatus.CANCELLED:
                    cancelled_orders += 1

        await session.commit()

    cancel_rate = (cancelled_orders / total_orders * 100) if total_orders else 0
    print(f"Seed concluido para tenant {tenant_id}.")
    print(f"Periodo: ultimos {days} dias.")
    print(f"Pedidos gerados/atualizados: {total_orders}.")
    print(f"Taxa de cancelamento: {cancel_rate:.2f}%.")
    print(f"Distribuicao por canal: {source_counter}.")
    print("Execucao idempotente: usa upsert por (tenant_id, source, external_id).")


def _parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="Popula base de desenvolvimento com dados demo de pedidos.")
    parser.add_argument("--tenant-id", default="t-platform-001", help="Tenant alvo do seed.")
    parser.add_argument("--days", type=int, default=30, help="Numero de dias a gerar (padrao: 30).")
    parser.add_argument("--seed", type=int, default=20260429, help="Semente randomica para reprodutibilidade.")
    return parser.parse_args()


if __name__ == "__main__":
    import asyncio

    args = _parse_args()
    asyncio.run(seed_demo_data(tenant_id=args.tenant_id, days=args.days, seed=args.seed))
