from __future__ import annotations
import logging
from datetime import UTC, datetime
from decimal import Decimal
from sqlalchemy.ext.asyncio import async_sessionmaker
from app.core.settings import Settings
from app.integrations.accon.client import AcconApiError, AcconClient
from app.integrations.accon.constants import ACCON_LABEL_CLIENT_ID, ACCON_LABEL_CLIENT_SECRET, ACCON_LABEL_MERCHANT_ID
from app.integrations.accon.mapper import (
    extract_accon_order_external_id,
    extract_commission_value,
    extract_event_id,
    extract_gross_value,
    extract_order_id_from_event,
    extract_platform_discount,
    extract_raw_status_from_order,
    map_open_delivery_items,
)
from app.integrations.open_delivery.base_client import ClientCredentialsOpenDeliverySession
from app.models.integration_enums import ConnectorSlug, TenantConnectorStatus
from app.models.integration_sync_log import IntegrationSyncStatus
from app.models.order_enums import OrderSource
from app.repositories.integration_repository import IntegrationRepository
from app.repositories.integration_sync_log_repository import IntegrationSyncLogRepository
from app.services.integration_service import IntegrationService
from app.services.order_service import OrderService
logger = logging.getLogger(__name__)
class AcconPollingService:
    def __init__(
        self,
        *,
        session_factory: async_sessionmaker,
        settings: Settings,
        client: AcconClient,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.client = client
    async def run_polling_cycle(self) -> None:
        if not self.settings.acco_api_base_url:
            logger.debug("Polling Accon desabilitado: ACCO_API_BASE_URL vazio.")
            return
        async with self.session_factory() as session:
            repository = IntegrationRepository(session)
            tenant_ids = await repository.list_tenant_ids_for_connector_slug(connector_slug=ConnectorSlug.ACCON.value)
        if not tenant_ids:
            logger.debug("Polling Accon sem tenants com credenciais.")
            return
        for tenant_id in tenant_ids:
            await self._sync_tenant(tenant_id)
    async def _sync_tenant(self, tenant_id: str) -> None:
        processed = 0
        try:
            async with self.session_factory() as session:
                integration = IntegrationService(session)
                connector = await integration.repository.get_connector_by_slug(ConnectorSlug.ACCON.value)
                if connector is None:
                    raise AcconApiError(404, "Conector Accon nao encontrado.")
                await integration.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=[connector])
                rows = await integration.repository.list_credentials_for_connector(
                    tenant_id=tenant_id,
                    connector_id=connector.id,
                )
                by_label: dict[str, str] = {}
                for row in rows:
                    by_label[row.label] = integration._decrypt(row.encrypted_value)
                client_id = by_label.get(ACCON_LABEL_CLIENT_ID)
                client_secret = by_label.get(ACCON_LABEL_CLIENT_SECRET)
                merchant_id = by_label.get(ACCON_LABEL_MERCHANT_ID)
                if not client_id or not client_secret or not merchant_id:
                    raise AcconApiError(400, "Credenciais Accon incompletas (Client ID, Client Secret, Merchant ID).")
            session_od = ClientCredentialsOpenDeliverySession(
                self.client,
                client_id=client_id,
                client_secret=client_secret,
                merchant_id=merchant_id,
            )
            events = await session_od.poll_events()
            event_ids: set[str] = set()
            changed_at = datetime.now(UTC)
            for event in events:
                eid = extract_event_id(event)
                if eid and isinstance(eid, str) and eid.strip():
                    event_ids.add(eid.strip())
                order_id = extract_order_id_from_event(event)
                if not order_id:
                    logger.warning("Evento Accon ignorado sem order id tenant=%s", tenant_id)
                    continue
                order_payload = await session_od.get_order(order_id)
                resolved = extract_accon_order_external_id(order_payload)
                external_id = str(resolved or order_id)
                raw_status = extract_raw_status_from_order(order_payload)
                gross = extract_gross_value(order_payload)
                platform_discount = extract_platform_discount(order_payload)
                commission_value = extract_commission_value(order_payload)
                items = map_open_delivery_items(order_payload)
                order_date = self._extract_order_date(order_payload)
                async with self.session_factory() as session:
                    order_service = OrderService(session)
                    await order_service.upsert_accon_order(
                        tenant_id=tenant_id,
                        external_id=external_id,
                        open_delivery_status=raw_status,
                        gross_value=gross,
                        commission_value=commission_value,
                        platform_discount=platform_discount,
                        store_discount=Decimal("0"),
                        items=items,
                        source_event={"event": event, "order": order_payload},
                        changed_at=changed_at,
                        order_date=order_date,
                    )
                processed += 1
            # CORREÇÃO: Acknowledge ANTES de fechar sessão e com validação
            if event_ids:
                event_list = sorted(list(event_ids))  # Ordena para log consistente
                logger.debug("Accon acknowledge eventos=%s tenant=%s", len(event_list), tenant_id)
                await session_od.acknowledge_events(event_list)
            async with self.session_factory() as session:
                integration = IntegrationService(session)
                connector = await integration.repository.get_connector_by_slug(ConnectorSlug.ACCON.value)
                if connector:
                    tenant_connector = await integration.repository.get_tenant_connector(
                        tenant_id=tenant_id, connector_id=connector.id
                    )
                    if tenant_connector:
                        await integration.repository.set_tenant_connector_status(
                            tenant_connector=tenant_connector,
                            status=TenantConnectorStatus.ACTIVE,
                            error_message=None,
                        )
                    await session.commit()
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=IntegrationSyncStatus.SUCCESS,
                error_message=None,
                orders_processed=processed,
            )
            logger.info("Polling Accon concluido tenant=%s eventos=%s processados=%s", tenant_id, len(events), processed)
        except Exception as exc:
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=IntegrationSyncStatus.ERROR,
                error_message=str(exc),
                orders_processed=processed,
            )
            logger.exception("Falha no polling Accon tenant=%s", tenant_id)
    @staticmethod
    def _extract_order_date(order_payload: dict) -> datetime | None:
        for key in ("createdAt", "created_at", "date", "orderDate", "createdDateTime"):
            raw = order_payload.get(key)
            if not isinstance(raw, str) or not raw.strip():
                continue
            normalized = raw.strip().replace("Z", "+00:00")
            try:
                return datetime.fromisoformat(normalized)
            except ValueError:
                continue
        return None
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
                source=OrderSource.ACCON,
                status=status,
                error_message=error_message,
                orders_processed=orders_processed,
            )
            await session.commit()