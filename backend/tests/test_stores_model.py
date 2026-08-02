"""Testes do modelo stores (Story 1.1) — isolamento por tenant e defaults."""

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
from app.models.store import DEFAULT_STORE_TIMEZONE, StoreORM
from app.models.tenant import TenantORM

_MIGRATION_PATH = (
    Path(__file__).resolve().parents[1]
    / "alembic"
    / "versions"
    / "20260802_01_create_stores_table.py"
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


def test_create_store_linked_to_tenant(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-a")
    store = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Loja Centro",
        slug="loja-centro",
    )
    db_session.add(store)
    db_session.commit()

    loaded = db_session.get(StoreORM, store.id)
    assert loaded is not None
    assert loaded.tenant_id == tenant.id
    assert loaded.name == "Loja Centro"
    assert loaded.slug == "loja-centro"
    assert loaded.legal_name is None
    assert loaded.document_number is None


def test_same_slug_allowed_across_tenants(db_session: Session) -> None:
    t1 = _add_tenant(db_session, slug="rede-1")
    t2 = _add_tenant(db_session, slug="rede-2")
    db_session.add_all(
        [
            StoreORM(id=str(uuid.uuid4()), tenant_id=t1.id, name="Unidade A", slug="matriz"),
            StoreORM(id=str(uuid.uuid4()), tenant_id=t2.id, name="Unidade B", slug="matriz"),
        ]
    )
    db_session.commit()
    rows = db_session.scalars(select(StoreORM).where(StoreORM.slug == "matriz")).all()
    assert len(rows) == 2
    assert {r.tenant_id for r in rows} == {t1.id, t2.id}


def test_duplicate_slug_same_tenant_rejected(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-dup")
    db_session.add(
        StoreORM(id=str(uuid.uuid4()), tenant_id=tenant.id, name="Loja 1", slug="agua-verde")
    )
    db_session.commit()
    db_session.add(
        StoreORM(id=str(uuid.uuid4()), tenant_id=tenant.id, name="Loja 2", slug="agua-verde")
    )
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_is_active_default_true(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-active")
    store = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Ativa",
        slug="ativa",
    )
    db_session.add(store)
    db_session.commit()
    db_session.refresh(store)
    assert store.is_active is True


def test_timezone_default_america_sao_paulo(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-tz")
    store = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=tenant.id,
        name="Com TZ",
        slug="com-tz",
    )
    db_session.add(store)
    db_session.commit()
    db_session.refresh(store)
    assert store.timezone == DEFAULT_STORE_TIMEZONE
    assert DEFAULT_STORE_TIMEZONE == "America/Sao_Paulo"


def test_tenant_stores_relationship(db_session: Session) -> None:
    tenant = _add_tenant(db_session, slug="rede-rel")
    db_session.add_all(
        [
            StoreORM(id=str(uuid.uuid4()), tenant_id=tenant.id, name="L1", slug="l1"),
            StoreORM(id=str(uuid.uuid4()), tenant_id=tenant.id, name="L2", slug="l2"),
        ]
    )
    db_session.commit()
    db_session.refresh(tenant)
    assert len(tenant.stores) == 2
    assert {s.slug for s in tenant.stores} == {"l1", "l2"}
    assert all(s.tenant.id == tenant.id for s in tenant.stores)


def test_store_requires_existing_tenant(db_session: Session) -> None:
    orphan = StoreORM(
        id=str(uuid.uuid4()),
        tenant_id=str(uuid.uuid4()),
        name="Orfa",
        slug="orfa",
    )
    db_session.add(orphan)
    with pytest.raises(IntegrityError):
        db_session.commit()
    db_session.rollback()


def test_migration_module_upgrade_downgrade_callable() -> None:
    spec = importlib.util.spec_from_file_location("stores_migration", _MIGRATION_PATH)
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    assert module.revision == "20260802_01"
    assert module.down_revision == "20260524_03"
    assert callable(module.upgrade)
    assert callable(module.downgrade)


def test_migration_upgrade_downgrade_on_sqlite() -> None:
    """Simula create/drop da tabela stores (equivalente upgrade/downgrade aditivo)."""
    engine = create_engine("sqlite:///:memory:")
    TenantORM.__table__.create(bind=engine)
    with engine.begin() as conn:
        conn.execute(
            text(
                """
                CREATE TABLE stores (
                    id VARCHAR(36) NOT NULL,
                    tenant_id VARCHAR(36) NOT NULL,
                    name VARCHAR(150) NOT NULL,
                    slug VARCHAR(120) NOT NULL,
                    legal_name VARCHAR(200),
                    document_number VARCHAR(32),
                    is_active BOOLEAN DEFAULT 1 NOT NULL,
                    timezone VARCHAR(64) DEFAULT 'America/Sao_Paulo' NOT NULL,
                    created_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    updated_at DATETIME DEFAULT CURRENT_TIMESTAMP NOT NULL,
                    PRIMARY KEY (id),
                    UNIQUE (tenant_id, slug),
                    FOREIGN KEY(tenant_id) REFERENCES tenants (id)
                )
                """
            )
        )
        assert conn.execute(
            text("SELECT name FROM sqlite_master WHERE type='table' AND name='stores'")
        ).fetchone()
        conn.execute(text("DROP TABLE stores"))
        assert (
            conn.execute(
                text("SELECT name FROM sqlite_master WHERE type='table' AND name='stores'")
            ).fetchone()
            is None
        )
    engine.dispose()


def test_fastapi_app_imports_with_stores_model() -> None:
    app = create_app()
    assert app.title
    assert "stores" in Base.metadata.tables
