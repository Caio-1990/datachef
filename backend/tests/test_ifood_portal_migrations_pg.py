"""Story 9.1 — migrations PostgreSQL (fresh + incremental).

Requer DATABASE_URL apontando para Postgres de teste, ou containers padrão
datachef-alembic-fresh / ports 55432–55433 já usados na validação manual.

Skip se Postgres indisponível (CI sem Docker).
"""

from __future__ import annotations

import os
import subprocess
import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine, inspect, text

BACKEND_ROOT = Path(__file__).resolve().parents[1]
FRESH_URL = os.getenv(
    "IFOOD_PORTAL_TEST_PG_FRESH",
    "postgresql+psycopg://test:test@127.0.0.1:55432/fresh",
)
INCR_URL = os.getenv(
    "IFOOD_PORTAL_TEST_PG_INCR",
    "postgresql+psycopg://test:test@127.0.0.1:55433/incr",
)
EXPECTED_HEAD = "20260802_13"
PORTAL_TABLES = (
    "stores",
    "store_external_identifiers",
    "ifood_portal_imports",
    "ifood_portal_import_errors",
    "ifood_portal_import_stores",
    "ifood_portal_orders",
    "ifood_portal_financial_entries",
    "ifood_portal_cancellations",
)


def _pg_reachable(url: str) -> bool:
    try:
        eng = create_engine(url, pool_pre_ping=True)
        with eng.connect() as conn:
            conn.execute(text("SELECT 1"))
        eng.dispose()
        return True
    except Exception:
        return False


def _sync_url_to_async_env(sync_url: str) -> str:
    return sync_url.replace("postgresql+psycopg://", "postgresql+asyncpg://").replace(
        "postgresql://", "postgresql+asyncpg://"
    )


def _alembic(args: list[str], *, database_url: str) -> subprocess.CompletedProcess[str]:
    env = os.environ.copy()
    env["DATABASE_URL"] = _sync_url_to_async_env(database_url)
    env.setdefault("JWT_SECRET_KEY", "0123456789abcdef0123456789abcdef")
    return subprocess.run(
        [sys.executable, "-m", "alembic", *args],
        cwd=str(BACKEND_ROOT),
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )


@pytest.mark.skipif(not _pg_reachable(FRESH_URL), reason="Postgres fresh indisponivel")
def test_alembic_heads_single() -> None:
    result = _alembic(["heads"], database_url=FRESH_URL)
    assert result.returncode == 0, result.stderr
    lines = [ln.strip() for ln in result.stdout.splitlines() if ln.strip()]
    assert any(EXPECTED_HEAD in ln for ln in lines)
    # single head: exatamente uma linha com (head)
    head_lines = [ln for ln in lines if "(head)" in ln]
    assert len(head_lines) == 1


@pytest.mark.skipif(not _pg_reachable(FRESH_URL), reason="Postgres fresh indisponivel")
def test_fresh_schema_portal_tables_and_tenant_columns() -> None:
    eng = create_engine(FRESH_URL)
    insp = inspect(eng)
    tables = set(insp.get_table_names())
    for name in PORTAL_TABLES:
        assert name in tables, f"missing {name}"
        cols = {c["name"] for c in insp.get_columns(name)}
        assert "tenant_id" in cols or name == "stores", name
        if name != "stores":
            assert "tenant_id" in cols
        # stores also has tenant_id
        assert "tenant_id" in cols
        pks = insp.get_pk_constraint(name)
        assert pks.get("constrained_columns"), f"no PK on {name}"
    # analytics composite indexes present
    order_idx = {i["name"] for i in insp.get_indexes("ifood_portal_orders")}
    fin_idx = {i["name"] for i in insp.get_indexes("ifood_portal_financial_entries")}
    canc_idx = {i["name"] for i in insp.get_indexes("ifood_portal_cancellations")}
    assert "ix_ifood_portal_orders_tenant_ordered_store" in order_idx
    assert "ix_ifood_portal_fin_entries_tenant_competence_store" in fin_idx
    assert "ix_ifood_portal_cancellations_tenant_ordered_store" in canc_idx
    eng.dispose()


@pytest.mark.skipif(not _pg_reachable(INCR_URL), reason="Postgres incremental indisponivel")
def test_incremental_db_at_head() -> None:
    result = _alembic(["current"], database_url=INCR_URL)
    assert result.returncode == 0, result.stderr
    assert EXPECTED_HEAD in result.stdout


@pytest.mark.skipif(not _pg_reachable(FRESH_URL), reason="Postgres fresh indisponivel")
def test_portal_migrations_have_callable_downgrade() -> None:
    versions = BACKEND_ROOT / "alembic" / "versions"
    portal = sorted(versions.glob("20260802_*.py"))
    assert len(portal) == 13
    for path in portal:
        text_src = path.read_text(encoding="utf-8")
        assert "def upgrade(" in text_src
        assert "def downgrade(" in text_src
