from datetime import UTC, datetime
from decimal import Decimal
from uuid import uuid4

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.settings import get_settings
from app.integrations.ifood.mock_events import get_mock_events
from app.models.order import OrderORM
from app.models.order_enums import CanonicalOrderStatus, OrderSource
from app.models.order_item import OrderItemORM
from app.models.order_status_history import OrderStatusHistoryORM
from app.services.canonical_mapper import map_ifood_status_to_canonical
from app.services.ifood_financial_parser import IfoodFinancialParser
from app.services.order_service import OrderService


def _normalize_items(raw_items: list[dict]) -> list[dict]:
    normalized: list[dict] = []
    for item in raw_items:
        normalized.append(
            {
                "item_external_id": item.get("id") or item.get("externalId"),
                "item_name": str(item.get("name", "Item sem nome")),
                "quantity": item.get("quantity", 0),
                "unit_price": item.get("unitPrice", 0),
                "total_price": item.get("totalPrice", 0),
            }
        )
    return normalized


@pytest.mark.asyncio
async def test_ifood_pipeline_persists_mock_orders_with_financial_values() -> None:
    settings = get_settings()
    engine = create_async_engine(settings.database_url, echo=False, future=True)
    session_factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)

    tenant_id = "t-platform-001"
    run_id = uuid4().hex[:8]
    events = get_mock_events()
    external_ids: list[str] = []

    async with session_factory() as session:
        order_service = OrderService(session)
        for index, event in enumerate(events):
            event_external_id = f"{event['id']}-{run_id}"
            external_ids.append(event_external_id)

            financial = IfoodFinancialParser.parse(event)
            mapped_status = map_ifood_status_to_canonical(event.get("orderStatus"))
            changed_at = datetime.fromisoformat(event["createdAt"].replace("Z", "+00:00")).astimezone(UTC)

            await order_service.upsert_ifood_order(
                tenant_id=tenant_id,
                external_id=event_external_id,
                ifood_status=event.get("orderStatus"),
                gross_value=financial.gross_value,
                commission_value=financial.commission_value,
                platform_discount=financial.platform_discount,
                store_discount=financial.store_discount,
                items=_normalize_items(event.get("items", [])),
                source_event=event,
                changed_at=changed_at,
            )

            if index == 0:
                assert mapped_status == CanonicalOrderStatus.PENDING
            elif index == 1:
                assert mapped_status == CanonicalOrderStatus.PREPARING
            else:
                assert mapped_status == CanonicalOrderStatus.CANCELLED

    async with session_factory() as verification_session:
        result = await verification_session.execute(
            select(OrderORM)
            .where(OrderORM.tenant_id == tenant_id)
            .where(OrderORM.source == OrderSource.IFOOD)
            .where(OrderORM.external_id.in_(external_ids))
            .order_by(OrderORM.external_id.asc())
        )
        orders = result.scalars().all()
        assert len(orders) == 3

        by_external_id = {order.external_id: order for order in orders}

        first = by_external_id[external_ids[0]]
        assert first.gross_value == Decimal("45.90")
        assert first.commission_value == Decimal("7.80")
        assert first.platform_discount == Decimal("0")
        assert first.store_discount == Decimal("0")
        assert first.net_value == Decimal("38.10")

        second = by_external_id[external_ids[1]]
        assert second.gross_value == Decimal("82.00")
        assert second.commission_value == Decimal("14.00")
        assert second.platform_discount == Decimal("5.00")
        assert second.store_discount == Decimal("0")
        assert second.net_value == Decimal("63.00")

        third = by_external_id[external_ids[2]]
        assert third.gross_value == Decimal("31.50")
        assert third.commission_value == Decimal("0")
        assert third.platform_discount == Decimal("0")
        assert third.store_discount == Decimal("0")
        assert third.net_value == Decimal("31.50")

        await verification_session.execute(
            delete(OrderItemORM).where(OrderItemORM.order_id.in_([order.id for order in orders]))
        )
        await verification_session.execute(
            delete(OrderStatusHistoryORM).where(OrderStatusHistoryORM.order_id.in_([order.id for order in orders]))
        )
        await verification_session.execute(delete(OrderORM).where(OrderORM.id.in_([order.id for order in orders])))
        await verification_session.commit()

    await engine.dispose()
