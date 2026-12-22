"""Set ASKREPO_TEST_POSTGRES=1 to run against a disposable local container."""
import os
from pathlib import Path
import secrets
import subprocess
import time

import pytest


SCHEMA = (Path(__file__).resolve().parents[1] / "storage" / "schema.sql").read_text(encoding="utf-8")


@pytest.fixture
def schema_sql():
    return SCHEMA


def docker(*args, **kwargs):
    return subprocess.check_output(["docker", *args], text=True, **kwargs).strip()


@pytest.fixture(scope="session")
def database():
    if os.getenv("ASKREPO_TEST_POSTGRES") != "1":
        pytest.skip("Set ASKREPO_TEST_POSTGRES=1 to run Docker integration tests")

    import psycopg

    password = secrets.token_hex(24)
    container = docker(
        "run", "--rm", "-d", "--tmpfs", "/var/lib/postgresql/data",
        "-p", "127.0.0.1::5432", "-e", "POSTGRES_PASSWORD", "pgvector/pgvector:pg17",
        env={**os.environ, "POSTGRES_PASSWORD": password},
    )
    try:
        port = docker("port", container, "5432/tcp").rsplit(":", 1)[1]
        params = dict(host="127.0.0.1", port=port, user="postgres",
                      dbname="postgres", password=password, connect_timeout=2)
        deadline = time.monotonic() + 45
        while True:
            try:
                with psycopg.connect(**params) as conn:
                    conn.execute(SCHEMA)
                break
            except psycopg.OperationalError:
                if time.monotonic() >= deadline:
                    raise
                time.sleep(0.5)
        yield params
    finally:
        docker("stop", "-t", "2", container)


@pytest.fixture
def db(database):
    import psycopg
    from pgvector.psycopg import register_vector

    with psycopg.connect(**database, autocommit=True) as conn:
        register_vector(conn)
        # Only the session's disposable database is reachable through this fixture.
        conn.execute("TRUNCATE chunks, repos RESTART IDENTITY")
        yield conn


@pytest.fixture
def repo_id(db):
    return db.execute("INSERT INTO repos(url) VALUES ('sample') RETURNING id").fetchone()[0]
