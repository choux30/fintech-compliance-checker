import os
from urllib.parse import urlsplit, urlunsplit
from uuid import uuid4

import pytest
from alembic.config import Config
from fastapi.testclient import TestClient
from psycopg import sql

from alembic import command
from app.db import connect
from app.main import app
from app.schemas import Event
from scripts.create_key import create
from scripts.provision import provision
from scripts.seed import seed


@pytest.fixture(scope="session")
def cluster():
    url = os.environ.get("TEST_DATABASE_URL")
    if not url:
        pytest.fail("Set TEST_DATABASE_URL to a disposable PostgreSQL cluster with CREATEDB")
    parsed = urlsplit(url)
    name = "checker_test_" + uuid4().hex
    test_url = urlunsplit(parsed._replace(path="/" + name))
    with connect(url) as owner:
        owner.autocommit = True
        owner.execute(sql.SQL("CREATE DATABASE {}").format(sql.Identifier(name)))
        try:
            with pytest.MonkeyPatch.context() as patch:
                patch.setenv("DATABASE_URL", test_url)
                patch.setenv("ADMIN_DATABASE_URL", test_url)
                patch.setenv("READ_ONLY", "0")
                command.upgrade(Config("alembic.ini"), "head")
                with connect() as c:
                    provision(c, uuid4().hex)
                    seed(c)
                    keys = {
                        role: {"X-API-Key": create(c, role, role)}
                        for role in ("reader", "writer", "admin")
                    }
                yield keys
        finally:
            owner.execute(sql.SQL("DROP DATABASE {}").format(sql.Identifier(name)))


@pytest.fixture
def db(cluster):
    with connect() as c:
        c.execute("SET LOCAL ROLE checker_runtime")
        try:
            yield c
        finally:
            c.rollback()


@pytest.fixture
def client(cluster):
    with TestClient(app, raise_server_exceptions=False) as client:
        yield client


@pytest.fixture
def event():
    return Event(
        idempotency_key="SYN-" + uuid4().hex,
        account_id="SYN-0001",
        event_type="transfer",
        occurred_at="2026-04-02T10:00:00Z",
        amount_cents=321000,
        currency="USD",
        direction="out",
    )
