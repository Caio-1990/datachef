from datetime import UTC, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.integrations.open_delivery.base_mapper import map_open_delivery_status_to_canonical
from app.models.order import OrderORM
from app.models.order_enums import CanonicalOrderStatus, OrderSource
from app.repositories.order_repository import OrderRepository
from app.services.canonical_mapper import map_ifood_status_to_canonical


class OrderService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = OrderRepository(session)

    async def upsert_ifood_order(
        self,
        *,
        tenant_id: str,
        external_id: str,
        ifood_status: str | None,
        gross_value: Decimal,
        commission_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        source_event: dict[str, Any] | None = None,
        changed_at: datetime | None = None,
        order_date: datetime | None = None,
    ) -> OrderORM:
        status = map_ifood_status_to_canonical(ifood_status)
        net_value = gross_value - commission_value - platform_discount - store_discount
        event_time = changed_at or datetime.now(UTC)
        created_time = order_date or event_time

        order = await self.repository.get_by_external_id(
            tenant_id=tenant_id,
            source=OrderSource.IFOOD,
            external_id=external_id,
        )

        if order is None:
            order = await self.repository.create_order(
                tenant_id=tenant_id,
                external_id=external_id,
                source=OrderSource.IFOOD,
                status=status,
                gross_value=gross_value,
                commission_value=commission_value,
                net_value=net_value,
                platform_discount=platform_discount,
                store_discount=store_discount,
                items=items,
                created_at=created_time,
            )
            await self.repository.replace_order_items(order_id=order.id, items=items)
            await self.repository.append_status_history(
                order_id=order.id,
                from_status=None,
                to_status=status,
                changed_at=event_time,
                source_event=source_event,
            )
            await self.session.commit()
            return order

        old_status = CanonicalOrderStatus(order.status)
        await self.repository.update_order(
            order=order,
            status=status,
            gross_value=gross_value,
            commission_value=commission_value,
            net_value=net_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
            items=items,
        )
        await self.repository.replace_order_items(order_id=order.id, items=items)

        if old_status != status:
            await self.repository.append_status_history(
                order_id=order.id,
                from_status=old_status,
                to_status=status,
                changed_at=event_time,
                source_event=source_event,
            )

        await self.session.commit()
        return order

    async def _upsert_open_delivery_order(
        self,
        *,
        source: OrderSource,
        tenant_id: str,
        external_id: str,
        open_delivery_status: str | None,
        gross_value: Decimal,
        commission_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        source_event: dict[str, Any] | None = None,
        changed_at: datetime | None = None,
        order_date: datetime | None = None,
    ) -> OrderORM:
        if source == OrderSource.FOOD_DELIVERY:
            raise ValueError(
                "A tabela orders nao aceita source=food_delivery. Use DeliveryService (tabela deliveries) para Foody."
            )
        status = map_open_delivery_status_to_canonical(open_delivery_status)
        net_value = gross_value - commission_value - platform_discount - store_discount
        event_time = changed_at or datetime.now(UTC)
        created_time = order_date or event_time

        order = await self.repository.get_by_external_id(
            tenant_id=tenant_id,
            source=source,
            external_id=external_id,
        )

        if order is None:
            order = await self.repository.create_order(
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
                created_at=created_time,
            )
            await self.repository.replace_order_items(order_id=order.id, items=items)
            await self.repository.append_status_history(
                order_id=order.id,
                from_status=None,
                to_status=status,
                changed_at=event_time,
                source_event=source_event,
            )
            await self.session.commit()
            return order

        old_status = CanonicalOrderStatus(order.status)
        await self.repository.update_order(
            order=order,
            status=status,
            gross_value=gross_value,
            commission_value=commission_value,
            net_value=net_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
            items=items,
        )
        await self.repository.replace_order_items(order_id=order.id, items=items)

        if old_status != status:
            await self.repository.append_status_history(
                order_id=order.id,
                from_status=old_status,
                to_status=status,
                changed_at=event_time,
                source_event=source_event,
            )

        await self.session.commit()
        return order

    async def upsert_accon_order(
        self,
        *,
        tenant_id: str,
        external_id: str,
        open_delivery_status: str | None,
        gross_value: Decimal,
        commission_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        source_event: dict[str, Any] | None = None,
        changed_at: datetime | None = None,
        order_date: datetime | None = None,
    ) -> OrderORM:
        return await self._upsert_open_delivery_order(
            source=OrderSource.ACCON,
            tenant_id=tenant_id,
            external_id=external_id,
            open_delivery_status=open_delivery_status,
            gross_value=gross_value,
            commission_value=commission_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
            items=items,
            source_event=source_event,
            changed_at=changed_at,
            order_date=order_date,
        )

    async def upsert_goomer_order(
        self,
        *,
        tenant_id: str,
        external_id: str,
        open_delivery_status: str | None,
        gross_value: Decimal,
        commission_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        source_event: dict[str, Any] | None = None,
        changed_at: datetime | None = None,
        order_date: datetime | None = None,
    ) -> OrderORM:
        return await self._upsert_open_delivery_order(
            source=OrderSource.GOOMER,
            tenant_id=tenant_id,
            external_id=external_id,
            open_delivery_status=open_delivery_status,
            gross_value=gross_value,
            commission_value=commission_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
            items=items,
            source_event=source_event,
            changed_at=changed_at,
            order_date=order_date,
        )

    async def upsert_food_delivery_order(
        self,
        *,
        tenant_id: str,
        external_id: str,
        food_delivery_status: str | None,
        gross_value: Decimal,
        commission_value: Decimal,
        platform_discount: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        source_event: dict[str, Any] | None = None,
        changed_at: datetime | None = None,
        order_date: datetime | None = None,
    ) -> OrderORM:
        raise ValueError(
            "A tabela orders nao aceita source=food_delivery. Use DeliveryService.upsert_foody_delivery (tabela deliveries)."
        )
