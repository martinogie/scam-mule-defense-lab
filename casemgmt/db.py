"""Connecting to the fraud-ops database, and setting up its tables (migrations).

The database name comes from SCAM_MULE_ENV (common/environment.py): dev never touches prod's
database. The password is read from the POSTGRES_PASSWORD environment variable at connect time
and is never printed or logged; Martins keeps it in .env.

Migrations are plain SQL files in casemgmt/migrations/, applied in name order, each once, each in
its own transaction. A file's SHA-256 is recorded when it is applied; if an applied file is later
edited, migrate() stops instead of leaving the database and the code out of step. Changes go in a
new file.
"""

from __future__ import annotations

import argparse
import hashlib
import os
from collections.abc import Mapping
from pathlib import Path

import psycopg

from common.environment import Settings, check_secret, current

MIGRATIONS = Path(__file__).parent / "migrations"

# The compose file publishes PostgreSQL on this port, on 127.0.0.1 only (docker-compose.yaml).
DEFAULT_HOST = "127.0.0.1"
DEFAULT_PORT = 15432
DEFAULT_USER = "scam_mule"


class MigrationChanged(RuntimeError):
    """An already-applied migration file was edited afterwards."""


def connect(
    environ: Mapping[str, str] | None = None, *, settings: Settings | None = None
) -> psycopg.Connection:
    """Open a connection to this environment's database."""
    env = os.environ if environ is None else environ
    settings = settings or current(env)
    password = env.get("POSTGRES_PASSWORD")
    check_secret(settings, "POSTGRES_PASSWORD", password)
    return psycopg.connect(
        host=env.get("POSTGRES_HOST", DEFAULT_HOST),
        port=int(env.get("POSTGRES_PORT", str(DEFAULT_PORT))),
        user=env.get("POSTGRES_USER", DEFAULT_USER),
        password=password,
        dbname=settings.postgres_database,
        connect_timeout=10,
        # Each statement stands alone unless wrapped in `with conn.transaction():`, so a
        # forgotten commit can never leave work half-written.
        autocommit=True,
    )


def migration_files(folder: Path = MIGRATIONS) -> list[Path]:
    return sorted(folder.glob("*.sql"))


def _sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def migrate(conn: psycopg.Connection, folder: Path = MIGRATIONS) -> list[str]:
    """Apply every migration not yet applied. Returns the names applied this time."""
    with conn.transaction():
        conn.execute(
            "create table if not exists public.schema_migrations ("
            " name text primary key, sha256 text not null,"
            " applied_at timestamptz not null default now())"
        )
    done: dict[str, str] = dict(
        conn.execute("select name, sha256 from public.schema_migrations").fetchall()
    )
    applied: list[str] = []
    for path in migration_files(folder):
        digest = _sha256(path)
        if path.name in done:
            if done[path.name] != digest:
                raise MigrationChanged(
                    f"{path.name} was edited after it was applied. Put changes in a new file."
                )
            continue
        with conn.transaction():
            conn.execute(path.read_text(encoding="utf-8"))
            conn.execute(
                "insert into public.schema_migrations (name, sha256) values (%s, %s)",
                (path.name, digest),
            )
        applied.append(path.name)
    return applied


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Set up or update the fraud-ops tables.")
    parser.parse_args(argv)
    with connect() as conn:
        applied = migrate(conn)
    print(f"applied: {', '.join(applied)}" if applied else "already up to date")
    return 0


if __name__ == "__main__":  # pragma: no cover
    raise SystemExit(main())
