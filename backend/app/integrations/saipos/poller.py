"""Sincronização de vendas Saipos (search_sales + sales_items)."""
from __future__ import annotations
import asyncio
import logging
from datetime import UTC, date, datetime, time, timedelta
from typing import TypedDict
from sqlalchemy.ext.asyncio import async_sessionmaker
from app.core.settings import Settings
from app.integrations.saipos.client import DateColumnFilter, SaiposApiError, SaiposClient
from app.integrations.saipos.constants import SAIPOS_LABEL_JWT, normalize_saipos_jwt
from app.integrations.saipos.channel_mapper import identify_channel
from app.integrations.saipos.mapper import (
    extract_gross_value,
    extract_net_value,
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
_CHUNK_DAYS = 1  # Janelas de 1 dia para evitar timeout 504 em chunks grandes
class SaiposSyncResult(TypedDict):
    success: bool
    message: str
    orders_processed: int
def _friendly_sync_error(exc: Exception) -> str:
    if isinstance(exc, SaiposApiError):
        if exc.status_code in {401, 403}:
            return "Não foi possível sincronizar: token Saipos inválido ou expirado. Atualize em Configurar."
        if exc.status_code == 429:
            return "Limite de requisições da Saipos atingido. Tente novamente em alguns minutos."
        return f"Não foi possível sincronizar com a Saipos: {exc.message}"
    return "Não foi possível sincronizar com a Saipos. Verifique a conexão e tente novamente."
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
        """Sincronização longa: histórico por ``created_at`` (até N dias em janelas de 15) + refresh ``updated_at`` recente."""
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
                    "Saipos historico chunk %s/%s created_at [%s .. %s]",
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
                        date_column="created_at",
                    )
                end_cursor = start_cursor
            # Refresh final com updated_at dos últimos 2 dias
            end_utc = datetime.now(UTC)
            start_recent = end_utc - timedelta(days=2)
            logger.info("Saipos refresh final updated_at [%s .. %s]", start_recent.isoformat(), end_utc.isoformat())
            for tenant_id in tenant_ids:
                await self._sync_tenant(
                    tenant_id,
                    start_utc=start_recent,
                    end_utc=end_utc,
                    date_column="updated_at",
                )
    async def run_polling_cycle(self) -> SaiposSyncResult:
        """
        Sincroniza últimos 15 dias (created_at) em chunks de 1 dia.
        Usado no botão manual e no job 08:30 UTC.
        """
        if not self.settings.saipos_polling_enabled:
            return {
                "success": False,
                "message": "Integração Saipos desativada no servidor.",
                "orders_processed": 0,
            }
        total_processed = 0
        try:
            async with self._sync_lock:
                async with self.session_factory() as session:
                    repository = IntegrationRepository(session)
                    tenant_ids = await repository.list_tenant_ids_for_connector_slug(
                        connector_slug=ConnectorSlug.SAIPOS.value
                    )
                if not tenant_ids:
                    return {
                        "success": False,
                        "message": "Configure o token JWT da Saipos em Configurar antes de sincronizar.",
                        "orders_processed": 0,
                    }
                end_utc = datetime.now(UTC)
                start_utc = end_utc - timedelta(days=15)
                
                logger.info("Polling Saipos created_at [%s .. %s] em chunks de %s dias", 
                           start_utc.isoformat(), end_utc.isoformat(), _CHUNK_DAYS)
                
                for tenant_id in tenant_ids:
                    processed = await self._sync_tenant_chunked(
                        tenant_id,
                        start_utc=start_utc,
                        end_utc=end_utc,
                        date_column="created_at",
                    )
                    total_processed += processed
        except Exception as exc:
            return {
                "success": False,
                "message": _friendly_sync_error(exc),
                "orders_processed": total_processed,
            }
        if total_processed == 0:
            return {
                "success": True,
                "message": "Sincronização concluída. Nenhum pedido novo no período.",
                "orders_processed": 0,
            }
        return {
            "success": True,
            "message": f"Sincronização concluída com sucesso. {total_processed} pedidos atualizados.",
            "orders_processed": total_processed,
        }
    async def run_daily_window(
        self,
        *,
        start_utc: datetime,
        end_utc: datetime,
        date_column: DateColumnFilter = "created_at",
    ) -> None:
        """Janela explícita (ex.: job 05:30 BRT com created_at)."""
        if not self.settings.saipos_polling_enabled:
            return
        async with self._sync_lock:
            async with self.session_factory() as session:
                repository = IntegrationRepository(session)
                tenant_ids = await repository.list_tenant_ids_for_connector_slug(connector_slug=ConnectorSlug.SAIPOS.value)
            
            logger.info("Saipos janela manual %s [%s .. %s]", date_column, start_utc.isoformat(), end_utc.isoformat())
            for tenant_id in tenant_ids:
                await self._sync_tenant(tenant_id, start_utc=start_utc, end_utc=end_utc, date_column=date_column)

    async def reprocess_date_range(
        self,
        start_date: str,
        end_date: str,
        tenant_id: str = "t-platform-001",
        date_column: DateColumnFilter = "created_at",
    ) -> int:
        """Reprocessa vendas Saipos num intervalo de datas inclusivo (meia-noite UTC)."""
        start_d = date.fromisoformat(start_date.strip())
        end_d = date.fromisoformat(end_date.strip())
        start_utc = datetime.combine(start_d, time.min, tzinfo=UTC)
        end_utc = datetime.combine(end_d + timedelta(days=1), time.min, tzinfo=UTC)
        async with self._sync_lock:
            logger.info(
                "Saipos reprocessamento tenant=%s %s [%s .. %s]",
                tenant_id,
                date_column,
                start_utc.isoformat(),
                end_utc.isoformat(),
            )
            return await self._sync_tenant(
                tenant_id,
                start_utc=start_utc,
                end_utc=end_utc,
                date_column=date_column,
            )

    async def _sync_tenant_chunked(
        self,
        tenant_id: str,
        *,
        start_utc: datetime,
        end_utc: datetime,
        date_column: DateColumnFilter,
    ) -> int:
        """
        NOVO: Sincroniza um tenant dividindo em chunks de N dias para evitar timeout.
        Retorna total de pedidos processados.
        """
        total_processed = 0
        current_start = start_utc
        chunk_number = 1
        
        while current_start < end_utc:
            current_end = min(current_start + timedelta(days=_CHUNK_DAYS), end_utc)
            
            logger.info(
                "Saipos chunk %s tenant=%s [%s .. %s]",
                chunk_number,
                tenant_id,
                current_start.isoformat(),
                current_end.isoformat(),
            )
            
            processed = await self._sync_tenant(
                tenant_id,
                start_utc=current_start,
                end_utc=current_end,
                date_column=date_column,
            )
            total_processed += processed
            
            current_start = current_end
            chunk_number += 1
            
            # Pequeno delay entre chunks para não sobrecarregar a API
            await asyncio.sleep(0.5)
        
        logger.info(
            "Saipos chunking concluido tenant=%s total_processados=%s chunks=%s",
            tenant_id,
            total_processed,
            chunk_number - 1,
        )
        return total_processed
    
    async def _sync_tenant(
        self,
        tenant_id: str,
        *,
        start_utc: datetime,
        end_utc: datetime,
        date_column: DateColumnFilter,
    ) -> int:
        """Sincroniza um tenant (client já faz paginação interna). Retorna pedidos gravados; propaga erro."""
        processed = 0
        try:
            token = await self._resolve_token(tenant_id)
            
            logger.info(
                "Saipos iniciando sync tenant=%s column=%s [%s .. %s]",
                tenant_id,
                date_column,
                start_utc.isoformat(),
                end_utc.isoformat(),
            )
            
            # Client já faz paginação automática internamente!
            sales, items_raw = await self.client.get_all_sales_with_items(
                token=token,
                date_column=date_column,
                start=start_utc,
                end=end_utc,
                page_limit=_PAGE_LIMIT,
            )
            
            logger.info(
                "Saipos recebido tenant=%s sales=%s items=%s",
                tenant_id,
                len(sales),
                len(items_raw),
            )
            
            items = flatten_saipos_sales_items_rows(items_raw)
            for sale in sales:
                channel = identify_channel(sale)
                if channel is None:
                    continue
                ext = generate_external_id(sale, channel)
                src = order_source_for_channel(channel)
                gross = extract_gross_value(sale)
                net = extract_net_value(sale)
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
                        net_value=net,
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
            return processed
        except Exception as exc:
            await self._record_sync_log(
                tenant_id=tenant_id,
                status=self._status_from_exception(exc),
                error_message=str(exc),
                orders_processed=processed,
            )
            await self._mark_connector_error(tenant_id=tenant_id, error_message=str(exc))
            logger.exception("Falha no polling Saipos tenant=%s", tenant_id)
            raise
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