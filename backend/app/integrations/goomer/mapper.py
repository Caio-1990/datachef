from __future__ import annotations

from app.integrations.open_delivery.base_mapper import BaseOpenDeliveryMapper


class GoomerOpenDeliveryMapper(BaseOpenDeliveryMapper):
    """Mapeamento Open Delivery para pedidos Goomer; sobrescreva OPEN_DELIVERY_STATUS_MAP se necessário."""
