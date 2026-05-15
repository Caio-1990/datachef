"""Sincronização de vendas Saipos (search_sales + sales_items)."""

from __future__ import annotations

import asyncio
import logging
from datetime import UTC, datetime, timedelta

from sqlalchemy.ext.asyncio import async_sessionmaker

from app.core.settings import Settings
from app.integrations.saipos.client import DateColumnFilter, SaiposApiError, SaiposClient
from app.integrations.saipos.constants import SAIPOS_LABEL_JWT, normalize_saipos_jwt
from app.integrations.saipos.channel_mapper import identify_channel
from app.integrations.saipos.mapper import (
    extract_gross_value,
    extract_store_discount,
    generate_external_id,
    map_saipos_items_for_sale,
    map_saipos_to_order,
    order_source_for_channel,
    sale_cancelled,
    saipos_sale_to_pipeline_statuses,
)
from app.integrations.saipos.utils import flatten_saipos_sales_items_rows, parse_saipos_datetime
from app.models.integration_enums import ConnectorSlug, IntegrationCredentialType, TenantConnectorStatus
from app.models.integration_sync_log import IntegrationSyncStatus
from app.models.order_enums import OrderSource
from app.repositories.integration_repository import IntegrationRepository
from app.repositories.integration_sync_log_repository import IntegrationSyncLogRepository
from app.services.integration_service import IntegrationService
from app.services.order_service import OrderService

logger = logging.getLogger(__name__)

_PAGE_LIMIT = 1000


class SaiposPollingService:
    def __init__(
        self,
        *,
        session_factory: async_sessionmaker,
        settings: Settings,
        client: SaiposClient,
    ) -> None:
        self.session_factory = session_factory
        self.settings = settings
        self.client = client
        self._sync_lock = asyncio.Lock()

    async def run_full_import(self) -> None:
        """Sincronização longa: histórico por ``shift_date`` (até N dias em janelas de 15) + refresh ``updated_at`` recente."""
        if not self.settings.saipos_polling_enabled:
            logger.debug("Import Saipos desabilitado por configuracao.")
            return
        async with self._sync_lock:
            async with self.session_factory() as session:
                repository = IntegrationRepository(session)
                tenant_ids = await repository.list_tenant_ids_for_connector_slug(connector_slug=ConnectorSlug.SAIPOS.value)
            if not tenant_ids:
                logger.debug("Import Saipos sem tenants com credenciais.")
                return

            total_days = int(self.settings.saipos_historical_days)
            chunk_days = 15
            iterations = max(1, (total_days + chunk_days - 1) // chunk_days)
            end_cursor = datetime.now(UTC)
            for i in range(iterations):
                start_cursor = end_cursor - timedelta(days=chunk_days)
                logger.info(
                    "Saipos historico chunk %s/%s shift_date [%s .. %s]",
                    i + 1,
                    iterations,
                    start_cursor.isoformat(),
                    end_cursor.isoformat(),
                )
                for tenant_id in tenant_ids:
                    await self._sync_tenant(
                        tenant_id,
                        start_utc=start_cursor,
                        end_utc=end_cursor,
                        date_column="shift_date",
                    )
                end_cursor = start_cursor

            end_utc = datetime.now(UTC)
            start_recent = end_utc - timedelta(days=2)
            for tenant_id in tenant_ids:
                await self._sync_tenant(
                    tenant_id,
                    start_utc=start_recent,
                    end_utc=end_utc,
                    date_column="updated_at",
                )

    async def run_polling_cycle(self) -> None:
        if not self.settings.saipos_polling_enabled:
            logger.debug("Polling Saipos desabilitado por configuracao.")
            return

        async with self._sync_lock:
            async with self.session_factory() as session:
                repository = IntegrationRepository(session)
                tenant_ids = await repository.list_tenant_ids_for_connector_slug(connector_slug=ConnectorSlug.SAIPOS.value)

            if not tenant_ids:
                logger.debug("Polling Saipos sem tenants com credenciais.")
                return

            end_utc = datetime.now(UTC)
            start_utc = end_utc - timedelta(days=15)
            for tenant_id in tenant_ids:
                await self._sync_tenant(
                    tenant_id,
                    start_utc=start_utc,
                    end_utc=end_utc,
                    date_column="updated_at",
                )

    async def run_daily_window(
        self,
        *,
        start_utc: datetime,
        end_utc: datetime,
        date_column: DateColumnFilter = "updated_at",
    ) -> None:
        """Janela explícita (ex.: job 05:30 BRT)."""
        if not self.settings.saipos_polling_enabled:
            return
        async with self._sync_lock:
            async with self.session_factory() as session:
                repository = IntegrationRepository(session)
                tenant_ids = await repository.list_tenant_ids_for_connector_slug(connector_slug=ConnectorSlug.SAIPOS.value)
            for tenant_id in tenant_ids:
                await self._sync_tenant(tenant_id, start_utc=start_utc, end_utc=end_utc, date_column=date_column)

    async def _sync_tenant(
        self,
        tenant_id: str,
        *,
        start_utc: datetime,
        end_utc: datetime,
        date_column: DateColumnFilter,
    ) -> None:
        processed = 0
        try:
            token = await self._resolve_token(tenant_id)
            sales, items_raw = await self.client.get_all_sales_with_items(
                token=token,
                date_column=date_column,
                start=start_utc,
                end=end_utc,
                page_limit=_PAGE_LIMIT,
            )
            items = flatten_saipos_sales_items_rows(items_raw)

            for sale in sales:
                channel = identify_channel(sale)
                if channel is None:
                    continue
                ext = generate_external_id(sale, channel)
                src = order_source_for_channel(channel)
                gross = extract_gross_value(sale)
                store_disc = extract_store_discount(sale)

                sid = sale.get("id_sale")
                mapped_items = map_saipos_items_for_sale(sale_id=sid if sid is not None else "", items=items)
                created_at = parse_saipos_datetime(sale.get("created_at"))
                updated_at = parse_saipos_datetime(sale.get("updated_at"))
                table_meta = map_saipos_to_order(sale)

                ifood_st, od_st = saipos_sale_to_pipeline_statuses(sale)

                async with self.session_factory() as session:
                    order_service = OrderService(session)
                    await order_service.upsert_from_saipos(
                        tenant_id=tenant_id,
                        target_source=src,
                        external_id=ext,
                        cancelled=sale_cancelled(sale),
                        gross_value=gross,
                        store_discount=store_disc,
                        items=mapped_items,
                        created_at=created_at,
                        updated_at=updated_at,
                        source_event={"saipos_sale": sale, "saipos_items": mapped_items},
                        table_number=table_meta.get("table_number"),
                        table_notes=table_meta.get("table_notes"),
                        ifood_status=ifood_st,
                        open_delivery_status=od_st,
                    )
                processed += 1

            await self._mark_connector_active(tenant_id=tenant_id)
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=IntegrationSyncStatus.SUCCESS,
                error_message=None,
                orders_processed=processed,
            )
            logger.info(
                "Polling Saipos concluido tenant=%s vendas=%s itens=%s processados=%s",
                tenant_id,
                len(sales),
                len(items),
                processed,
            )
        except Exception as exc:
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=self._status_from_exception(exc),
                error_message=str(exc),
                orders_processed=processed,
            )
            await self._mark_connector_error(tenant_id=tenant_id, error_message=str(exc))
            logger.exception("Falha no polling Saipos tenant=%s", tenant_id)

    async def _resolve_token(self, tenant_id: str) -> str:
        async with self.session_factory() as session:
            integration = IntegrationService(session)
            connector = await integration.repository.get_connector_by_slug(ConnectorSlug.SAIPOS.value)
            if connector is None:
                raise SaiposApiError(404, "Conector Saipos nao encontrado.")
            await integration.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=[connector])
            rows = await integration.repository.list_credentials_for_connector(
                tenant_id=tenant_id,
                connector_id=connector.id,
            )
            by_label = {row.label: integration._decrypt(row.encrypted_value) for row in rows}
            token = by_label.get(SAIPOS_LABEL_JWT)
            if token:
                return normalize_saipos_jwt(token)
            for row in rows:
                if row.credential_type == IntegrationCredentialType.API_KEY:
                    v = integration._decrypt(row.encrypted_value)
                    if v:
                        return normalize_saipos_jwt(v)
            raise SaiposApiError(400, "Credencial Saipos JWT nao configurada.")

    async def _mark_connector_active(self, *, tenant_id: str) -> None:
        async with self.session_factory() as session:
            integration = IntegrationService(session)
            connector = await integration.repository.get_connector_by_slug(ConnectorSlug.SAIPOS.value)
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
            connector = await integration.repository.get_connector_by_slug(ConnectorSlug.SAIPOS.value)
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
                source=OrderSource.SAIPOS,
                status=status,
                error_message=error_message,
                orders_processed=orders_processed,
            )
            await session.commit()

    @staticmethod
    def _status_from_exception(exc: Exception) -> IntegrationSyncStatus:
        if isinstance(exc, SaiposApiError) and exc.status_code in {401, 403}:
            return IntegrationSyncStatus.AUTH_ERROR
        if isinstance(exc, SaiposApiError) and exc.status_code == 429:
            return IntegrationSyncStatus.RATE_LIMIT
        return IntegrationSyncStatus.ERROR
