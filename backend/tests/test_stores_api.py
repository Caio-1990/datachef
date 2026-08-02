"""Testes Story 1.3 — API/serviço de stores e identificadores externos."""

from __future__ import annotations

import uuid
from collections.abc import AsyncGenerator

import pytest
from fastapi import HTTPException
from pydantic import ValidationError
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.core.rbac import Permission, has_permission
from app.db.base import Base
from app.main import create_app
from app.models.store import DEFAULT_STORE_TIMEZONE, StoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.store_external_identifier import StoreExternalIdentifierORM
from app.models.tenant import TenantORM
from app.models.user import User, UserRole
from app.schemas.store import (
    StoreCreateRequest,
    StoreExternalIdentifierCreateRequest,
    StoreExternalIdentifierUpdateRequest,
    assert_metadata_safe,
)
from app.services.store_service import StoreService, normalize_store_slug


@pytest.fixture()
async def db_session() -> AsyncGenerator[AsyncSession, None]:
    engine = create_async_engine("sqlite+aiosqlite:///:memory:")
    async with engine.begin() as conn:
        await conn.run_sync(
            lambda sync_conn: Base.metadata.create_all(
                sync_conn,
                tables=[
                    TenantORM.__table__,
                    StoreORM.__table__,
                    StoreExternalIdentifierORM.__table__,
                ],
            )
        )
    factory = async_sessionmaker(bind=engine, class_=AsyncSession, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        await session.close()
        await engine.dispose()


async def _add_tenant(session: AsyncSession, *, slug: str) -> TenantORM:
    tenant = TenantORM(
        id=str(uuid.uuid4()),
        name=f"Tenant {slug}",
        slug=slug,
        is_active=True,
    )
    session.add(tenant)
    await session.commit()
    return tenant


def _actor(*, tenant_id: str, role: UserRole = UserRole.ADMIN_TENANT) -> User:
    return User(
        id=str(uuid.uuid4()),
        email=f"{role.value}@example.com",
        full_name="Tester",
        tenant_id=tenant_id,
        role=role,
        is_active=True,
    )


# --- Slug / metadata helpers ---


def test_normalize_store_slug_accents_and_spaces() -> None:
    assert normalize_store_slug("  Água Verde  ") == "agua-verde"
    assert normalize_store_slug("Loja_Centro!") == "loja-centro"


def test_metadata_blocks_secrets() -> None:
    with pytest.raises(ValueError, match="sensiveis"):
        assert_metadata_safe({"api_key": "x"})
    assert assert_metadata_safe({"region": "south"}) == {"region": "south"}


def test_invalid_provider_rejected_by_schema() -> None:
    with pytest.raises(ValidationError):
        StoreExternalIdentifierCreateRequest(provider="uber_eats", external_id="1")  # type: ignore[arg-type]


# --- Permissions ---


def test_permissions_matrix_roles() -> None:
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.STORE_WRITE)
    assert has_permission(UserRole.DEV_ADMIN_GLOBAL, Permission.STORE_MANAGE_EXTERNAL_IDENTIFIERS)
    assert has_permission(UserRole.ADMIN_TENANT, Permission.STORE_WRITE)
    assert has_permission(UserRole.DIRETORIA, Permission.STORE_READ)
    assert not has_permission(UserRole.DIRETORIA, Permission.STORE_WRITE)
    assert has_permission(UserRole.GERENCIA, Permission.STORE_READ)
    assert not has_permission(UserRole.GERENCIA, Permission.STORE_WRITE)
    assert not has_permission(UserRole.OPERACIONAL, Permission.STORE_READ)
    assert not has_permission(UserRole.OPERACIONAL, Permission.STORE_WRITE)


# --- Isolation ---


@pytest.mark.asyncio
async def test_tenant_a_lists_only_own_stores(db_session: AsyncSession) -> None:
    t_a = await _add_tenant(db_session, slug="ta")
    t_b = await _add_tenant(db_session, slug="tb")
    svc = StoreService(db_session)
    await svc.create_store(_actor(tenant_id=t_a.id), StoreCreateRequest(name="A1", slug="a1"))
    await svc.create_store(_actor(tenant_id=t_b.id), StoreCreateRequest(name="B1", slug="b1"))
    listed = await svc.list_stores(_actor(tenant_id=t_a.id))
    assert [s["slug"] for s in listed] == ["a1"]


@pytest.mark.asyncio
async def test_tenant_a_cannot_get_store_b(db_session: AsyncSession) -> None:
    t_a = await _add_tenant(db_session, slug="ta-get")
    t_b = await _add_tenant(db_session, slug="tb-get")
    svc = StoreService(db_session)
    store_b = await svc.create_store(
        _actor(tenant_id=t_b.id), StoreCreateRequest(name="B", slug="loja-b")
    )
    with pytest.raises(HTTPException) as exc:
        await svc.get_store(_actor(tenant_id=t_a.id), store_b["id"])
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_tenant_a_cannot_update_store_b(db_session: AsyncSession) -> None:
    from app.schemas.store import StoreUpdateRequest

    t_a = await _add_tenant(db_session, slug="ta-up")
    t_b = await _add_tenant(db_session, slug="tb-up")
    svc = StoreService(db_session)
    store_b = await svc.create_store(
        _actor(tenant_id=t_b.id), StoreCreateRequest(name="B", slug="loja-b")
    )
    with pytest.raises(HTTPException) as exc:
        await svc.update_store(
            _actor(tenant_id=t_a.id),
            store_b["id"],
            StoreUpdateRequest(name="Hack"),
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_tenant_a_cannot_create_identifier_on_store_b(db_session: AsyncSession) -> None:
    t_a = await _add_tenant(db_session, slug="ta-id")
    t_b = await _add_tenant(db_session, slug="tb-id")
    svc = StoreService(db_session)
    store_b = await svc.create_store(
        _actor(tenant_id=t_b.id), StoreCreateRequest(name="B", slug="loja-b")
    )
    with pytest.raises(HTTPException) as exc:
        await svc.create_identifier(
            _actor(tenant_id=t_a.id),
            store_b["id"],
            StoreExternalIdentifierCreateRequest(
                provider=StoreExternalProvider.IFOOD,
                external_id="999",
            ),
        )
    assert exc.value.status_code == 404


@pytest.mark.asyncio
async def test_ensure_tenant_matches_store_used_on_write(db_session: AsyncSession) -> None:
    """Store do tenant A + actor A: ok. Helper rejeita mismatch explícito."""
    t_a = await _add_tenant(db_session, slug="match-a")
    t_b = await _add_tenant(db_session, slug="match-b")
    with pytest.raises(Exception):
        StoreExternalIdentifierORM.ensure_tenant_matches_store(
            store_tenant_id=t_b.id,
            tenant_id=t_a.id,
        )


# --- Stores ---


@pytest.mark.asyncio
async def test_create_store_and_slug_from_name(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="create")
    svc = StoreService(db_session)
    store = await svc.create_store(
        _actor(tenant_id=tenant.id),
        StoreCreateRequest(name="Água Verde"),
    )
    assert store["slug"] == "agua-verde"
    assert store["timezone"] == DEFAULT_STORE_TIMEZONE
    assert store["is_active"] is True


@pytest.mark.asyncio
async def test_slug_conflict_same_tenant_409(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="slug-c")
    svc = StoreService(db_session)
    actor = _actor(tenant_id=tenant.id)
    await svc.create_store(actor, StoreCreateRequest(name="L1", slug="centro"))
    with pytest.raises(HTTPException) as exc:
        await svc.create_store(actor, StoreCreateRequest(name="L2", slug="centro"))
    assert exc.value.status_code == 409


@pytest.mark.asyncio
async def test_same_slug_different_tenants_ok(db_session: AsyncSession) -> None:
    t1 = await _add_tenant(db_session, slug="s1")
    t2 = await _add_tenant(db_session, slug="s2")
    svc = StoreService(db_session)
    a = await svc.create_store(_actor(tenant_id=t1.id), StoreCreateRequest(name="X", slug="matriz"))
    b = await svc.create_store(_actor(tenant_id=t2.id), StoreCreateRequest(name="Y", slug="matriz"))
    assert a["slug"] == b["slug"] == "matriz"
    assert a["tenant_id"] != b["tenant_id"]


@pytest.mark.asyncio
async def test_update_deactivate_reactivate_and_active_filter(db_session: AsyncSession) -> None:
    from app.schemas.store import StoreUpdateRequest

    tenant = await _add_tenant(db_session, slug="upd")
    svc = StoreService(db_session)
    actor = _actor(tenant_id=tenant.id)
    store = await svc.create_store(actor, StoreCreateRequest(name="Ativa", slug="ativa"))
    updated = await svc.update_store(
        actor, store["id"], StoreUpdateRequest(name="Ativa 2", timezone="America/Manaus")
    )
    assert updated["name"] == "Ativa 2"
    assert updated["timezone"] == "America/Manaus"

    deactivated = await svc.set_store_active(actor, store["id"], is_active=False)
    assert deactivated["is_active"] is False
    only_active = await svc.list_stores(actor, is_active=True)
    assert only_active == []
    only_inactive = await svc.list_stores(actor, is_active=False)
    assert len(only_inactive) == 1

    reactivated = await svc.set_store_active(actor, store["id"], is_active=True)
    assert reactivated["is_active"] is True


# --- Identifiers ---


@pytest.mark.asyncio
async def test_identifiers_providers_dual_ids_and_conflicts(db_session: AsyncSession) -> None:
    t1 = await _add_tenant(db_session, slug="id-t1")
    t2 = await _add_tenant(db_session, slug="id-t2")
    svc = StoreService(db_session)
    a1 = _actor(tenant_id=t1.id)
    a2 = _actor(tenant_id=t2.id)
    s1 = await svc.create_store(a1, StoreCreateRequest(name="S1", slug="s1"))
    s1b = await svc.create_store(a1, StoreCreateRequest(name="S1B", slug="s1b"))
    s2 = await svc.create_store(a2, StoreCreateRequest(name="S2", slug="s2"))

    await svc.create_identifier(
        a1,
        s1["id"],
        StoreExternalIdentifierCreateRequest(
            provider=StoreExternalProvider.IFOOD,
            external_id="1129620",
            external_name="Nome Ext",
            metadata={"region": "PR"},
        ),
    )
    await svc.create_identifier(
        a1,
        s1["id"],
        StoreExternalIdentifierCreateRequest(
            provider=StoreExternalProvider.SAIPOS,
            external_id="saipos-1",
        ),
    )
    await svc.create_identifier(
        a1,
        s1["id"],
        StoreExternalIdentifierCreateRequest(
            provider=StoreExternalProvider.IFOOD,
            external_id="uuid-loja-longo",
        ),
    )
    # mesmo external_id em outro tenant ok
    await svc.create_identifier(
        a2,
        s2["id"],
        StoreExternalIdentifierCreateRequest(
            provider=StoreExternalProvider.IFOOD,
            external_id="1129620",
        ),
    )
    # conflito mesmo tenant
    with pytest.raises(HTTPException) as exc:
        await svc.create_identifier(
            a1,
            s1b["id"],
            StoreExternalIdentifierCreateRequest(
                provider=StoreExternalProvider.IFOOD,
                external_id="1129620",
            ),
        )
    assert exc.value.status_code == 409
    assert "outra unidade" in exc.value.detail

    ids = await svc.list_identifiers(a1, s1["id"])
    assert len(ids) == 3


@pytest.mark.asyncio
async def test_identifier_update_metadata_secrets_activate(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="id-upd")
    svc = StoreService(db_session)
    actor = _actor(tenant_id=tenant.id)
    store = await svc.create_store(actor, StoreCreateRequest(name="S", slug="s"))
    created = await svc.create_identifier(
        actor,
        store["id"],
        StoreExternalIdentifierCreateRequest(
            provider=StoreExternalProvider.ACCON,
            external_id="ac-1",
        ),
    )
    updated = await svc.update_identifier(
        actor,
        store["id"],
        created["id"],
        StoreExternalIdentifierUpdateRequest(
            external_name="Accon Norte",
            metadata={"note": "ok"},
        ),
    )
    assert updated["external_name"] == "Accon Norte"
    assert updated["metadata"] == {"note": "ok"}

    with pytest.raises(ValidationError, match="sensiveis"):
        StoreExternalIdentifierUpdateRequest(metadata={"password": "x"})

    with pytest.raises(ValidationError, match="sensiveis"):
        StoreExternalIdentifierCreateRequest(
            provider=StoreExternalProvider.IFOOD,
            external_id="x",
            metadata={"token": "secret"},
        )

    deactivated = await svc.set_identifier_active(
        actor, store["id"], created["id"], is_active=False
    )
    assert deactivated["is_active"] is False
    reactivated = await svc.set_identifier_active(
        actor, store["id"], created["id"], is_active=True
    )
    assert reactivated["is_active"] is True


@pytest.mark.asyncio
async def test_dev_admin_and_tenant_admin_can_write(db_session: AsyncSession) -> None:
    tenant = await _add_tenant(db_session, slug="roles")
    svc = StoreService(db_session)
    for role in (UserRole.DEV_ADMIN_GLOBAL, UserRole.ADMIN_TENANT):
        store = await svc.create_store(
            _actor(tenant_id=tenant.id, role=role),
            StoreCreateRequest(name=f"Loja {role.value}", slug=f"loja-{role.value}"),
        )
        assert store["id"]


def test_fastapi_registers_store_routes() -> None:
    app = create_app()
    paths = {getattr(r, "path", None) for r in app.routes}
    assert "/api/stores" in paths
    assert any(
        getattr(r, "path", "") == "/api/stores/{store_id}/external-identifiers"
        for r in app.routes
    )
    # Portal módulo não iniciado
    assert not any("ifood-portal" in (getattr(r, "path", "") or "") for r in app.routes)
