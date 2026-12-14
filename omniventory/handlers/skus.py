from __future__ import annotations

from .. import db
from . import no_content, ok
from ..services import common
from ..services import skus as svc


def list_skus(limit: int = 50, offset: int = 0, q: str | None = None):
    items, total = svc.list_skus(db.session(), limit, offset, q)
    return ok({"items": [x.to_dict() for x in items], "total": total, "limit": limit, "offset": offset})


def create_sku(body: dict):
    s = db.session()
    sku = svc.create_sku(s, body)
    s.commit()
    return ok(sku.to_dict(), 201)


def get_sku(sku_id: int):
    return ok(common.get_sku(db.session(), sku_id).to_dict())


def get_sku_by_identifier(sku_identifier: str):
    return ok(svc.get_by_identifier(db.session(), sku_identifier).to_dict())


def update_sku(sku_id: int, body: dict):
    s = db.session()
    sku = svc.update_sku(s, sku_id, body)
    s.commit()
    return ok(sku.to_dict())


def delete_sku(sku_id: int):
    s = db.session()
    svc.delete_sku(s, sku_id)
    s.commit()
    return no_content()


def get_sku_locations(sku_id: int):
    return ok(svc.locations(db.session(), sku_id))
