from __future__ import annotations

from typing import Any

from app.integrations.open_delivery.base_client import BaseOpenDeliveryClient, OpenDeliveryApiError


class AcconApiError(OpenDeliveryApiError):
    """Erro da API Accon / Open Delivery (compatível com código existente)."""


class AcconClient(BaseOpenDeliveryClient):
    """Cliente Open Delivery com base URL configurável (variável ACCO_API_BASE_URL)."""

    def __init__(self, **kwargs: Any) -> None:
        kwargs.setdefault("api_error_class", AcconApiError)
        kwargs.setdefault("events_polling_path", "/v1/events:polling")
        kwargs.setdefault("events_ack_path", "/v1/events/acknowledgment")
        kwargs.setdefault("order_detail_path_template", "/v1/orders/{orderId}")
        super().__init__(**kwargs)

    def _get_headers(self, *, access_token: str, merchant_id: str | None = None) -> dict[str, str]:
        headers: dict[str, str] = {
            "Authorization": f"Bearer {access_token}",
            "x-api-key": access_token,
        }
        if merchant_id:
            headers["x-mid"] = merchant_id
        return headers
