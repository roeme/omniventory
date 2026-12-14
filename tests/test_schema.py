"""The database itself enforces the rules, independent of the API layer."""

import pytest
from sqlalchemy import text
from sqlalchemy.exc import IntegrityError


def _exec(engine, sql):
    with engine.begin() as conn:
        conn.execute(text(sql))


def test_foreign_keys_enforced(engine):
    with pytest.raises(IntegrityError):
        _exec(engine, "INSERT INTO containers (id, name, parent_container_id) VALUES (1, 'x', 999)")


def test_container_with_contents_cannot_be_deleted(engine):
    _exec(engine, "INSERT INTO containers (id, name) VALUES (1, 'box')")
    _exec(engine, "INSERT INTO skus (id, name, sku_identifier) VALUES (1, 's', 'S')")
    _exec(engine, "INSERT INTO container_sku_contents (container_id, sku_id, count) VALUES (1, 1, 0)")
    with pytest.raises(IntegrityError):
        _exec(engine, "DELETE FROM containers WHERE id = 1")
    with pytest.raises(IntegrityError):
        _exec(engine, "DELETE FROM skus WHERE id = 1")


def test_container_with_children_cannot_be_deleted(engine):
    _exec(engine, "INSERT INTO containers (id, name) VALUES (1, 'parent')")
    _exec(engine, "INSERT INTO containers (id, name, parent_container_id) VALUES (2, 'child', 1)")
    with pytest.raises(IntegrityError):
        _exec(engine, "DELETE FROM containers WHERE id = 1")


def test_negative_count_rejected(engine):
    _exec(engine, "INSERT INTO containers (id, name) VALUES (1, 'box')")
    _exec(engine, "INSERT INTO skus (id, name, sku_identifier) VALUES (1, 's', 'S')")
    with pytest.raises(IntegrityError):
        _exec(engine, "INSERT INTO container_sku_contents (container_id, sku_id, count) VALUES (1, 1, -1)")
