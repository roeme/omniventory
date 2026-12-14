from __future__ import annotations

from .. import db
from . import no_content, ok
from ..services import contents as svc


def list_contents(container_id: int, recursive: bool = False):
    return ok(svc.list_contents(db.session(), container_id, recursive=recursive))


def get_content(container_id: int, sku_id: int):
    return ok(svc.get_content(db.session(), container_id, sku_id))


def set_content(container_id: int, sku_id: int, body: dict):
    s = db.session()
    row, created = svc.set_content(s, container_id, sku_id, body["count"])
    s.commit()
    return ok(row, 201 if created else 200)


def adjust_content(container_id: int, sku_id: int, body: dict):
    s = db.session()
    row = svc.adjust_content(s, container_id, sku_id, body["delta"])
    s.commit()
    return ok(row)


def delete_content(container_id: int, sku_id: int):
    s = db.session()
    svc.delete_content(s, container_id, sku_id)
    s.commit()
    return no_content()
