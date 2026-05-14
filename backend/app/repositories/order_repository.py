import uuid
from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.order import OrderORM
from app.models.order_enums import CanonicalOrderStatus, OrderSource
from app.models.order_item import OrderItemORM
from app.models.order_status_history import OrderStatusHistoryORM


class OrderRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def get_by_external_id(
        self,
        *,
        tenant_id: str,
        source: OrderSource,
        external_id: str,
    ) -> OrderORM | None:
        result = await self.session.execute(
            select(OrderORM)
            .where(OrderORM.tenant_id == tenant_id)
            .where(OrderORM.source == source)
            .where(OrderORM.external_id == external_id)
        )
        return result.scalar_one_or_none()

    async def create_order(
        self,
        *,
        tenant_id: str,
        external_id: str,
        source: OrderSource,
        status: CanonicalOrderStatus,
        gross_value: Decimal,
        commission_value: Decimal,
        net_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        created_at: datetime | None = None,
        table_number: int | None = None,
        table_notes: str | None = None,
    ) -> OrderORM:
        order = OrderORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant_id,
            external_id=external_id,
            source=source,
            status=status,
            gross_value=gross_value,
            commission_value=commission_value,
            net_value=net_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
            items=items,
            created_at=created_at or datetime.now(UTC),
            table_number=table_number,
            table_notes=table_notes,
        )
        self.session.add(order)
        await self.session.flush()
        await self.session.refresh(order)
        return order

    async def update_order(
        self,
        *,
        order: OrderORM,
        status: CanonicalOrderStatus,
        gross_value: Decimal,
        commission_value: Decimal,
        net_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        table_number: int | None = None,
        table_notes: str | None = None,
    ) -> OrderORM:
        order.status = status
        order.gross_value = gross_value
        order.commission_value = commission_value
        order.net_value = net_value
        order.platform_discount = platform_discount
        order.store_discount = store_discount
        order.items = items
        order.table_number = table_number
        order.table_notes = table_notes
        await self.session.flush()
        await self.session.refresh(order)
        return order

    async def replace_order_items(self, *, order_id: str, items: list[dict[str, Any]]) -> None:
        await self.session.execute(delete(OrderItemORM).where(OrderItemORM.order_id == order_id))
        for item in items:
            self.session.add(
                OrderItemORM(
                    id=str(uuid.uuid4()),
                    order_id=order_id,
                    item_external_id=item.get("item_external_id"),
                    item_name=item["item_name"],
                    quantity=item.get("quantity", 0),
                    unit_price=item.get("unit_price", 0),
                    total_price=item.get("total_price", 0),
                )
            )
        await self.session.flush()

    async def append_status_history(
        self,
        *,
        order_id: str,
        from_status: CanonicalOrderStatus | None,
        to_status: CanonicalOrderStatus,
        changed_at,
        source_event: dict[str, Any] | None,
    ) -> None:
        self.session.add(
            OrderStatusHistoryORM(
                id=str(uuid.uuid4()),
                order_id=order_id,
                from_status=from_status,
                to_status=to_status,
                changed_at=changed_at,
                source_event=source_event,
            )
        )
        await self.session.flush()

    async def list_existing_external_ids(
        self,
        *,
        tenant_id: str,
        source: OrderSource,
        external_ids: list[str],
    ) -> set[str]:
        if not external_ids:
            return set()
        result = await self.session.execute(
            select(OrderORM.external_id)
            .where(OrderORM.tenant_id == tenant_id)
            .where(OrderORM.source == source)
            .where(OrderORM.external_id.in_(external_ids))
        )
        return {str(value) for value in result.scalars().all() if value is not None}
