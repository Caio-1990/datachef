from __future__ import annotations

from typing import Any

from app.integrations.open_delivery.base_client import BaseOpenDeliveryClient, OpenDeliveryApiError

GOOMER_OPEN_DELIVERY_BASE_URL = "https://partner-api.goomer.app/opendelivery"


class GoomerApiError(OpenDeliveryApiError):
    """Erro da API Goomer Open Delivery."""


class GoomerClient(BaseOpenDeliveryClient):
    """Cliente Open Delivery com base URL padrão da partner API Goomer."""

    def __init__(self, *, base_url: str | None = None, **kwargs: Any) -> None:
        kwargs.setdefault("api_error_class", GoomerApiError)
        resolved = (base_url or GOOMER_OPEN_DELIVERY_BASE_URL).rstrip("/")
        super().__init__(base_url=resolved, **kwargs)
