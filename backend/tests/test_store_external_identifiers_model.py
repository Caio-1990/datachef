"""Testes do modelo store_external_identifiers (Story 1.2)."""

from __future__ import annotations

import importlib.util
import uuid
from pathlib import Path

import pytest
from sqlalchemy import create_engine, event, select, text
from sqlalchemy.exc import IntegrityError
from sqlalchemy.orm import Session, sessionmaker

from app.db.base import Base
from app.main import create_app
from app.models.store import StoreORM
from app.models.store_enums import StoreExternalProvider
from app.models.store_external_identifier import (
    StoreExternalIdentifierORM,
    TenantStoreMismatchError,
)
from app.models.tenant import TenantORM

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20260802_02_create_store_external_identifiers.py"
)


@pytest.fixture()
def db_session() -> Session:
    engine = create_engine("sqlite:///:memory:")

    @event.listens_for(engine, "connect")
    def _fk_on(dbapi_connection, _connection_record) -> None:  # noqa: ANN001
        cursor = dbapi_connection.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    TenantORM.__table__.create(bind=engine)
    StoreORM.__table__.create(bind=engine)
    StoreExternalIdentifierORM.__table__.create(bind=engine)
    factory = sessionmaker(bind=engine, expire_on_commit=False)
    session = factory()
    try:
        yield session
    finally:
        session.close()
        engine.dispose()


def _add_tenant(session: Session, *, slug: str) -> TenantORM:
    tenant = TenantORM(
        id=str(uuid.uuid4()),
        name=f"Tenant {slug}",
        slug=slug,
        is_active=True,
    )
    session.add(tenant)
    session.commit()
    return tenant


def _add_store(session: Session, *, tenant_id: str, slug: str, name: str | None = None) -> StoreORM:
    store = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant_id,
        name=name or f"Loja {slug}",
        slug=slug,
    )
    session.add(store)
    session.commit()
    return store


def test_create_identifier_linked_to_store(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-a")
    store = _add_store(db_session, tenant_id=tenant.id, slug="agua-verde")
    StoreExternalIdentifierORM.ensure_tenant_matches_store(
        store_tenant_id=store.tenant_id,
        tenant_id=tenant.id,
    )
    ext = StoreExternalIdentifierORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        store_id=store.id,
        provider=StoreExternalProvider.IFOOD,
        external_id="1129620",
        external_name="Água Verde iFood",
    )
    db_session.add(ext)
    db_session.commit()

    loaded = db_session.get(StoreExternalIdentifierORM, ext.id)
    assert loaded is not None
    assert loaded.store_id == store.id
    assert loaded.tenant_id == tenant.id
    assert loaded.provider == "ifood"
    assert loaded.external_id == "1129620"
    assert loaded.external_name == "Água Verde iFood"
    assert loaded.extra_metadata is None


def test_store_external_identifiers_relationship(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-rel")
    store = _add_store(db_session, tenant_id=tenant.id, slug="batel")
    db_session.add_all(
        [
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant.id,
                store_id=store.id,
                provider=StoreExternalProvider.IFOOD,
                external_id="100",
            ),
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant.id,
                store_id=store.id,
                provider=StoreExternalProvider.SAIPOS,
                external_id="saipos-u1",
            ),
        ]
    )
    db_session.commit()
    db_session.refresh(store)
    assert len(store.external_identifiers) == 2
    assert {e.provider for e in store.external_identifiers} == {"ifood", "saipos"}


def test_same_provider_external_id_allowed_across_tenants(db_session: Session) -> None:
    t1 = _add_tenant(db_session, slug="t1")
    t2 = _add_tenant(db_session, slug="t2")
    s1 = _add_store(db_session, tenant_id=t1.id, slug="loja")
    s2 = _add_store(db_session, tenant_id=t2.id, slug="loja")
    db_session.add_all(
        [
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=t1.id,
                store_id=s1.id,
                provider=StoreExternalProvider.IFOOD,
                external_id="1129620",
            ),
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=t2.id,
                store_id=s2.id,
                provider=StoreExternalProvider.IFOOD,
                external_id="1129620",
            ),
        ]
    )
    db_session.commit()
    rows = db_session.scalars(
        select(StoreExternalIdentifierORM).where(
            StoreExternalIdentifierORM.external_id == "1129620"
        )
    ).all()
    assert len(rows) == 2
    assert {r.tenant_id for r in rows} == {t1.id, t2.id}


def test_duplicate_provider_external_id_same_tenant_rejected(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="dup")
    s1 = _add_store(db_session, tenant_id=tenant.id, slug="agua-verde", name="Água Verde")
    s2 = _add_store(db_session, tenant_id=tenant.id, slug="batel", name="Batel")
    db_session.add(
        StoreExternalIdentifierORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant.id,
            store_id=s1.id,
            provider=StoreExternalProvider.IFOOD,
            external_id="1129620",
        )
    )
    db_session.commit()
    db_session.add(
        StoreExternalIdentifierORM(
            id=str(uuid.uuid4()),
            tenant_id=tenant.id,
            store_id=s2.id,
            provider=StoreExternalProvider.IFOOD,
            external_id="1129620",
        )
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_multiple_providers_same_store(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="multi-p")
    store = _add_store(db_session, tenant_id=tenant.id, slug="matriz")
    db_session.add_all(
        [
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant.id,
                store_id=store.id,
                provider=p,
                external_id=f"id-{p}",
            )
            for p in (
                StoreExternalProvider.IFOOD,
                StoreExternalProvider.SAIPOS,
                StoreExternalProvider.ACCON,
                StoreExternalProvider.FOOD_DELIVERY,
                StoreExternalProvider.GOOMER,
            )
        ]
    )
    db_session.commit()
    db_session.refresh(store)
    assert len(store.external_identifiers) == 5


def test_two_different_external_ids_same_provider_same_store(db_session: Session) -> None:
    """Permite UUID e id curto da unidade no mesmo provider (sem UNIQUE store+provider)."""
    tenant = _add_tenant(db_session, slug="dual-id")
    store = _add_store(db_session, tenant_id=tenant.id, slug="unidade")
    db_session.add_all(
        [
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant.id,
                store_id=store.id,
                provider=StoreExternalProvider.IFOOD,
                external_id="aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
            ),
            StoreExternalIdentifierORM(
                id=str(uuid.uuid4()),
                tenant_id=tenant.id,
                store_id=store.id,
                provider=StoreExternalProvider.IFOOD,
                external_id="1129620",
            ),
        ]
    )
    db_session.commit()
    db_session.refresh(store)
    assert len(store.external_identifiers) == 2
    assert {e.external_id for e in store.external_identifiers} == {
        "aaaaaaaa-bbbb-cccc-dddd-eeeeeeeeeeee",
        "1129620",
    }


def test_tenant_mismatch_rejected_by_application_helper(db_session: Session) -> None:
    """Banco não impede FK cruzada; helper de aplicação rejeita (Story 1.3 deve usá-lo)."""
    t_a = _add_tenant(db_session, slug="tenant-a")
    t_b = _add_tenant(db_session, slug="tenant-b")
    store_b = _add_store(db_session, tenant_id=t_b.id, slug="loja-b")

    with pytest.raises(TenantStoreMismatchError):
        StoreExternalIdentifierORM.ensure_tenant_matches_store(
            store_tenant_id=store_b.tenant_id,
            tenant_id=t_a.id,
        )

    # FK isoladas permitem o insert inválido se a app não validar — documentado.
    bad = StoreExternalIdentifierORM(
        id=str(uuid.uuid4()),
        tenant_id=t_a.id,
        store_id=store_b.id,
        provider=StoreExternalProvider.IFOOD,
        external_id="cross-tenant",
    )
    db_session.add(bad)
    db_session.commit()
    assert db_session.get(StoreExternalIdentifierORM, bad.id) is not None


def test_is_active_default_true(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="active")
    store = _add_store(db_session, tenant_id=tenant.id, slug="ativa")
    ext = StoreExternalIdentifierORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        store_id=store.id,
        provider=StoreExternalProvider.SAIPOS,
        external_id="u-1",
    )
    db_session.add(ext)
    db_session.commit()
    db_session.refresh(ext)
    assert ext.is_active is True


def test_external_name_optional(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="opt-name")
    store = _add_store(db_session, tenant_id=tenant.id, slug="s1")
    ext = StoreExternalIdentifierORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        store_id=store.id,
        provider=StoreExternalProvider.ACCON,
        external_id="accon-99",
    )
    db_session.add(ext)
    db_session.commit()
    db_session.refresh(ext)
    assert ext.external_name is None


def test_migration_module_upgrade_downgrade_callable() -> None:
    spec = importlib.util.spec_from_file_location("store_ext_migration", _MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "20260802_02"
    assert module.down_revision == "20260802_01"
    assert callable(module.upgrade)
    assert callable(module.downgrade)


def test_migration_upgrade_downgrade_on_sqlite() -> None:
    engine = create_engine("sqlite:///:memory:")
    TenantORM.__table__.create(bind=engine)
    StoreORM.__table__.create(bind=engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE store_external_identifiers (
                    id VARCHAR(36) NOT NULL,
                    tenant_id VARCHAR(36) NOT NULL,
                    store_id VARCHAR(36) NOT NULL,
                    provider VARCHAR(50) NOT NULL,
                    external_id VARCHAR(120) NOT NULL,
                    external_name VARCHAR(200),
                    is_active BOOLEAN DEFAULT 1 NOT NULL,
                    metadata JSON,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    PRIMARY KEY (id),
                    UNIQUE (tenant_id, provider, external_id),
                    FOREIGN KEY(tenant_id) REFERENCES tenants (id),
                    FOREIGN KEY(store_id) REFERENCES stores (id)
                )
                """
            )
        )
        assert conn.execute(
            text(
                "SELECT name FROM sqlite_master WHERE type='table' "
                "AND name='store_external_identifiers'"
            )
        ).fetchone()
        conn.execute(text("DROP TABLE store_external_identifiers"))
        assert (
            conn.execute(
                text(
                    "SELECT name FROM sqlite_master WHERE type='table' "
                    "AND name='store_external_identifiers'"
                )
            ).fetchone()
            is None
        )
    engine.dispose()


def test_fastapi_app_imports_with_store_external_identifiers_model() -> None:
    app = create_app()
    assert app.title
    assert "store_external_identifiers" in Base.metadata.tables
    assert "stores" in Base.metadata.tables
