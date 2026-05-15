from functools import lru_cache
from typing import Any
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from pydantic import BaseModel, Field
from pydantic import field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class IfoodTenantConfig(BaseModel):
    tenant_id: str
    client_id: str
    client_secret: str
    refresh_token: str


# Parâmetros de query estilo libpq que o asyncpg não trata como o psycopg2;
# SSL opcional via database_ssl -> connect_args em session.py.
_ASYNCPG_INCOMPATIBLE_SSL_QUERY_KEYS = frozenset(
    {
        "sslmode",
        "ssl",
        "sslcert",
        "sslkey",
        "sslrootcert",
        "sslcrl",
        "sslfactory",
        "channel_binding",
    }
)


class Settings(BaseSettings):
    app_name: str = "DataChef API"
    app_env: str = "development"
    environment: str = "development"
    app_debug: bool = True
    api_prefix: str = "/api"
    allowed_origins: str = "http://localhost:5173,http://localhost:8080"
    database_url: str = "postgresql+asyncpg://datachef_dev:datachef_dev@localhost:5432/datachef_dev"
    database_ssl: bool = False

    jwt_secret_key: str = "9f3b7a6c1d2e4f5a8b0c7d9e1f2a3b4c6d8e0f1a2b3c4d5e"
    jwt_algorithm: str = "HS256"
    jwt_access_token_expire_minutes: int = 15
    jwt_refresh_token_expire_days: int = 7
    refresh_token_cookie_domain: str | None = Field(
        default=None,
        description="Domain opcional do cookie refresh (ex.: .flowbee.com.br) quando front e API nao compartilham o mesmo host.",
    )
    ifood_polling_enabled: bool = True
    ifood_polling_interval_seconds: int = 45
    ifood_polling_window_seconds: int = 60
    ifood_oauth_token_url: str = "https://merchant-api.ifood.com.br/authentication/v1.0/oauth/token"
    ifood_events_url: str = "https://merchant-api.ifood.com.br/order/v1.0/events:polling"
    ifood_max_retries: int = 3
    ifood_backoff_base_seconds: float = 1.0
    ifood_backoff_max_seconds: float = 30.0
    ifood_tenant_configs: list[IfoodTenantConfig] = Field(default_factory=list)
    integration_credentials_fernet_key: str | None = None

    acco_polling_enabled: bool = True
    acco_polling_interval_seconds: int = 60
    acco_api_base_url: str = ""
    acco_request_timeout_seconds: int = 20
    acco_oauth_token_path: str = "/oauth/token"
    acco_events_polling_path: str = "/v1/events:polling"
    acco_events_ack_path: str = "/v1/events/acknowledgment"
    acco_order_detail_path_template: str = "/v1/orders/{orderId}"

    goomer_polling_enabled: bool = True
    goomer_polling_interval_seconds: int = 60
    goomer_api_base_url: str = "https://partner-api.goomer.app/opendelivery"
    goomer_request_timeout_seconds: int = 20
    goomer_oauth_token_path: str = "/oauth/token"
    goomer_events_polling_path: str = "/events:polling"
    goomer_events_ack_path: str = "/events/acknowledgment"
    goomer_order_detail_path_template: str = "/orders/{orderId}"

    food_delivery_polling_enabled: bool = True
    food_delivery_polling_interval_seconds: int = 30
    food_delivery_api_base_url: str = "https://app.foodydelivery.com"
    food_delivery_request_timeout_seconds: int = 20

    saipos_polling_enabled: bool = Field(
        default=True,
        description="Habilita o scheduler de sincronizacao com a API Saipos",
    )
    saipos_api_base_url: str = Field(
        default="https://data.saipos.io/v1",
        description="Base URL da API Saipos",
    )
    saipos_request_timeout_seconds: int = Field(
        default=30,
        description="Timeout em segundos para requisicoes a API Saipos",
    )
    saipos_historical_days: int = Field(
        default=180,
        ge=15,
        le=365,
        description="Dias de historico a buscar na sincronizacao manual (API limita 15 dias por requisicao; aplicamos janelas encadeadas).",
    )

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )

    @field_validator("jwt_secret_key")
    @classmethod
    def validate_jwt_secret_key(cls, value: str) -> str:
        if len(value.encode("utf-8")) < 32:
            raise ValueError("JWT_SECRET_KEY deve ter no minimo 32 bytes.")
        return value

    @field_validator("ifood_tenant_configs", mode="before")
    @classmethod
    def validate_ifood_tenant_configs(cls, value: Any) -> Any:
        if value in (None, "", []):
            return []
        return value

    @property
    def async_database_url(self) -> str:
        url = self.database_url
        if url.startswith("postgres://"):
            url = url.replace("postgres://", "postgresql+asyncpg://", 1)
        elif url.startswith("postgresql://"):
            url = url.replace("postgresql://", "postgresql+asyncpg://", 1)
        parsed = urlparse(url)
        if not parsed.query:
            return url
        pairs = parse_qs(parsed.query, keep_blank_values=True)
        filtered = {
            key: values
            for key, values in pairs.items()
            if key.lower() not in _ASYNCPG_INCOMPATIBLE_SSL_QUERY_KEYS
        }
        new_query = urlencode(filtered, doseq=True)
        return urlunparse(parsed._replace(query=new_query))


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()
