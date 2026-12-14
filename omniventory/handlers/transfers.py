from __future__ import annotations

from .. import db
from . import no_content, ok
from ..services import transfers as svc


def create_transfer(body: dict):
    s = db.session()
    result = svc.transfer(
        s,
        from_container_id=body["from_container_id"],
        to_container_id=body["to_container_id"],
        sku_id=body.get("sku_id"),
        count=body.get("count"),
    )
    s.commit()
    return ok(result)
