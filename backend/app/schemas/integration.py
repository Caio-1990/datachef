from datetime import datetime

from pydantic import BaseModel, Field

from app.models.integration_enums import IntegrationCredentialType, TenantConnectorStatus


class ConnectorListItemResponse(BaseModel):
    id: str
    name: str
    slug: str
    description: str | None
    is_active: bool
    tenant_status: TenantConnectorStatus
    activated_at: datetime | None
    last_sync_at: datetime | None
    last_error_at: datetime | None
    last_error_message: str | None


class ConnectorListResponse(BaseModel):
    connectors: list[ConnectorListItemResponse]


class CredentialInput(BaseModel):
    credential_type: IntegrationCredentialType
    label: str = Field(min_length=1, max_length=120)
    value: str = Field(min_length=1)


class CredentialsUpsertRequest(BaseModel):
    credentials: list[CredentialInput] = Field(min_length=1)


class CredentialMaskedResponse(BaseModel):
    id: str
    credential_type: IntegrationCredentialType
    label: str
    masked_value: str
    updated_at: datetime


class CredentialsUpsertResponse(BaseModel):
    connector_slug: str
    credentials: list[CredentialMaskedResponse]


class IntegrationTestResponse(BaseModel):
    connector_slug: str
    success: bool
    status: TenantConnectorStatus
    tested_at: datetime
    message: str


class IntegrationHealthItemResponse(BaseModel):
    connector_slug: str
    connector_name: str
    status: TenantConnectorStatus
    last_sync_at: datetime | None
    last_error_at: datetime | None
    last_error_message: str | None
    orders_last_24h: int


class IntegrationHealthResponse(BaseModel):
    integrations: list[IntegrationHealthItemResponse]


class SaiposSyncResponse(BaseModel):
    success: bool
    message: str
    orders_processed: int = 0
