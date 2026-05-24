"""Cliente HTTP API Saipos (GET /search_sales, GET /sales_items)."""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import datetime
from typing import Any, Literal

import httpx

from app.integrations.saipos.utils import format_saipos_query_datetime

logger = logging.getLogger(__name__)

DateColumnFilter = Literal["shift_date", "created_at", "updated_at"]

# 500 req / 5 min => espaçamento mínimo entre chamadas (~0,65s)
_MIN_INTERVAL_SECONDS = 0.65


class SaiposApiError(Exception):
    """Erro retornado pela API Saipos (HTTP ou payload inválido)."""

    def __init__(self, status_code: int, message: str) -> None:
        self.status_code = status_code
        self.message = message
        super().__init__(f"Saipos API Error {status_code}: {message}")


class SaiposClient:
    def __init__(
        self,
        *,
        base_url: str | None = None,
        timeout_seconds: int = 90,
    ) -> None:
        self.base_url = (base_url or "https://data.saipos.io/v1").rstrip("/")
        self.timeout_seconds = timeout_seconds
        self._last_request_at: float = 0.0
        self._throttle_lock = asyncio.Lock()

    def _headers(self, token: str) -> dict[str, str]:
        return {"Authorization": f"Bearer {token}", "Accept": "application/json"}

    async def _throttle(self) -> None:
        async with self._throttle_lock:
            now = time.monotonic()
            wait = self._last_request_at + _MIN_INTERVAL_SECONDS - now
            if wait > 0:
                await asyncio.sleep(wait)
            self._last_request_at = time.monotonic()

    @staticmethod
    def _normalize_list_payload(data: Any) -> list[dict[str, Any]]:
        if isinstance(data, list):
            return [x for x in data if isinstance(x, dict)]
        if isinstance(data, dict):
            for key in ("data", "sales", "results", "rows", "items"):
                v = data.get(key)
                if isinstance(v, list):
                    return [x for x in v if isinstance(x, dict)]
        return []

    def _error_detail(self, response: httpx.Response) -> str:
        ctype = (response.headers.get("content-type") or "").lower()
        if "application/json" in ctype:
            try:
                return str(response.json())
            except Exception:
                pass
        return (response.text or "")[:500]

    async def _get(
        self,
        *,
        token: str,
        path: str,
        date_column: DateColumnFilter,
        start: datetime,
        end: datetime,
        limit: int,
        offset: int,
    ) -> Any:
        await self._throttle()
        start_s = format_saipos_query_datetime(start)
        end_s = format_saipos_query_datetime(end)
        params = {
            "p_date_column_filter": date_column,
            "p_filter_date_start": start_s,
            "p_filter_date_end": end_s,
            "p_limit": min(max(1, limit), 1000),
            "p_offset": max(0, offset),
        }
        url = f"{self.base_url}{path}"
        async with httpx.AsyncClient(timeout=self.timeout_seconds) as client:
            response = await client.get(url, headers=self._headers(token), params=params)

        if response.status_code == 401:
            raise SaiposApiError(401, "Token invalido ou expirado.")
        if response.status_code == 429:
            raise SaiposApiError(429, "Rate limit excedido. Aguarde 5 minutos.")
        if response.status_code >= 400:
            detail = self._error_detail(response)
            raise SaiposApiError(response.status_code, detail or f"HTTP {response.status_code}")

        try:
            return response.json()
        except Exception as exc:
            raise SaiposApiError(500, f"Resposta Saipos invalida (JSON): {exc}") from exc

    async def get_sales(
        self,
        *,
        token: str,
        date_column: DateColumnFilter,
        start: datetime,
        end: datetime,
        limit: int = 1000,
        offset: int = 0,
    ) -> Any:
        """GET /search_sales — datas no formato ``YYYY-MM-DDTHH:MM:SS`` (horário de São Paulo)."""
        return await self._get(
            token=token,
            path="/search_sales",
            date_column=date_column,
            start=start,
            end=end,
            limit=limit,
            offset=offset,
        )

    async def get_sales_items(
        self,
        *,
        token: str,
        date_column: DateColumnFilter,
        start: datetime,
        end: datetime,
        limit: int = 1000,
        offset: int = 0,
    ) -> Any:
        """GET /sales_items — mesmos parâmetros; API aceita também espaço no lugar de ``T``."""
        return await self._get(
            token=token,
            path="/sales_items",
            date_column=date_column,
            start=start,
            end=end,
            limit=limit,
            offset=offset,
        )

    async def _fetch_all_pages_with_429_retry(
        self,
        *,
        token: str,
        path: str,
        date_column: DateColumnFilter,
        start: datetime,
        end: datetime,
        page_limit: int,
    ) -> list[dict[str, Any]]:
        merged: list[dict[str, Any]] = []
        offset = 0
        limit = min(max(1, page_limit), 1000)
        while True:
            while True:
                try:
                    payload = await self._get(
                        token=token,
                        path=path,
                        date_column=date_column,
                        start=start,
                        end=end,
                        limit=limit,
                        offset=offset,
                    )
                    batch = self._normalize_list_payload(payload)
                    break
                except SaiposApiError as exc:
                    if exc.status_code == 429:
                        logger.warning(
                            "Saipos HTTP 429 (rate limit); aguardando 300s antes de retentar path=%s offset=%s",
                            path,
                            offset,
                        )
                        await asyncio.sleep(300)
                        continue
                    if exc.status_code == 504:
                        logger.warning(
                            "Saipos HTTP 504 (gateway timeout); aguardando 300s antes de retentar path=%s offset=%s",
                            path,
                            offset,
                        )
                        await asyncio.sleep(300)
                        continue
                    raise
            merged.extend(batch)
            if len(batch) < limit:
                break
            offset += limit
        return merged

    async def get_all_sales_with_items(
        self,
        *,
        token: str,
        date_column: DateColumnFilter,
        start: datetime,
        end: datetime,
        page_limit: int = 1000,
    ) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
        """
        Busca todas as páginas de vendas e de itens no período.
        Em HTTP 429 ou 504, aguarda 5 minutos, registra log e retenta a mesma página.
        """
        sales = await self._fetch_all_pages_with_429_retry(
            token=token,
            path="/search_sales",
            date_column=date_column,
            start=start,
            end=end,
            page_limit=page_limit,
        )
        items = await self._fetch_all_pages_with_429_retry(
            token=token,
            path="/sales_items",
            date_column=date_column,
            start=start,
            end=end,
            page_limit=page_limit,
        )
        return sales, items
