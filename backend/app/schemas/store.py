"""Schemas Pydantic — domínio stores (Story 1.3)."""

from __future__ import annotations

from datetime import datetime
from typing import Any

from pydantic import BaseModel, Field, field_validator

from app.models.store import DEFAULT_STORE_TIMEZONE
from app.models.store_enums import StoreExternalProvider

_FORBIDDEN_METADATA_KEYS = frozenset(
    {
        "token",
        "access_token",
        "refresh_token",
        "api_key",
        "api_secret",
        "password",
        "secret",
        "credential",
    }
)


def assert_metadata_safe(metadata: dict[str, Any] | None) -> dict[str, Any] | None:
    """Rejeita chaves conhecidas de segredo (validação de aplicação, não criptográfica)."""
    if metadata is None:
        return None
    lowered = {str(k).strip().lower() for k in metadata}
    blocked = lowered & _FORBIDDEN_METADATA_KEYS
    if blocked:
        raise ValueError(
            "metadata nao pode conter chaves sensiveis: " + ", ".join(sorted(blocked))
        )
    return metadata


class StoreCreateRequest(BaseModel):
    name: str = Field(min_length=1, max_length=150)
    slug: str | None = Field(default=None, max_length=120)
    legal_name: str | None = Field(default=None, max_length=200)
    document_number: str | None = Field(default=None, max_length=32)
    timezone: str | None = Field(default=None, max_length=64)
    is_active: bool = True

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name nao pode ser vazio")
        return cleaned

    @field_validator("slug")
    @classmethod
    def slug_optional_trim(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("timezone")
    @classmethod
    def timezone_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("timezone nao pode ser vazio")
        return cleaned


class StoreUpdateRequest(BaseModel):
    name: str | None = Field(default=None, min_length=1, max_length=150)
    slug: str | None = Field(default=None, max_length=120)
    legal_name: str | None = Field(default=None, max_length=200)
    document_number: str | None = Field(default=None, max_length=32)
    timezone: str | None = Field(default=None, max_length=64)

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("name nao pode ser vazio")
        return cleaned

    @field_validator("slug")
    @classmethod
    def slug_optional_trim(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("slug nao pode ser vazio")
        return cleaned

    @field_validator("timezone")
    @classmethod
    def timezone_optional(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("timezone nao pode ser vazio")
        return cleaned


class StoreResponse(BaseModel):
    id: str
    tenant_id: str
    name: str
    slug: str
    legal_name: str | None
    document_number: str | None
    is_active: bool
    timezone: str = DEFAULT_STORE_TIMEZONE
    created_at: datetime
    updated_at: datetime


class StoreListItem(BaseModel):
    id: str
    name: str
    slug: str
    is_active: bool
    timezone: str


class StoreListResponse(BaseModel):
    stores: list[StoreListItem]


class StoreExternalIdentifierCreateRequest(BaseModel):
    provider: StoreExternalProvider
    external_id: str = Field(min_length=1, max_length=120)
    external_name: str | None = Field(default=None, max_length=200)
    is_active: bool = True
    metadata: dict[str, Any] | None = None

    @field_validator("external_id")
    @classmethod
    def external_id_not_blank(cls, value: str) -> str:
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("external_id nao pode ser vazio")
        return cleaned

    @field_validator("external_name")
    @classmethod
    def external_name_trim(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("metadata")
    @classmethod
    def metadata_no_secrets(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        try:
            return assert_metadata_safe(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc


class StoreExternalIdentifierUpdateRequest(BaseModel):
    provider: StoreExternalProvider | None = None
    external_id: str | None = Field(default=None, min_length=1, max_length=120)
    external_name: str | None = Field(default=None, max_length=200)
    metadata: dict[str, Any] | None = None

    @field_validator("external_id")
    @classmethod
    def external_id_not_blank(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        if not cleaned:
            raise ValueError("external_id nao pode ser vazio")
        return cleaned

    @field_validator("external_name")
    @classmethod
    def external_name_trim(cls, value: str | None) -> str | None:
        if value is None:
            return None
        cleaned = value.strip()
        return cleaned or None

    @field_validator("metadata")
    @classmethod
    def metadata_no_secrets(cls, value: dict[str, Any] | None) -> dict[str, Any] | None:
        try:
            return assert_metadata_safe(value)
        except ValueError as exc:
            raise ValueError(str(exc)) from exc


class StoreExternalIdentifierResponse(BaseModel):
    id: str
    tenant_id: str
    store_id: str
    provider: str
    external_id: str
    external_name: str | None
    is_active: bool
    metadata: dict[str, Any] | None = None
    created_at: datetime
    updated_at: datetime


class StoreExternalIdentifierListResponse(BaseModel):
    identifiers: list[StoreExternalIdentifierResponse]
