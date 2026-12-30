"""A fresh, throwaway database for each test.

CASEMGMT_TEST_DSN points at a PostgreSQL server where the tests may create and drop databases,
e.g. "host=127.0.0.1 port=15433 user=postgres". Never point it at the project's real server.
CI starts its own throwaway server (.github/workflows/ci.yml). On the PC:
    docker run --rm -d --name casemgmt-test -p 127.0.0.1:15433:5432 \
        -e POSTGRES_HOST_AUTH_METHOD=trust postgres:17.12-bookworm
Without CASEMGMT_TEST_DSN the database tests are skipped on the PC and fail in CI.
"""

from __future__ import annotations

import os
import uuid
from collections.abc import Iterator

import psycopg
import pytest

from casemgmt.db import migrate


def _server_dsn() -> str:
    dsn = os.environ.get("CASEMGMT_TEST_DSN", "")
    if not dsn:
        if os.environ.get("CI") == "true":
            pytest.fail("CASEMGMT_TEST_DSN is not set in CI")
        pytest.skip("CASEMGMT_TEST_DSN not set: no throwaway PostgreSQL for the database tests")
    return dsn


@pytest.fixture
def empty_db() -> Iterator[psycopg.Connection]:
    """A brand-new empty database, dropped after the test."""
    server = _server_dsn()
    name = f"casemgmt_test_{uuid.uuid4().hex[:12]}"
    with psycopg.connect(server, autocommit=True) as admin:
        admin.execute(f'create database "{name}"')
    try:
        with psycopg.connect(f"{server} dbname={name}", autocommit=True) as conn:
            yield conn
    finally:
        with psycopg.connect(server, autocommit=True) as admin:
            admin.execute(f'drop database "{name}" with (force)')


@pytest.fixture
def db(empty_db: psycopg.Connection) -> psycopg.Connection:
    """A fresh database with the fraud-ops tables in place."""
    migrate(empty_db)
    return empty_db
