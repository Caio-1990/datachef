from enum import StrEnum


class ConnectorSlug(StrEnum):
    IFOOD = "ifood"
    GOOMER = "goomer"
    FOOD_DELIVERY = "food_delivery"
    ACCON = "acco"
    SAIPOS = "saipos"


class TenantConnectorStatus(StrEnum):
    ACTIVE = "active"
    PENDING = "pending"
    AUTH_ERROR = "auth_error"
    RATE_LIMIT_ERROR = "rate_limit_error"
    DISCONNECTED = "disconnected"


class IntegrationCredentialType(StrEnum):
    API_KEY = "api_key"
    OAUTH2 = "oauth2"
    WEBHOOK_SECRET = "webhook_secret"
