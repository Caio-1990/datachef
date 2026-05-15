from __future__ import annotations

from logging.config import fileConfig
from urllib.parse import parse_qs, urlencode, urlparse, urlunparse

from alembic import context
from sqlalchemy import create_engine, pool

from app.core.settings import get_settings
from app.db.base import Base

config = context.config

if config.config_file_name is not None:
    fileConfig(config.config_file_name)

target_metadata = Base.metadata
settings = get_settings()

# Parâmetros de query SSL estilo libpq/asyncpg que o driver síncrono psycopg
# não aceita da mesma forma (ex.: "invalid connection option ssl").
_ALEMBIC_STRIP_QUERY_KEYS = frozenset(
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


def _to_alembic_sync_database_url(url: str) -> str:
    """
    Converte DATABASE_URL para SQLAlchemy síncrono com psycopg (sem +asyncpg),
    removendo opções SSL da query string. Alembic roda em rede interna/container
    e não reutiliza connect_args de asyncpg (session.py).
    """
    u = url.strip()
    if u.lower().startswith("sqlite"):
        return u.replace("+aiosqlite", "")

    if u.startswith("postgres://"):
        u = u.replace("postgres://", "postgresql://", 1)

    parsed = urlparse(u)
    scheme = (parsed.scheme or "").lower()
    if scheme in ("postgresql+asyncpg", "postgres"):
        parsed = parsed._replace(scheme="postgresql+psycopg")
    elif scheme == "postgresql":
        parsed = parsed._replace(scheme="postgresql+psycopg")
    elif scheme.startswith("postgresql+") and scheme != "postgresql+psycopg":
        rest = u.split("://", 1)[1] if "://" in u else u
        parsed = urlparse(f"postgresql+psycopg://{rest}")

    if not (parsed.scheme or "").startswith("postgresql"):
        return urlunparse(parsed)

    if parsed.query:
        pairs = parse_qs(parsed.query, keep_blank_values=True)
        filtered = {k: v for k, v in pairs.items() if k.lower() not in _ALEMBIC_STRIP_QUERY_KEYS}
        new_query = urlencode(filtered, doseq=True)
        parsed = parsed._replace(query=new_query)

    return urlunparse(parsed)


def run_migrations_offline() -> None:
    context.configure(
        url=_to_alembic_sync_database_url(settings.database_url),
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _to_alembic_sync_database_url(settings.database_url)
    connectable = create_engine(url, poolclass=pool.NullPool)

    with connectable.connect() as connection:
        context.configure(connection=connection, target_metadata=target_metadata)

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()
