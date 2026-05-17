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
        table_number: int | None = None,
        table_notes: str | None = None,
        net_value: Decimal | None = None,
    ) -> OrderORM:
        status = map_ifood_status_to_canonical(ifood_status)
        if net_value is None:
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
                table_number=table_number,
                table_notes=table_notes,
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
            table_number=table_number,
            table_notes=table_notes,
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
        table_number: int | None = None,
        table_notes: str | None = None,
        net_value: Decimal | None = None,
    ) -> OrderORM:
        if source == OrderSource.FOOD_DELIVERY:
            raise ValueError(
                "A tabela orders nao aceita source=food_delivery. Use DeliveryService (tabela deliveries) para Foody."
            )
        status = map_open_delivery_status_to_canonical(open_delivery_status)
        if net_value is None:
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
                table_number=table_number,
                table_notes=table_notes,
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
            table_number=table_number,
            table_notes=table_notes,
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
        table_number: int | None = None,
        table_notes: str | None = None,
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
            table_number=table_number,
            table_notes=table_notes,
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
        table_number: int | None = None,
        table_notes: str | None = None,
        net_value: Decimal | None = None,  # ✅ ADICIONADO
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
            table_number=table_number,
            table_notes=table_notes,
            net_value=net_value,  # ✅ ADICIONADO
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
    async def upsert_from_saipos(
        self,
        *,
        tenant_id: str,
        target_source: OrderSource,
        external_id: str,
        cancelled: bool,
        gross_value: Decimal,
        net_value: Decimal,
        store_discount: Decimal,
        items: list[dict[str, Any]],
        created_at: datetime,
        updated_at: datetime,
        source_event: dict[str, Any] | None = None,
        table_number: int | None = None,
        table_notes: str | None = None,
        ifood_status: str | None = None,
        open_delivery_status: str | None = None,
    ) -> OrderORM:
        """Roteia para iFood/Goomer (Open Delivery) ou OUTROS; Accon só pela API direta (não via Saipos)."""
        if cancelled:
            ifood_eff = "CANCELLED"
            od_eff = "CANCELLED"
        else:
            ifood_eff = ifood_status or "CONCLUDED"
            od_eff = open_delivery_status or "CONCLUDED"
        commission_value = Decimal("0")
        platform_discount = Decimal("0")
        event_time = updated_at if updated_at.tzinfo else updated_at.replace(tzinfo=UTC)
        order_time = created_at if created_at.tzinfo else created_at.replace(tzinfo=UTC)
        if target_source == OrderSource.IFOOD:
            return await self.upsert_ifood_order(
                tenant_id=tenant_id,
                external_id=external_id,
                ifood_status=ifood_eff,
                gross_value=gross_value,
                commission_value=commission_value,
                platform_discount=platform_discount,
                store_discount=store_discount,
                net_value=net_value,
                items=items,
                source_event=source_event,
                changed_at=event_time,
                order_date=order_time,
                table_number=table_number,
                table_notes=table_notes,
            )
        if target_source == OrderSource.ACCON:
            return await self.upsert_accon_order(
                tenant_id=tenant_id,
                external_id=external_id,
                open_delivery_status=od_eff,
                gross_value=gross_value,
                commission_value=commission_value,
                platform_discount=platform_discount,
                store_discount=store_discount,
                items=items,
                source_event=source_event,
                changed_at=event_time,
                order_date=order_time,
                table_number=table_number,
                table_notes=table_notes,
            )
        if target_source == OrderSource.GOOMER:
            return await self.upsert_goomer_order(
                tenant_id=tenant_id,
                external_id=external_id,
                open_delivery_status=od_eff,
                gross_value=gross_value,
                commission_value=commission_value,
                platform_discount=platform_discount,
                store_discount=store_discount,
                net_value=net_value,
                items=items,
                source_event=source_event,
                changed_at=event_time,
                order_date=order_time,
                table_number=table_number,
                table_notes=table_notes,
            )
        return await self._upsert_open_delivery_order(
            source=OrderSource.OUTROS,
            tenant_id=tenant_id,
            external_id=external_id,
            open_delivery_status=od_eff,
            gross_value=gross_value,
            commission_value=commission_value,
            platform_discount=platform_discount,
            store_discount=store_discount,
            net_value=net_value,
            items=items,
            source_event=source_event,
            changed_at=event_time,
            order_date=order_time,
            table_number=table_number,
            table_notes=table_notes,
        )