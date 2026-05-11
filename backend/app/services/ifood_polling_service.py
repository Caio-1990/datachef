import asyncio
import logging
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.settings import IfoodTenantConfig, Settings
from app.integrations.ifood_client import (
    IfoodApiError,
    IfoodClient,
    IfoodRateLimitError,
    IfoodUnauthorizedError,
)
from app.models.integration_sync_log import IntegrationSyncStatus
from app.models.order_enums import OrderSource
from app.repositories.integration_sync_log_repository import IntegrationSyncLogRepository
from app.services.ifood_financial_parser import IfoodFinancialParser
from app.services.order_service import OrderService

logger = logging.getLogger(__name__)


@dataclass
class TenantPollingState:
    access_token: str | None = None
    access_token_expires_at: datetime | None = None
    last_cursor_at: datetime | None = None


class IfoodPollingService:
    def __init__(
        self,
        *,
        session_factory: async_sessionmaker,
        settings: Settings,
        client: IfoodClient,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.client = client
        self._state_by_tenant: dict[str, TenantPollingState] = {}
        self._tenant_locks: dict[str, asyncio.Lock] = {}
        self._consecutive_failures_by_tenant: dict[str, int] = {}

    async def run_polling_cycle(self) -> None:
        if not self.settings.ifood_tenant_configs:
            logger.debug("Polling iFood sem tenants configurados.")
            return

        tasks = [self._sync_tenant(tenant_config) for tenant_config in self.settings.ifood_tenant_configs]
        await asyncio.gather(*tasks)

    async def _sync_tenant(self, tenant_config: IfoodTenantConfig) -> None:
        lock = self._tenant_locks.setdefault(tenant_config.tenant_id, asyncio.Lock())
        async with lock:
            state = self._state_by_tenant.setdefault(tenant_config.tenant_id, TenantPollingState())
            window_end = datetime.now(UTC)
            window_start = state.last_cursor_at or window_end - timedelta(seconds=self.settings.ifood_polling_window_seconds)
            try:
                access_token = await self._ensure_access_token(tenant_config=tenant_config, state=state)
                events = await self._fetch_events_with_retry(
                    tenant_config=tenant_config,
                    state=state,
                    access_token=access_token,
                    window_start=window_start,
                    window_end=window_end,
                )

                processed_orders = 0
                for event in events:
                    processed = await self._ingest_event(
                        tenant_id=tenant_config.tenant_id,
                        event=event,
                        changed_at=window_end,
                    )
                    if processed:
                        processed_orders += 1

                state.last_cursor_at = window_end
                self._consecutive_failures_by_tenant[tenant_config.tenant_id] = 0
                await self._record_sync_log(
                    tenant_id=tenant_config.tenant_id,
                    status=IntegrationSyncStatus.SUCCESS,
                    error_message=None,
                    orders_processed=processed_orders,
                )
                logger.info(
                    "Polling iFood concluido tenant=%s eventos=%s processados=%s janela=%s->%s",
                    tenant_config.tenant_id,
                    len(events),
                    processed_orders,
                    window_start.isoformat(),
                    window_end.isoformat(),
                )
            except Exception as exc:
                failure_count = self._consecutive_failures_by_tenant.get(tenant_config.tenant_id, 0) + 1
                self._consecutive_failures_by_tenant[tenant_config.tenant_id] = failure_count
                sync_status = self._status_from_exception(exc)
                await self._record_sync_log(
                    tenant_id=tenant_config.tenant_id,
                    status=sync_status,
                    error_message=str(exc),
                    orders_processed=0,
                )
                if failure_count >= 3:
                    logger.error(
                        "Polling iFood com falhas consecutivas tenant=%s falhas=%s severity=critical erro=%s",
                        tenant_config.tenant_id,
                        failure_count,
                        str(exc),
                        extra={
                            "severity": "critical",
                            "tenant_id": tenant_config.tenant_id,
                            "consecutive_failures": failure_count,
                        },
                    )
                raise

    async def _fetch_events_with_retry(
        self,
        *,
        tenant_config: IfoodTenantConfig,
        state: TenantPollingState,
        access_token: str,
        window_start: datetime,
        window_end: datetime,
    ) -> list[dict]:
        backoff = self.settings.ifood_backoff_base_seconds
        token = access_token
        for attempt in range(1, self.settings.ifood_max_retries + 1):
            try:
                return await self.client.fetch_events(
                    access_token=token,
                    created_from_iso=window_start.isoformat(),
                    created_to_iso=window_end.isoformat(),
                )
            except IfoodUnauthorizedError:
                token = await self._refresh_access_token(tenant_config=tenant_config, state=state)
            except IfoodRateLimitError as exc:
                wait_seconds = exc.retry_after_seconds or min(backoff, self.settings.ifood_backoff_max_seconds)
                logger.warning(
                    "Rate limit iFood tenant=%s tentativa=%s aguardando=%.1fs",
                    tenant_config.tenant_id,
                    attempt,
                    wait_seconds,
                )
                await asyncio.sleep(wait_seconds)
                backoff = min(backoff * 2, self.settings.ifood_backoff_max_seconds)
            except IfoodApiError:
                if attempt >= self.settings.ifood_max_retries:
                    raise
                await asyncio.sleep(backoff)
                backoff = min(backoff * 2, self.settings.ifood_backoff_max_seconds)
        return []

    async def _ensure_access_token(
        self,
        *,
        tenant_config: IfoodTenantConfig,
        state: TenantPollingState,
    ) -> str:
        if state.access_token is None or state.access_token_expires_at is None:
            return await self._refresh_access_token(tenant_config=tenant_config, state=state)
        if datetime.now(UTC) >= state.access_token_expires_at - timedelta(seconds=30):
            return await self._refresh_access_token(tenant_config=tenant_config, state=state)
        return state.access_token

    async def _refresh_access_token(
        self,
        *,
        tenant_config: IfoodTenantConfig,
        state: TenantPollingState,
    ) -> str:
        access_token, expires_in_seconds = await self.client.refresh_access_token(
            client_id=tenant_config.client_id,
            client_secret=tenant_config.client_secret,
            refresh_token=tenant_config.refresh_token,
        )
        state.access_token = access_token
        if isinstance(expires_in_seconds, int) and expires_in_seconds > 0:
            state.access_token_expires_at = datetime.now(UTC) + timedelta(seconds=expires_in_seconds)
        else:
            state.access_token_expires_at = datetime.now(UTC) + timedelta(minutes=15)
        return access_token

    async def _ingest_event(
        self,
        *,
        tenant_id: str,
        event: dict[str, Any],
        changed_at: datetime,
    ) -> bool:
        external_id = self._extract_external_id(event)
        if external_id is None:
            logger.warning("Evento iFood ignorado sem order id tenant=%s", tenant_id)
            return False

        status = self._extract_status(event)
        item_payloads = self._extract_items(event)
        order_date = self._extract_order_date(event)
        financial = IfoodFinancialParser.parse(event)

        async with self.session_factory() as session:
            order_service = OrderService(session)
            await order_service.upsert_ifood_order(
                tenant_id=tenant_id,
                external_id=external_id,
                ifood_status=status,
                gross_value=financial.gross_value,
                commission_value=financial.commission_value,
                platform_discount=financial.platform_discount,
                store_discount=financial.store_discount,
                items=item_payloads,
                source_event=event,
                changed_at=changed_at,
                order_date=order_date,
            )
        return True

    @staticmethod
    def _extract_external_id(event: dict[str, Any]) -> str | None:
        for key in ("orderId", "order_id", "id", "externalId"):
            value = event.get(key)
            if isinstance(value, str) and value:
                return value
        order_data = event.get("order")
        if isinstance(order_data, dict):
            value = order_data.get("id")
            if isinstance(value, str) and value:
                return value
        return None

    @staticmethod
    def _extract_status(event: dict[str, Any]) -> str | None:
        for key in ("status", "code", "eventType", "orderStatus"):
            value = event.get(key)
            if isinstance(value, str) and value:
                return value
        order_data = event.get("order")
        if isinstance(order_data, dict):
            value = order_data.get("status")
            if isinstance(value, str) and value:
                return value
        return None

    @staticmethod
    def _extract_order_date(event: dict[str, Any]) -> datetime | None:
        candidates: list[Any] = [
            event.get("createdAt"),
            event.get("created_at"),
            event.get("orderCreatedAt"),
            event.get("order_created_at"),
        ]
        order_data = event.get("order")
        if isinstance(order_data, dict):
            candidates.extend(
                [
                    order_data.get("createdAt"),
                    order_data.get("created_at"),
                    order_data.get("date"),
                ]
            )
        for raw in candidates:
            if not isinstance(raw, str) or not raw.strip():
                continue
            normalized = raw.strip().replace("Z", "+00:00")
            try:
                return datetime.fromisoformat(normalized)
            except ValueError:
                continue
        return None

    @staticmethod
    def _status_from_exception(exc: Exception) -> IntegrationSyncStatus:
        if isinstance(exc, IfoodRateLimitError):
            return IntegrationSyncStatus.RATE_LIMIT
        if isinstance(exc, IfoodUnauthorizedError):
            return IntegrationSyncStatus.AUTH_ERROR
        return IntegrationSyncStatus.ERROR

    async def _record_sync_log(
        self,
        *,
        tenant_id: str,
        status: IntegrationSyncStatus,
        error_message: str | None,
        orders_processed: int,
    ) -> None:
        async with self.session_factory() as session:
            repository = IntegrationSyncLogRepository(session)
            await repository.create(
                tenant_id=tenant_id,
                source=OrderSource.IFOOD,
                status=status,
                error_message=error_message,
                orders_processed=orders_processed,
            )
            await session.commit()

    @staticmethod
    def _extract_items(event: dict[str, Any]) -> list[dict[str, Any]]:
        raw_items = event.get("items")
        if not isinstance(raw_items, list):
            return []
        parsed: list[dict[str, Any]] = []
        for item in raw_items:
            if not isinstance(item, dict):
                continue
            parsed.append(
                {
                    "item_external_id": item.get("id") or item.get("externalId"),
                    "item_name": str(item.get("name", "Item sem nome")),
                    "quantity": item.get("quantity", 0),
                    "unit_price": item.get("unitPrice", 0),
                    "total_price": item.get("totalPrice", 0),
                }
            )
        return parsed

