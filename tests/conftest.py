"""Test fixtures.

By default every test gets a fresh SQLite file built from schema_sqlite.sql.
Set TEST_DATABASE_URL (e.g. postgresql+psycopg://user:pw@localhost/omniventory_test)
to run the same suite against Postgres; tables are dropped and recreated
per test, so point it at a throwaway database.
"""

from __future__ import annotations

import os

import pytest

from omniventory import create_app
from omniventory.config import Settings
from omniventory.db import create_schema, drop_schema, make_engine

API = "/api/v1"


@pytest.fixture
def database_url(tmp_path):
    url = os.environ.get("TEST_DATABASE_URL") or f"sqlite:///{tmp_path / 'test.db'}"
    engine = make_engine(url)
    drop_schema(engine)
    create_schema(engine)
    yield url
    if engine.dialect.name != "sqlite":
        drop_schema(engine)
    engine.dispose()


@pytest.fixture
def app(database_url):
    cnx_app = create_app(Settings(database_url=database_url, validate_responses=True, swagger_ui=False))
    yield cnx_app
    cnx_app.app.config["OMNIVENTORY_ENGINE"].dispose()


@pytest.fixture
def engine(app):
    return app.app.config["OMNIVENTORY_ENGINE"]


class Api:
    """Thin wrapper over the test client that prefixes the API base path."""

    def __init__(self, client):
        self.client = client

    def __getattr__(self, method):
        fn = getattr(self.client, method)
        return lambda path, **kw: fn(API + path, **kw)

    # Convenience creators -------------------------------------------------
    def sku(self, identifier: str, name: str | None = None, **extra) -> dict:
        r = self.client.post(f"{API}/skus", json={"name": name or identifier, "sku_identifier": identifier, **extra})
        assert r.status_code == 201, r.text
        return r.json()

    def container(self, name: str, parent: int | None = None) -> dict:
        r = self.client.post(f"{API}/containers", json={"name": name, "parent_container_id": parent})
        assert r.status_code == 201, r.text
        return r.json()

    def stock(self, container_id: int, sku_id: int, count: int) -> None:
        r = self.client.put(f"{API}/containers/{container_id}/contents/{sku_id}", json={"count": count})
        assert r.status_code in (200, 201), r.text


@pytest.fixture
def api(app):
    return Api(app.test_client())
