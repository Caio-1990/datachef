from __future__ import annotations

import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.settings import Settings
from app.integrations.food_delivery.client import FoodDeliveryApiError, FoodDeliveryClient
from app.integrations.food_delivery.constants import FOODY_LABEL_TOKEN
from app.integrations.food_delivery.mapper import extract_uid
from app.models.integration_enums import ConnectorSlug, IntegrationCredentialType, TenantConnectorStatus
from app.models.integration_sync_log import IntegrationSyncStatus
from app.models.order_enums import OrderSource
from app.repositories.delivery_repository import DeliveryRepository
from app.repositories.integration_repository import IntegrationRepository
from app.repositories.integration_sync_log_repository import IntegrationSyncLogRepository
from app.services.delivery_service import DeliveryService
from app.services.integration_service import IntegrationService

logger = logging.getLogger(__name__)


class FoodDeliveryPollingService:
    def __init__(
        self,
        *,
        session_factory: async_sessionmaker,
        settings: Settings,
        client: FoodDeliveryClient,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.client = client

    async def run_polling_cycle(self) -> None:
        async with self.session_factory() as session:
            repository = IntegrationRepository(session)
            tenant_ids = await repository.list_tenant_ids_for_connector_slug(connector_slug=ConnectorSlug.FOOD_DELIVERY.value)

        if not tenant_ids:
            logger.debug("Polling Foody sem tenants com credenciais.")
            return

        for tenant_id in tenant_ids:
            await self._sync_tenant(tenant_id)

    async def _sync_tenant(self, tenant_id: str) -> None:
        processed = 0
        try:
            token = await self._resolve_token(tenant_id)
            window_end = datetime.now(UTC)
            window_start = window_end - timedelta(hours=2)
            orders = await self.client.get_orders(token=token, start_date=window_start, end_date=window_end)

            order_uids = [uid for uid in (extract_uid(order) for order in orders) if uid]
            known_uids = await self._load_known_uids(tenant_id=tenant_id, uids=order_uids)

            for order_payload in orders:
                processed += await self._ingest_order(tenant_id=tenant_id, order_payload=order_payload)

            if known_uids:
                updated_uids = await self.client.check_updates(token=token, uids=known_uids)
                for uid in updated_uids:
                    order_payload = await self.client.get_order(token=token, uid=uid)
                    tracking_payload: dict | None = None
                    try:
                        tracking_payload = await self.client.get_tracking(token=token, uid=uid)
                    except FoodDeliveryApiError as exc:
                        logger.warning(
                            "Foody get_tracking ignorado uid=%s tenant=%s status=%s",
                            uid,
                            tenant_id,
                            exc.status_code,
                        )
                    processed += await self._ingest_order(
                        tenant_id=tenant_id,
                        order_payload=order_payload,
                        tracking_payload=tracking_payload,
                    )

            await self._mark_connector_active(tenant_id=tenant_id)
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=IntegrationSyncStatus.SUCCESS,
                error_message=None,
                orders_processed=processed,
            )
            logger.info(
                "Polling Foody concluido tenant=%s pedidos=%s processados=%s janela=%s->%s",
                tenant_id,
                len(orders),
                processed,
                window_start.isoformat(),
                window_end.isoformat(),
            )
        except Exception as exc:
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=self._status_from_exception(exc),
                error_message=str(exc),
                orders_processed=processed,
            )
            await self._mark_connector_error(tenant_id=tenant_id, error_message=str(exc))
            logger.exception("Falha no polling Foody tenant=%s", tenant_id)

    async def _resolve_token(self, tenant_id: str) -> str:
        async with self.session_factory() as session:
            integration = IntegrationService(session)
            connector = await integration.repository.get_connector_by_slug(ConnectorSlug.FOOD_DELIVERY.value)
            if connector is None:
                raise FoodDeliveryApiError(404, "Conector Food Delivery nao encontrado.")
            await integration.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=[connector])
            rows = await integration.repository.list_credentials_for_connector(
                tenant_id=tenant_id,
                connector_id=connector.id,
            )
            by_label = {row.label: integration._decrypt(row.encrypted_value) for row in rows}
            token = by_label.get(FOODY_LABEL_TOKEN)
            if token:
                return token

            for row in rows:
                if row.credential_type == IntegrationCredentialType.API_KEY:
                    decrypted = integration._decrypt(row.encrypted_value)
                    if decrypted:
                        return decrypted
            raise FoodDeliveryApiError(400, "Credencial Foody Token nao configurada.")

    async def _load_known_uids(self, *, tenant_id: str, uids: list[str]) -> list[str]:
        async with self.session_factory() as session:
            repository = DeliveryRepository(session)
            known = await repository.list_existing_foody_uids(tenant_id=tenant_id, uids=uids)
        return known

    async def _ingest_order(
        self,
        *,
        tenant_id: str,
        order_payload: dict,
        tracking_payload: dict | None = None,
    ) -> int:
        uid = extract_uid(order_payload)
        if not uid:
            logger.warning("Pedido Foody ignorado sem uid tenant=%s", tenant_id)
            return 0
        raw_payload = dict(order_payload)
        if tracking_payload is not None:
            raw_payload["tracking"] = tracking_payload

        async with self.session_factory() as session:
            delivery_service = DeliveryService(session)
            await delivery_service.upsert_foody_delivery(
                tenant_id=tenant_id,
                payload=raw_payload,
                delivery_class=1,
            )
        return 1

    async def _mark_connector_active(self, *, tenant_id: str) -> None:
        async with self.session_factory() as session:
            integration = IntegrationService(session)
            connector = await integration.repository.get_connector_by_slug(ConnectorSlug.FOOD_DELIVERY.value)
            if connector is None:
                return
            tenant_connector = await integration.repository.get_tenant_connector(tenant_id=tenant_id, connector_id=connector.id)
            if tenant_connector is None:
                return
            await integration.repository.set_tenant_connector_status(
                tenant_connector=tenant_connector,
                status=TenantConnectorStatus.ACTIVE,
                error_message=None,
            )
            await session.commit()

    async def _mark_connector_error(self, *, tenant_id: str, error_message: str) -> None:
        async with self.session_factory() as session:
            integration = IntegrationService(session)
            connector = await integration.repository.get_connector_by_slug(ConnectorSlug.FOOD_DELIVERY.value)
            if connector is None:
                return
            tenant_connector = await integration.repository.get_tenant_connector(tenant_id=tenant_id, connector_id=connector.id)
            if tenant_connector is None:
                return
            await integration.repository.set_tenant_connector_status(
                tenant_connector=tenant_connector,
                status=TenantConnectorStatus.AUTH_ERROR,
                error_message=error_message,
            )
            await session.commit()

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
                source=OrderSource.FOOD_DELIVERY,
                status=status,
                error_message=error_message,
                orders_processed=orders_processed,
            )
            await session.commit()

    @staticmethod
    def _status_from_exception(exc: Exception) -> IntegrationSyncStatus:
        if isinstance(exc, FoodDeliveryApiError) and exc.status_code in {401, 403}:
            return IntegrationSyncStatus.AUTH_ERROR
        return IntegrationSyncStatus.ERROR
