"""Regras de negócio — stores e identificadores externos (Story 1.3)."""

from __future__ import annotations

import re
import unicodedata
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.store import DEFAULT_STORE_TIMEZONE, StoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.store_external_identifier import (
    StoreExternalIdentifierORM,
    TenantStoreMismatchError,
)
from app.models.user import User, UserRole
from app.repositories.store_repository import StoreRepository
from app.schemas.store import (
    StoreCreateRequest,
    StoreExternalIdentifierCreateRequest,
    StoreExternalIdentifierUpdateRequest,
    StoreUpdateRequest,
    assert_metadata_safe,
)

_SLUG_SAFE_RE = re.compile(r"[^a-z0-9-]+")
_SLUG_DASH_RE = re.compile(r"-{2,}")


def normalize_store_slug(raw: str) -> str:
    """lowercase, trim, remove acentos, só [a-z0-9-]."""
    text = raw.strip().lower()
    nfd = unicodedata.normalize("NFD", text)
    without_accents = "".join(ch for ch in nfd if unicodedata.category(ch) != "Mn")
    spaced = re.sub(r"[\s_]+", "-", without_accents)
    cleaned = _SLUG_SAFE_RE.sub("", spaced)
    cleaned = _SLUG_DASH_RE.sub("-", cleaned).strip("-")
    return cleaned


def _store_dict(store: StoreORM) -> dict[str, Any]:
    return {
        "id": store.id,
        "tenant_id": store.tenant_id,
        "name": store.name,
        "slug": store.slug,
        "legal_name": store.legal_name,
        "document_number": store.document_number,
        "is_active": store.is_active,
        "timezone": store.timezone,
        "created_at": store.created_at,
        "updated_at": store.updated_at,
    }


def _store_list_item(store: StoreORM) -> dict[str, Any]:
    return {
        "id": store.id,
        "name": store.name,
        "slug": store.slug,
        "is_active": store.is_active,
        "timezone": store.timezone,
    }


def _identifier_dict(row: StoreExternalIdentifierORM) -> dict[str, Any]:
    return {
        "id": row.id,
        "tenant_id": row.tenant_id,
        "store_id": row.store_id,
        "provider": row.provider,
        "external_id": row.external_id,
        "external_name": row.external_name,
        "is_active": row.is_active,
        "metadata": row.extra_metadata,
        "created_at": row.created_at,
        "updated_at": row.updated_at,
    }


class StoreService:
    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repository = StoreRepository(session)

    def _resolve_tenant_id(self, actor: User, tenant_id: str | None = None) -> str:
        """Isolamento: tenant do JWT. Dev global usa o próprio tenant_id (padrão existente)."""
        if tenant_id is not None and actor.role == UserRole.DEV_ADMIN_GLOBAL:
            # Sem header/query de tenant no projeto; parâmetro interno apenas se passado pela rota.
            return tenant_id
        if tenant_id is not None and tenant_id != actor.tenant_id:
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Acesso negado ao tenant.",
            )
        return actor.tenant_id

    async def list_stores(
        self,
        actor: User,
        *,
        is_active: bool | None = None,
        tenant_id: str | None = None,
    ) -> list[dict[str, Any]]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        rows = await self.repository.list_by_tenant(tid, is_active=is_active)
        return [_store_list_item(r) for r in rows]

    async def get_store(
        self,
        actor: User,
        store_id: str,
        *,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")
        return _store_dict(store)

    async def create_store(
        self,
        actor: User,
        payload: StoreCreateRequest,
        *,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        slug_source = payload.slug if payload.slug else payload.name
        slug = normalize_store_slug(slug_source)
        if not slug:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="Slug invalido apos normalizacao.",
            )
        existing = await self.repository.get_by_slug_and_tenant(slug, tid)
        if existing is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Ja existe uma unidade com este slug neste cliente.",
            )
        timezone = payload.timezone or DEFAULT_STORE_TIMEZONE
        store = await self.repository.create(
            tenant_id=tid,
            name=payload.name,
            slug=slug,
            legal_name=payload.legal_name,
            document_number=payload.document_number,
            timezone=timezone,
            is_active=payload.is_active,
        )
        return _store_dict(store)

    async def update_store(
        self,
        actor: User,
        store_id: str,
        payload: StoreUpdateRequest,
        *,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")

        if payload.name is not None:
            store.name = payload.name
        if payload.legal_name is not None:
            store.legal_name = payload.legal_name
        if payload.document_number is not None:
            store.document_number = payload.document_number
        if payload.timezone is not None:
            store.timezone = payload.timezone
        if payload.slug is not None:
            slug = normalize_store_slug(payload.slug)
            if not slug:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail="Slug invalido apos normalizacao.",
                )
            conflict = await self.repository.get_by_slug_and_tenant(slug, tid)
            if conflict is not None and conflict.id != store.id:
                raise HTTPException(
                    status_code=status.HTTP_409_CONFLICT,
                    detail="Ja existe uma unidade com este slug neste cliente.",
                )
            store.slug = slug

        await self.repository.save(store)
        return _store_dict(store)

    async def set_store_active(
        self,
        actor: User,
        store_id: str,
        *,
        is_active: bool,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")
        store.is_active = is_active
        await self.repository.save(store)
        return _store_dict(store)

    async def list_identifiers(
        self,
        actor: User,
        store_id: str,
        *,
        is_active: bool | None = None,
        tenant_id: str | None = None,
    ) -> list[dict[str, Any]]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")
        rows = await self.repository.list_identifiers(
            tenant_id=tid,
            store_id=store_id,
            is_active=is_active,
        )
        return [_identifier_dict(r) for r in rows]

    async def create_identifier(
        self,
        actor: User,
        store_id: str,
        payload: StoreExternalIdentifierCreateRequest,
        *,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")

        try:
            StoreExternalIdentifierORM.ensure_tenant_matches_store(
                store_tenant_id=store.tenant_id,
                tenant_id=tid,
            )
        except TenantStoreMismatchError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        provider = (
            payload.provider.value
            if isinstance(payload.provider, StoreExternalProvider)
            else str(payload.provider)
        )
        conflict = await self.repository.find_identifier_conflict(
            tenant_id=tid,
            provider=provider,
            external_id=payload.external_id,
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este identificador externo ja esta vinculado a outra unidade deste cliente.",
            )

        try:
            metadata = assert_metadata_safe(payload.metadata)
        except ValueError as exc:
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail=str(exc),
            ) from exc

        row = await self.repository.create_identifier(
            tenant_id=tid,
            store_id=store.id,
            provider=provider,
            external_id=payload.external_id,
            external_name=payload.external_name,
            is_active=payload.is_active,
            metadata=metadata,
        )
        return _identifier_dict(row)

    async def update_identifier(
        self,
        actor: User,
        store_id: str,
        identifier_id: str,
        payload: StoreExternalIdentifierUpdateRequest,
        *,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")

        try:
            StoreExternalIdentifierORM.ensure_tenant_matches_store(
                store_tenant_id=store.tenant_id,
                tenant_id=tid,
            )
        except TenantStoreMismatchError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        row = await self.repository.get_identifier_by_id(
            tenant_id=tid,
            store_id=store_id,
            identifier_id=identifier_id,
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Identificador externo nao encontrado.",
            )

        provider = row.provider
        if payload.provider is not None:
            provider = (
                payload.provider.value
                if isinstance(payload.provider, StoreExternalProvider)
                else str(payload.provider)
            )
            row.provider = provider

        external_id = row.external_id
        if payload.external_id is not None:
            external_id = payload.external_id
            row.external_id = external_id

        if payload.external_name is not None:
            row.external_name = payload.external_name

        if "metadata" in payload.model_fields_set:
            try:
                row.extra_metadata = assert_metadata_safe(payload.metadata)
            except ValueError as exc:
                raise HTTPException(
                    status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                    detail=str(exc),
                ) from exc

        conflict = await self.repository.find_identifier_conflict(
            tenant_id=tid,
            provider=provider,
            external_id=external_id,
            exclude_id=row.id,
        )
        if conflict is not None:
            raise HTTPException(
                status_code=status.HTTP_409_CONFLICT,
                detail="Este identificador externo ja esta vinculado a outra unidade deste cliente.",
            )

        await self.repository.save_identifier(row)
        return _identifier_dict(row)

    async def set_identifier_active(
        self,
        actor: User,
        store_id: str,
        identifier_id: str,
        *,
        is_active: bool,
        tenant_id: str | None = None,
    ) -> dict[str, Any]:
        tid = self._resolve_tenant_id(actor, tenant_id)
        store = await self.repository.get_by_id_and_tenant(store_id, tid)
        if store is None:
            raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Store nao encontrada.")

        try:
            StoreExternalIdentifierORM.ensure_tenant_matches_store(
                store_tenant_id=store.tenant_id,
                tenant_id=tid,
            )
        except TenantStoreMismatchError as exc:
            raise HTTPException(
                status_code=status.HTTP_400_BAD_REQUEST,
                detail=str(exc),
            ) from exc

        row = await self.repository.get_identifier_by_id(
            tenant_id=tid,
            store_id=store_id,
            identifier_id=identifier_id,
        )
        if row is None:
            raise HTTPException(
                status_code=status.HTTP_404_NOT_FOUND,
                detail="Identificador externo nao encontrado.",
            )
        row.is_active = is_active
        await self.repository.save_identifier(row)
        return _identifier_dict(row)
