import base64
import hashlib
from datetime import UTC, datetime, timedelta
from typing import Any

from cryptography.fernet import Fernet
from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.settings import get_settings
from app.integrations.accon.client import AcconClient
from app.integrations.accon.constants import ACCON_LABEL_CLIENT_ID, ACCON_LABEL_CLIENT_SECRET, ACCON_LABEL_MERCHANT_ID
from app.integrations.food_delivery.client import FoodDeliveryApiError, FoodDeliveryClient
from app.integrations.food_delivery.constants import FOODY_LABEL_TOKEN
from app.integrations.saipos.client import SaiposApiError, SaiposClient
from app.integrations.saipos.constants import SAIPOS_LABEL_JWT, normalize_saipos_jwt
from app.integrations.goomer.client import GoomerClient
from app.integrations.goomer.constants import (
    GOOMER_LABEL_CLIENT_ID,
    GOOMER_LABEL_CLIENT_SECRET,
    GOOMER_LABEL_MERCHANT_ID,
)
from app.integrations.ifood_client import IfoodApiError, IfoodClient
from app.integrations.open_delivery.base_client import ClientCredentialsOpenDeliverySession, OpenDeliveryApiError
from app.models.integration_credential import IntegrationCredentialORM
from app.models.integration_enums import ConnectorSlug, IntegrationCredentialType, TenantConnectorStatus
from app.models.order_enums import OrderSource
from app.repositories.integration_repository import IntegrationRepository
from app.repositories.integration_sync_log_repository import IntegrationSyncLogRepository


class IntegrationService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = IntegrationRepository(session)
        self.settings = get_settings()
        self.fernet = Fernet(self._resolve_fernet_key())

    def _resolve_fernet_key(self) -> bytes:
        configured = self.settings.integration_credentials_fernet_key
        if configured:
            return configured.encode("utf-8")
        key_bytes = hashlib.sha256(self.settings.jwt_secret_key.encode("utf-8")).digest()
        return base64.urlsafe_b64encode(key_bytes)

    def _encrypt(self, value: str) -> str:
        return self.fernet.encrypt(value.encode("utf-8")).decode("utf-8")

    def _decrypt(self, encrypted_value: str) -> str:
        return self.fernet.decrypt(encrypted_value.encode("utf-8")).decode("utf-8")

    @staticmethod
    def _mask(value: str) -> str:
        tail = value[-4:] if len(value) > 4 else value
        return f"****{tail}"

    async def list_connectors(self, *, tenant_id: str) -> list[dict[str, Any]]:
        connectors = await self.repository.list_active_connectors()
        await self.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=connectors)
        rows = await self.repository.list_connectors_with_state(tenant_id=tenant_id)
        payload: list[dict[str, Any]] = []
        for row in rows:
            tenant_state = row.tenant_connector
            payload.append(
                {
                    "id": row.connector.id,
                    "name": row.connector.name,
                    "slug": row.connector.slug,
                    "description": row.connector.description,
                    "is_active": row.connector.is_active,
                    "tenant_status": tenant_state.status.value if tenant_state else TenantConnectorStatus.PENDING.value,
                    "activated_at": tenant_state.activated_at if tenant_state else None,
                    "last_sync_at": tenant_state.last_sync_at if tenant_state else None,
                    "last_error_at": tenant_state.last_error_at if tenant_state else None,
                    "last_error_message": tenant_state.last_error_message if tenant_state else None,
                }
            )
        return payload

    async def upsert_credentials(
        self,
        *,
        tenant_id: str,
        connector_slug: str,
        credentials: list[dict[str, str]],
    ) -> dict[str, Any]:
        connector = await self.repository.get_connector_by_slug(connector_slug)
        if connector is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conector nao encontrado.")

        await self.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=[connector])
        for credential in credentials:
            raw_type = credential["credential_type"]
            credential_type = IntegrationCredentialType(raw_type)
            raw_val = credential["value"]
            if connector.slug == ConnectorSlug.SAIPOS.value and (
                credential.get("label") == SAIPOS_LABEL_JWT or credential_type == IntegrationCredentialType.API_KEY
            ):
                raw_val = normalize_saipos_jwt(raw_val)
            encrypted_value = self._encrypt(raw_val)
            await self.repository.upsert_credential(
                tenant_id=tenant_id,
                connector_id=connector.id,
                credential_type=credential_type,
                encrypted_value=encrypted_value,
                label=credential["label"],
            )

        await self.session.commit()
        saved = await self.repository.list_credentials_for_connector(tenant_id=tenant_id, connector_id=connector.id)
        return {
            "connector_slug": connector.slug,
            "credentials": [self._serialize_credential(row) for row in saved],
        }

    def _serialize_credential(self, row: IntegrationCredentialORM) -> dict[str, Any]:
        decrypted = self._decrypt(row.encrypted_value)
        return {
            "id": row.id,
            "credential_type": row.credential_type.value,
            "label": row.label,
            "masked_value": self._mask(decrypted),
            "updated_at": row.updated_at,
        }

    async def test_connection(self, *, tenant_id: str, connector_slug: str) -> dict[str, Any]:
        connector = await self.repository.get_connector_by_slug(connector_slug)
        if connector is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conector nao encontrado.")

        await self.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=[connector])
        tenant_connector = await self.repository.get_tenant_connector(tenant_id=tenant_id, connector_id=connector.id)
        if tenant_connector is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Conector do tenant nao encontrado.")

        credentials = await self.repository.list_credentials_for_connector(tenant_id=tenant_id, connector_id=connector.id)
        if not credentials:
            await self.repository.set_tenant_connector_status(
                tenant_connector=tenant_connector,
                status=TenantConnectorStatus.DISCONNECTED,
                error_message="Credenciais nao configuradas.",
            )
            await self.session.commit()
            raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Credenciais nao configuradas.")

        try:
            if connector.slug == ConnectorSlug.IFOOD.value:
                await self._test_ifood_credentials(credentials=credentials)
            elif connector.slug == ConnectorSlug.ACCON.value:
                await self._test_accon_credentials(credentials=credentials)
            elif connector.slug == ConnectorSlug.GOOMER.value:
                await self._test_goomer_credentials(credentials=credentials)
            elif connector.slug == ConnectorSlug.FOOD_DELIVERY.value:
                await self._test_food_delivery_credentials(credentials=credentials)
            elif connector.slug == ConnectorSlug.SAIPOS.value:
                await self._test_saipos_credentials(credentials=credentials)
            await self.repository.set_tenant_connector_status(
                tenant_connector=tenant_connector,
                status=TenantConnectorStatus.ACTIVE,
                error_message=None,
            )
            await self.session.commit()
            return {
                "connector_slug": connector.slug,
                "success": True,
                "status": TenantConnectorStatus.ACTIVE.value,
                "tested_at": datetime.now(UTC),
                "message": "Conexao validada com sucesso.",
            }
        except (IfoodApiError, OpenDeliveryApiError, FoodDeliveryApiError, SaiposApiError) as exc:
            if isinstance(exc, SaiposApiError) and exc.status_code == 429:
                connector_status = TenantConnectorStatus.RATE_LIMIT_ERROR
            else:
                connector_status = TenantConnectorStatus.AUTH_ERROR
            await self.repository.set_tenant_connector_status(
                tenant_connector=tenant_connector,
                status=connector_status,
                error_message=str(exc),
            )
            await self.session.commit()
            return {
                "connector_slug": connector.slug,
                "success": False,
                "status": connector_status.value,
                "tested_at": datetime.now(UTC),
                "message": f"Falha na validacao da conexao: {exc}",
            }

    async def _test_ifood_credentials(self, *, credentials: list[IntegrationCredentialORM]) -> None:
        by_type = {credential.credential_type.value: self._decrypt(credential.encrypted_value) for credential in credentials}
        client_id = by_type.get(IntegrationCredentialType.API_KEY.value)
        client_secret = by_type.get(IntegrationCredentialType.OAUTH2.value)
        refresh_token = by_type.get(IntegrationCredentialType.WEBHOOK_SECRET.value)
        if not client_id or not client_secret or not refresh_token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="iFood exige credential types: api_key, oauth2 e webhook_secret.",
            )
        client = IfoodClient(
            oauth_token_url=self.settings.ifood_oauth_token_url,
            events_url=self.settings.ifood_events_url,
        )
        await client.refresh_access_token(
            client_id=client_id,
            client_secret=client_secret,
            refresh_token=refresh_token,
        )

    async def _test_accon_credentials(self, *, credentials: list[IntegrationCredentialORM]) -> None:
        by_label = {credential.label: self._decrypt(credential.encrypted_value) for credential in credentials}
        client_id = by_label.get(ACCON_LABEL_CLIENT_ID)
        client_secret = by_label.get(ACCON_LABEL_CLIENT_SECRET)
        merchant_id = by_label.get(ACCON_LABEL_MERCHANT_ID)
        if not client_id or not client_secret or not merchant_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Accon exige credenciais: Accon Client ID, Accon Client Secret e Accon Merchant ID.",
            )
        if not self.settings.acco_api_base_url:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="ACCO_API_BASE_URL nao configurada no servidor.",
            )
        client = AcconClient(
            base_url=self.settings.acco_api_base_url,
            timeout_seconds=self.settings.acco_request_timeout_seconds,
            oauth_token_path=self.settings.acco_oauth_token_path,
            events_polling_path=self.settings.acco_events_polling_path,
            events_ack_path=self.settings.acco_events_ack_path,
            order_detail_path_template=self.settings.acco_order_detail_path_template,
        )
        session_od = ClientCredentialsOpenDeliverySession(
            client,
            client_id=client_id,
            client_secret=client_secret,
            merchant_id=merchant_id,
        )
        await session_od.poll_events()

    async def _test_food_delivery_credentials(self, *, credentials: list[IntegrationCredentialORM]) -> None:
        token = self._resolve_food_delivery_token(credentials=credentials)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Food Delivery exige credencial do tipo api_key (Foody Token).",
            )
        client = FoodDeliveryClient(
            base_url=self.settings.food_delivery_api_base_url,
            timeout_seconds=self.settings.food_delivery_request_timeout_seconds,
        )
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(hours=1)
        await client.get_orders(token=token, start_date=start_date, end_date=end_date)

    def _resolve_food_delivery_token(self, *, credentials: list[IntegrationCredentialORM]) -> str | None:
        by_label = {credential.label: self._decrypt(credential.encrypted_value) for credential in credentials}
        token = by_label.get(FOODY_LABEL_TOKEN)
        if token:
            return token
        for credential in credentials:
            if credential.credential_type == IntegrationCredentialType.API_KEY:
                value = self._decrypt(credential.encrypted_value)
                if value:
                    return value
        return None

    def _resolve_saipos_token(self, *, credentials: list[IntegrationCredentialORM]) -> str | None:
        by_label = {credential.label: self._decrypt(credential.encrypted_value) for credential in credentials}
        token = by_label.get(SAIPOS_LABEL_JWT)
        if token:
            return normalize_saipos_jwt(token)
        for credential in credentials:
            if credential.credential_type == IntegrationCredentialType.API_KEY:
                value = self._decrypt(credential.encrypted_value)
                if value:
                    return normalize_saipos_jwt(value)
        return None

    async def _test_saipos_credentials(self, *, credentials: list[IntegrationCredentialORM]) -> None:
        token = self._resolve_saipos_token(credentials=credentials)
        if not token:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Saipos exige credencial do tipo api_key (label Saipos JWT).",
            )
        client = SaiposClient(
            base_url=self.settings.saipos_api_base_url,
            timeout_seconds=self.settings.saipos_request_timeout_seconds,
        )
        end_date = datetime.now(UTC)
        start_date = end_date - timedelta(hours=1)
        await client.get_sales(
            token=token,
            date_column="updated_at",
            start=start_date,
            end=end_date,
            limit=1,
            offset=0,
        )

    async def _test_goomer_credentials(self, *, credentials: list[IntegrationCredentialORM]) -> None:
        by_label = {credential.label: self._decrypt(credential.encrypted_value) for credential in credentials}
        client_id = by_label.get(GOOMER_LABEL_CLIENT_ID)
        client_secret = by_label.get(GOOMER_LABEL_CLIENT_SECRET)
        merchant_id = by_label.get(GOOMER_LABEL_MERCHANT_ID)
        if not client_id or not client_secret or not merchant_id:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="Goomer exige credenciais: Goomer Client ID, Goomer Client Secret e Goomer Merchant ID.",
            )
        if not (self.settings.goomer_api_base_url or "").strip():
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail="GOOMER_API_BASE_URL nao configurada no servidor.",
            )
        client = GoomerClient(
            base_url=self.settings.goomer_api_base_url,
            timeout_seconds=self.settings.goomer_request_timeout_seconds,
            oauth_token_path=self.settings.goomer_oauth_token_path,
            events_polling_path=self.settings.goomer_events_polling_path,
            events_ack_path=self.settings.goomer_events_ack_path,
            order_detail_path_template=self.settings.goomer_order_detail_path_template,
        )
        session_od = ClientCredentialsOpenDeliverySession(
            client,
            client_id=client_id,
            client_secret=client_secret,
            merchant_id=merchant_id,
        )
        await session_od.poll_events()

    async def get_health(self, *, tenant_id: str) -> list[dict[str, Any]]:
        connectors = await self.repository.list_active_connectors()
        await self.repository.ensure_tenant_connector_records(tenant_id=tenant_id, connectors=connectors)
        rows = await self.repository.list_connectors_with_state(tenant_id=tenant_id)
        orders_last_24h_by_source = await self.repository.get_orders_count_last_24h_by_source(tenant_id=tenant_id)

        sync_repo = IntegrationSyncLogRepository(self.session)
        since_24h = datetime.now(UTC) - timedelta(hours=24)
        saipos_sync_volume = await sync_repo.sum_orders_processed_since(
            tenant_id=tenant_id,
            source=OrderSource.SAIPOS,
            since=since_24h,
        )

        def orders_24h_for_slug(slug: str) -> int:
            # Pedidos em `orders.source` usam OrderSource (ex.: accon), nao o slug do conector (acco).
            if slug == ConnectorSlug.ACCON.value:
                return int(orders_last_24h_by_source.get("accon", 0)) + int(orders_last_24h_by_source.get("acco", 0))
            if slug == ConnectorSlug.SAIPOS.value:
                legacy_saipos = int(orders_last_24h_by_source.get("saipos", 0))
                outros = int(orders_last_24h_by_source.get("outros", 0))
                return max(legacy_saipos, outros, int(saipos_sync_volume))
            return int(orders_last_24h_by_source.get(slug, 0))

        payload: list[dict[str, Any]] = []
        for row in rows:
            state = row.tenant_connector
            if state is None:
                continue
            payload.append(
                {
                    "connector_slug": row.connector.slug,
                    "connector_name": row.connector.name,
                    "status": state.status.value,
                    "last_sync_at": state.last_sync_at,
                    "last_error_at": state.last_error_at,
                    "last_error_message": state.last_error_message,
                    "orders_last_24h": orders_24h_for_slug(str(row.connector.slug)),
                }
            )
        return payload
