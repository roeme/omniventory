from __future__ import annotations

from .. import db
from . import no_content, ok
from ..services import containers as svc


def list_containers(
    limit: int = 50,
    offset: int = 0,
    parent_id: int | None = None,
    root: bool | None = None,
    q: str | None = None,
):
    items, total = svc.list_containers(db.session(), limit, offset, parent_id=parent_id, root=root, q=q)
    return ok({"items": [x.to_dict() for x in items], "total": total, "limit": limit, "offset": offset})


def create_container(body: dict):
    s = db.session()
    c = svc.create_container(s, body)
    s.commit()
    return ok(c.to_dict(), 201)


def get_container(container_id: int):
    return ok(svc.detail(db.session(), container_id))


def update_container(container_id: int, body: dict):
    s = db.session()
    c = svc.update_container(s, container_id, body)
    s.commit()
    return ok(c.to_dict())


def delete_container(container_id: int):
    s = db.session()
    svc.delete_container(s, container_id)
    s.commit()
    return no_content()


def get_children(container_id: int):
    return ok([c.to_dict() for c in svc.children(db.session(), container_id)])


def get_tree(container_id: int):
    return ok(svc.tree(db.session(), container_id))


def get_path(container_id: int):
    return ok(svc.path(db.session(), container_id))
