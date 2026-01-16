from __future__ import annotations

import os
import sys
from pathlib import Path
from logging.config import fileConfig

from alembic import context
from sqlalchemy import engine_from_config, pool


# Robust imports across different invocation locations.
# When running alembic from repo root vs services/api-gateway, "app" must resolve.
API_ROOT = Path(__file__).resolve().parents[1]  # services/api-gateway
if str(API_ROOT) not in sys.path:
    sys.path.insert(0, str(API_ROOT))

config = context.config

# Logging configured via alembic.ini
if config.config_file_name is not None:
    fileConfig(config.config_file_name)


def _normalize_database_url(url: str) -> str:
    """
    Normalize Postgres URLs to the application's preferred SQLAlchemy driver.

    - Heroku-style 'postgres://...' -> 'postgresql://...'
    - Bare 'postgresql://...'       -> 'postgresql+psycopg://...'
    - Leave explicit driver URLs intact (e.g. postgresql+psycopg://..., postgresql+psycopg2://...)
    """
    u = (url or "").strip()
    if not u:
        return u

    # Common legacy scheme used by some providers.
    if u.startswith("postgres://"):
        u = u.replace("postgres://", "postgresql://", 1)

    # If no explicit driver is specified, force psycopg (psycopg3) to avoid psycopg2 import errors.
    if u.startswith("postgresql://"):
        u = u.replace("postgresql://", "postgresql+psycopg://", 1)

    return u


def _get_database_url() -> str:
    """
    Enterprise rule: DB URL must be injectable via environment for CI/CD and prod.
    Fallback to alembic.ini is allowed for local developer convenience only.

    Supported env vars (in priority order):
      - DATABASE_URL
      - SQLALCHEMY_DATABASE_URL
      - AUTOPILOT_DB_URL

    Normalization:
      - If a Postgres URL is provided without an explicit SQLAlchemy driver
        (postgresql://...), normalize to the app's preferred driver
        (postgresql+psycopg://...) to avoid accidental psycopg2 usage.
      - Also normalizes postgres:// -> postgresql://.
    """
    url = (
        os.getenv("DATABASE_URL")
        or os.getenv("SQLALCHEMY_DATABASE_URL")
        or os.getenv("AUTOPILOT_DB_URL")
    )
    if url:
        return _normalize_database_url(url)

    url = config.get_main_option("sqlalchemy.url")
    if url:
        return _normalize_database_url(url)

    raise RuntimeError(
        "DATABASE_URL is not set and sqlalchemy.url is missing in alembic.ini. "
        "Set DATABASE_URL (recommended) or configure sqlalchemy.url for local use."
    )


def _load_target_metadata():
    """
    Autogenerate needs target_metadata. This repo currently uses SQL-first migrations,
    so we keep a best-effort loader and allow runtime without autogenerate.

    If you later add SQLAlchemy models, wire your Base.metadata here.
    """
    candidates = [
        ("app.db.base", "Base"),
        ("app.db.models", "Base"),
        ("app.models", "Base"),
        ("app.db", "Base"),
    ]

    for module_name, symbol in candidates:
        try:
            mod = __import__(module_name, fromlist=[symbol])
            base = getattr(mod, symbol)
            md = getattr(base, "metadata", None)
            if md is not None:
                return md
        except Exception:
            continue

    return None


target_metadata = _load_target_metadata()

# Fail fast only when autogenerate is explicitly requested.
cmd_opts = getattr(config, "cmd_opts", None)
if cmd_opts is not None and getattr(cmd_opts, "autogenerate", False) and target_metadata is None:
    raise RuntimeError(
        "Alembic autogenerate requested, but target_metadata could not be loaded. "
        "Wire your SQLAlchemy Base.metadata in _load_target_metadata()."
    )


def include_object(object_, name, type_, reflected, compare_to):
    # Reserved for future governance controls (skip views, etc.). Allow all for now.
    return True


def run_migrations_offline() -> None:
    url = _get_database_url()

    context.configure(
        url=url,
        target_metadata=target_metadata,
        literal_binds=True,
        dialect_opts={"paramstyle": "named"},
        include_object=include_object,
        compare_type=True,
        compare_server_default=True,
    )

    with context.begin_transaction():
        context.run_migrations()


def run_migrations_online() -> None:
    url = _get_database_url()

    section = config.get_section(config.config_ini_section) or {}
    section["sqlalchemy.url"] = url

    connectable = engine_from_config(
        section,
        prefix="sqlalchemy.",
        poolclass=pool.NullPool,
        future=True,
    )

    with connectable.connect() as connection:
        context.configure(
            connection=connection,
            target_metadata=target_metadata,
            include_object=include_object,
            compare_type=True,
            compare_server_default=True,
        )

        with context.begin_transaction():
            context.run_migrations()


if context.is_offline_mode():
    run_migrations_offline()
else:
    run_migrations_online()

