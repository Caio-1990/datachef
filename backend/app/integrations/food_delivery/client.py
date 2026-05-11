from __future__ import annotations

import logging
from datetime import datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

FOODY_BASE_URL = "https://app.foodydelivery.com"
BRASILIA_TZ = ZoneInfo("America/Sao_Paulo")
logger = logging.getLogger(__name__)


class FoodDeliveryApiError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class FoodDeliveryClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: int = 20,
    ) -> None:
        self.base_url = (base_url or FOODY_BASE_URL).rstrip("/")
        self.timeout_seconds = timeout_seconds

    async def get_orders(
        self,
        *,
        token: str,
        start_date: datetime,
        end_date: datetime,
    ) -> list[dict[str, Any]]:
        response = await self._request(
            method="GET",
            path="/rest/1.2/orders",
            token=token,
            params={
                "startDate": self._format_datetime(start_date),
                "endDate": self._format_datetime(end_date),
            },
        )
        return self._extract_order_list(response.json())

    async def check_updates(self, *, token: str, uids: list[str]) -> list[str]:
        response = await self._request(
            method="POST",
            path="/rest/1.2/orders/checkupdates",
            token=token,
            json=uids,
        )
        return self._extract_uid_list(response.json())

    async def get_order(self, *, token: str, uid: str) -> dict[str, Any]:
        response = await self._request(
            method="GET",
            path=f"/rest/1.2/orders/{uid}",
            token=token,
        )
        data = response.json()
        if isinstance(data, dict):
            return data
        raise FoodDeliveryApiError(response.status_code, "Resposta Foody invalida para detalhe do pedido.")

    async def get_tracking(self, *, token: str, uid: str) -> dict[str, Any]:
        response = await self._request(
            method="GET",
            path=f"/rest/1.2/orders/tracking/{uid}",
            token=token,
        )
        data = response.json()
        if isinstance(data, dict):
            return data
        raise FoodDeliveryApiError(response.status_code, "Resposta Foody invalida para tracking do pedido.")

    async def _request(
        self,
        *,
        method: str,
        path: str,
        token: str,
        params: dict[str, Any] | None = None,
        json: Any = None,
    ) -> httpx.Response:
        logger.debug(f"Foody request: {method} {self.base_url}{path} params={params}")
        headers = {"Authorization": token, "Accept": "application/json"}
        async with httpx.AsyncClient(timeout=self.timeout_seconds, base_url=self.base_url) as client:
            response = await client.request(method=method, url=path, params=params, json=json, headers=headers)
        self._raise_for_status(response)
        return response

    @staticmethod
    def _format_datetime(value: datetime) -> str:
        brasilia_dt = value.astimezone(BRASILIA_TZ)
        return brasilia_dt.replace(microsecond=0).isoformat()

    @staticmethod
    def _extract_order_list(payload: Any) -> list[dict[str, Any]]:
        if isinstance(payload, list):
            return [item for item in payload if isinstance(item, dict)]
        if isinstance(payload, dict):
            for key in ("orders", "data", "items"):
                candidate = payload.get(key)
                if isinstance(candidate, list):
                    return [item for item in candidate if isinstance(item, dict)]
        return []

    @staticmethod
    def _extract_uid_list(payload: Any) -> list[str]:
        def _normalize_list(values: list[Any]) -> list[str]:
            normalized: list[str] = []
            for value in values:
                if isinstance(value, str) and value:
                    normalized.append(value)
                elif isinstance(value, dict):
                    uid = value.get("uid") or value.get("id")
                    if isinstance(uid, str) and uid:
                        normalized.append(uid)
            return normalized

        if isinstance(payload, list):
            return _normalize_list(payload)
        if isinstance(payload, dict):
            for key in ("uids", "orders", "updated", "data", "items"):
                candidate = payload.get(key)
                if isinstance(candidate, list):
                    return _normalize_list(candidate)
        return []

    @staticmethod
    def _raise_for_status(response: httpx.Response) -> None:
        if response.status_code >= 400:
            message = f"Erro Foody HTTP {response.status_code}."
            try:
                body = response.json()
                if isinstance(body, dict):
                    details = body.get("message") or body.get("detail") or body.get("error")
                    if isinstance(details, str) and details.strip():
                        message = f"{message} {details.strip()}"
            except Exception:
                pass
            raise FoodDeliveryApiError(response.status_code, message)
