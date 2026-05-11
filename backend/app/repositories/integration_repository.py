import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta

from sqlalchemy import Select, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.connector import ConnectorORM
from app.models.integration_credential import IntegrationCredentialORM
from app.models.integration_enums import ConnectorSlug, IntegrationCredentialType, TenantConnectorStatus
from app.models.order import OrderORM
from app.models.tenant_connector import TenantConnectorORM


@dataclass
class ConnectorWithTenantState:
    connector: ConnectorORM
    tenant_connector: TenantConnectorORM | None


class IntegrationRepository:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session

    async def list_active_connectors(self) -> list[ConnectorORM]:
        result = await self.session.execute(select(ConnectorORM).where(ConnectorORM.is_active.is_(True)).order_by(ConnectorORM.name))
        return list(result.scalars().all())

    async def get_connector_by_slug(self, slug: str) -> ConnectorORM | None:
        result = await self.session.execute(
            select(ConnectorORM).where(ConnectorORM.slug == slug).where(ConnectorORM.is_active.is_(True))
        )
        return result.scalar_one_or_none()

    async def ensure_tenant_connector_records(self, *, tenant_id: str, connectors: list[ConnectorORM]) -> None:
        if not connectors:
            return
        connector_ids = [connector.id for connector in connectors]
        existing_rows = await self.session.execute(
            select(TenantConnectorORM.connector_id)
            .where(TenantConnectorORM.tenant_id == tenant_id)
            .where(TenantConnectorORM.connector_id.in_(connector_ids))
        )
        existing_connector_ids = set(existing_rows.scalars().all())
        missing = [connector for connector in connectors if connector.id not in existing_connector_ids]
        for connector in missing:
            self.session.add(
                TenantConnectorORM(
                    id=str(uuid.uuid4()),
                    tenant_id=tenant_id,
                    connector_id=connector.id,
                    status=TenantConnectorStatus.PENDING,
                )
            )
        if missing:
            await self.session.flush()

    async def list_connectors_with_state(self, *, tenant_id: str) -> list[ConnectorWithTenantState]:
        stmt: Select = (
            select(ConnectorORM, TenantConnectorORM)
            .outerjoin(
                TenantConnectorORM,
                (TenantConnectorORM.connector_id == ConnectorORM.id) & (TenantConnectorORM.tenant_id == tenant_id),
            )
            .where(ConnectorORM.is_active.is_(True))
            .order_by(ConnectorORM.name)
        )
        result = await self.session.execute(stmt)
        return [ConnectorWithTenantState(connector=row[0], tenant_connector=row[1]) for row in result.all()]

    async def get_tenant_connector(self, *, tenant_id: str, connector_id: str) -> TenantConnectorORM | None:
        result = await self.session.execute(
            select(TenantConnectorORM)
            .where(TenantConnectorORM.tenant_id == tenant_id)
            .where(TenantConnectorORM.connector_id == connector_id)
        )
        return result.scalar_one_or_none()

    async def upsert_credential(
        self,
        *,
        tenant_id: str,
        connector_id: str,
        credential_type: IntegrationCredentialType,
        encrypted_value: str,
        label: str,
    ) -> IntegrationCredentialORM:
        result = await self.session.execute(
            select(IntegrationCredentialORM)
            .where(IntegrationCredentialORM.tenant_id == tenant_id)
            .where(IntegrationCredentialORM.connector_id == connector_id)
            .where(IntegrationCredentialORM.label == label)
        )
        row = result.scalar_one_or_none()
        if row is None:
            row = IntegrationCredentialORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant_id,
                connector_id=connector_id,
                credential_type=credential_type,
                encrypted_value=encrypted_value,
                label=label,
            )
            self.session.add(row)
        else:
            row.credential_type = credential_type
            row.encrypted_value = encrypted_value
            row.label = label
            row.updated_at = datetime.now(UTC)
        await self.session.flush()
        await self.session.refresh(row)
        return row

    async def list_credentials_for_connector(self, *, tenant_id: str, connector_id: str) -> list[IntegrationCredentialORM]:
        result = await self.session.execute(
            select(IntegrationCredentialORM)
            .where(IntegrationCredentialORM.tenant_id == tenant_id)
            .where(IntegrationCredentialORM.connector_id == connector_id)
            .order_by(IntegrationCredentialORM.created_at)
        )
        return list(result.scalars().all())

    async def list_tenant_ids_for_connector_slug(self, *, connector_slug: str) -> list[str]:
        stmt = (
            select(IntegrationCredentialORM.tenant_id)
            .join(ConnectorORM, ConnectorORM.id == IntegrationCredentialORM.connector_id)
            .where(ConnectorORM.slug == connector_slug)
            .where(ConnectorORM.is_active.is_(True))
            .distinct()
        )
        rows = (await self.session.execute(stmt)).all()
        return [str(row[0]) for row in rows if row[0] is not None]

    async def set_tenant_connector_status(
        self,
        *,
        tenant_connector: TenantConnectorORM,
        status: TenantConnectorStatus,
        error_message: str | None,
    ) -> None:
        now = datetime.now(UTC)
        tenant_connector.status = status
        if status == TenantConnectorStatus.ACTIVE:
            tenant_connector.activated_at = tenant_connector.activated_at or now
            tenant_connector.last_sync_at = now
            tenant_connector.last_error_at = None
            tenant_connector.last_error_message = None
        else:
            tenant_connector.last_error_at = now
            tenant_connector.last_error_message = error_message
        await self.session.flush()

    async def get_orders_count_last_24h_by_source(self, *, tenant_id: str) -> dict[str, int]:
        threshold = datetime.now(UTC) - timedelta(hours=24)
        result = await self.session.execute(
            select(OrderORM.source, func.count(OrderORM.id))
            .where(OrderORM.tenant_id == tenant_id)
            .where(OrderORM.created_at >= threshold)
            .group_by(OrderORM.source)
        )
        counts: dict[str, int] = {}
        for source, count in result.all():
            if isinstance(source, ConnectorSlug):
                counts[source.value] = count
            else:
                counts[str(source)] = count
        return counts
