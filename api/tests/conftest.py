"""Tests use a real PostgreSQL, in a database of their own. The rules live there, so a fake would prove nothing."""

from uuid import uuid4

import psycopg
import pytest
from fastapi.testclient import TestClient

from app import db, main
from app.config import settings
from app.migrate import migrate
from app.seed import PASSWORD, seed


@pytest.fixture(scope="session")
def owner_url():
    name = f"test_{uuid4().hex[:12]}"
    with psycopg.connect(settings.owner_url, autocommit=True) as conn:
        conn.execute(f"CREATE DATABASE {name}")
    owner, old_url, old_pool = settings.owner_url, settings.database_url, db.pool
    url = owner.rsplit("/", 1)[0] + f"/{name}"
    migrate(url)
    seed(url)
    settings.database_url = old_url.rsplit("/", 1)[0] + f"/{name}"
    db.pool = db.make_pool(settings.database_url)
    yield url
    settings.database_url, db.pool = old_url, old_pool
    with psycopg.connect(owner, autocommit=True) as conn:
        conn.execute(f"DROP DATABASE {name} WITH (FORCE)")


@pytest.fixture(scope="session")
def server(owner_url):
    with TestClient(main.app) as client:
        yield client


@pytest.fixture
def sign_in(server):
    """sign_in("ben@maple.test") gives a client with that person's cookie."""

    def go(email: str) -> TestClient:
        client = TestClient(main.app)  # the server above keeps running, so this one needs no start of its own
        assert client.post("/api/sign-in", json={"email": email, "password": PASSWORD}).status_code == 200
        return client

    return go


@pytest.fixture
def ben(sign_in):
    return sign_in("ben@maple.test")


@pytest.fixture
def cy(sign_in):
    return sign_in("cy@maple.test")


@pytest.fixture
def dina(sign_in):
    return sign_in("dina@harbor.test")
