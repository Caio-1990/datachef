from __future__ import annotations

import asyncio
import logging
import time
from typing import Any, Type

import httpx

logger = logging.getLogger(__name__)


class OpenDeliveryApiError(RuntimeError):
    def __init__(self, status_code: int, message: str) -> None:
        super().__init__(message)
        self.status_code = status_code


class BaseOpenDeliveryClient:
    """
    Cliente HTTP comum para APIs Open Delivery 1.7.x:
    OAuth2 client_credentials, polling de eventos, acknowledgment e detalhe de pedido,
    com backoff exponencial em 429 e renovação de token (expiração + retry em 401).
    """

    def __init__(
        self,
        *,
        base_url: str,
        timeout_seconds: int = 20,
        oauth_token_path: str = "/oauth/token",
        events_polling_path: str = "/events:polling",
        events_ack_path: str = "/events/acknowledgment",
        order_detail_path_template: str = "/orders/{orderId}",
        max_retries: int = 5,
        backoff_base_seconds: float = 1.0,
        backoff_max_seconds: float = 60.0,
        api_error_class: Type[OpenDeliveryApiError] = OpenDeliveryApiError,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.timeout_seconds = timeout_seconds
        self.oauth_token_path = oauth_token_path
        self.events_polling_path = events_polling_path
        self.events_ack_path = events_ack_path
        self.order_detail_path_template = order_detail_path_template
        self.max_retries = max_retries
        self.backoff_base_seconds = backoff_base_seconds
        self.backoff_max_seconds = backoff_max_seconds
        self._api_error_class = api_error_class

    def _url(self, path: str) -> str:
        if not path.startswith("/"):
            path = f"/{path}"
        return f"{self.base_url}{path}"

    def _get_headers(self, *, access_token: str, merchant_id: str | None = None) -> dict[str, str]:
        headers: dict[str, str] = {"Authorization": f"Bearer {access_token}"}
        if merchant_id:
            headers["Merchant-Id"] = merchant_id
        return headers

    async def _request(
        self,
        method: str,
        url: str,
        *,
        headers: dict[str, str] | None = None,
        json_body: Any | None = None,
        form_body: dict[str, str] | None = None,
    ) -> httpx.Response:
        if json_body is not None and form_body is not None:
            raise ValueError("Informe apenas json_body ou form_body, nao ambos.")
        delay = self.backoff_base_seconds
        last_response: httpx.Response | None = None
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as http:
            for attempt in range(self.max_retries):
                req_headers = dict(headers or {})
                if form_body is not None:
                    response = await http.request(method, url, headers=req_headers, data=form_body)
                else:
                    response = await http.request(method, url, headers=req_headers, json=json_body)
                last_response = response
                if response.status_code == 429:
                    retry_after = response.headers.get("Retry-After")
                    if retry_after:
                        try:
                            wait_s = min(float(retry_after), self.backoff_max_seconds)
                        except ValueError:
                            wait_s = min(delay, self.backoff_max_seconds)
                    else:
                        wait_s = min(delay, self.backoff_max_seconds)
                    logger.warning(
                        "Open Delivery HTTP 429, tentativa %s/%s aguardando %.1fs url=%s",
                        attempt + 1,
                        self.max_retries,
                        wait_s,
                        url,
                    )
                    await asyncio.sleep(wait_s)
                    delay = min(delay * 2, self.backoff_max_seconds)
                    continue
                return response
        if last_response is not None:
            detail = last_response.text or f"HTTP {last_response.status_code}"
            raise self._api_error_class(last_response.status_code, detail)
        raise self._api_error_class(429, "Rate limit: esgotadas tentativas.")

    def _raise_for_status(self, response: httpx.Response) -> None:
        if response.is_success:
            return
        detail = response.text or f"HTTP {response.status_code}"
        raise self._api_error_class(response.status_code, detail)

    async def fetch_client_credentials_token(
        self,
        *,
        client_id: str,
        client_secret: str,
    ) -> tuple[str, int | None]:
        form_body = {
            "client_id": client_id,
            "client_secret": client_secret,
            "grant_type": "client_credentials",
        }
        response = await self._request(
            "POST",
            self._url(self.oauth_token_path),
            form_body=form_body,
        )
        self._raise_for_status(response)
        data = response.json()
        access_token = data.get("access_token") or data.get("accessToken")
        expires_in = data.get("expires_in") or data.get("expiresIn")
        if not isinstance(access_token, str) or not access_token:
            raise self._api_error_class(response.status_code, "Resposta OAuth sem access_token.")
        if isinstance(expires_in, int) and expires_in > 0:
            return access_token, expires_in
        return access_token, None

    async def poll_events(
        self,
        *,
        access_token: str,
        merchant_id: str | None = None,
    ) -> list[dict[str, Any]]:
        headers = self._get_headers(access_token=access_token, merchant_id=merchant_id)
        response = await self._request("GET", self._url(self.events_polling_path), headers=headers)
        if response.status_code == 204:
            return []
        self._raise_for_status(response)
        data = response.json()
        if isinstance(data, list):
            return [item for item in data if isinstance(item, dict)]
        if isinstance(data, dict):
            events = data.get("events") or data.get("items") or data.get("results")
            if isinstance(events, list):
                return [item for item in events if isinstance(item, dict)]
        return []

    async def acknowledge_events(
        self,
        *,
        access_token: str,
        event_ids: list[str],
        merchant_id: str | None = None,
    ) -> None:
        """
        Acknowledge events by their IDs.
        Open Delivery API expects: [{"id": "uuid-1"}, {"id": "uuid-2"}]
        Not: {"ids": ["uuid-1", "uuid-2"]} or {"events": [...]}
        """
        if not event_ids:
            return
        headers = self._get_headers(access_token=access_token, merchant_id=merchant_id)
        # CORREÇÃO: Array de objetos na raiz, não objeto com chave "events" ou "ids"
        payload = [{"id": event_id} for event_id in event_ids]
        response = await self._request(
            "POST",
            self._url(self.events_ack_path),
            headers=headers,
            json_body=payload,
        )
        self._raise_for_status(response)

    async def get_order(self, *, access_token: str, order_id: str, merchant_id: str | None = None) -> dict[str, Any]:
        path = self.order_detail_path_template.format(orderId=order_id)
        headers = self._get_headers(access_token=access_token, merchant_id=merchant_id)
        response = await self._request("GET", self._url(path), headers=headers)
        self._raise_for_status(response)
        payload = response.json()
        if not isinstance(payload, dict):
            raise self._api_error_class(response.status_code, "Detalhe do pedido invalido.")
        return payload


class ClientCredentialsOpenDeliverySession:
    """
    Sessão por tenant com client_id/client_secret: cache de token por expiração
    e uma nova emissão + retry em 401 nas chamadas autenticadas.
    """

    def __init__(
        self,
        client: BaseOpenDeliveryClient,
        *,
        client_id: str,
        client_secret: str,
        merchant_id: str | None,
        default_token_ttl_seconds: int = 3600,
    ) -> None:
        self._client = client
        self._client_id = client_id
        self._client_secret = client_secret
        self._merchant_id = merchant_id
        self._default_token_ttl_seconds = default_token_ttl_seconds
        self._access_token: str | None = None
        self._expires_at: float | None = None

    def _invalidate_token(self) -> None:
        self._access_token = None
        self._expires_at = None

    async def access_token(self) -> str:
        now = time.time()
        skew = 60.0
        if self._access_token and self._expires_at is not None and now < self._expires_at - skew:
            return self._access_token
        token, expires_in = await self._client.fetch_client_credentials_token(
            client_id=self._client_id,
            client_secret=self._client_secret,
        )
        self._access_token = token
        ttl = int(expires_in) if expires_in and expires_in > 0 else self._default_token_ttl_seconds
        self._expires_at = now + float(ttl)
        return self._access_token

    async def poll_events(self) -> list[dict[str, Any]]:
        try:
            return await self._client.poll_events(
                access_token=await self.access_token(),
                merchant_id=self._merchant_id,
            )
        except OpenDeliveryApiError as exc:
            if exc.status_code == 401:
                self._invalidate_token()
                return await self._client.poll_events(
                    access_token=await self.access_token(),
                    merchant_id=self._merchant_id,
                )
            raise

    async def get_order(self, order_id: str) -> dict[str, Any]:
        try:
            return await self._client.get_order(
                access_token=await self.access_token(),
                order_id=order_id,
                merchant_id=self._merchant_id,
            )
        except OpenDeliveryApiError as exc:
            if exc.status_code == 401:
                self._invalidate_token()
                return await self._client.get_order(
                    access_token=await self.access_token(),
                    order_id=order_id,
                    merchant_id=self._merchant_id,
                )
            raise

    async def acknowledge_events(self, event_ids: list[str]) -> None:
        if not event_ids:
            return
        try:
            await self._client.acknowledge_events(
                access_token=await self.access_token(),
                event_ids=event_ids,
                merchant_id=self._merchant_id,
            )
        except OpenDeliveryApiError as exc:
            if exc.status_code == 401:
                self._invalidate_token()
                await self._client.acknowledge_events(
                    access_token=await self.access_token(),
                    event_ids=event_ids,
                    merchant_id=self._merchant_id,
                )
            else:
                raise