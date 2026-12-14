from __future__ import annotations

from sqlalchemy import delete, func, select
from sqlalchemy.orm import Session

from ..errors import Conflict, Unprocessable
from ..models import Container, ContainerSkuContent
from .common import ancestors_cte, descendants_cte, get_container, paginate


def list_containers(
    s: Session,
    limit: int,
    offset: int,
    parent_id: int | None = None,
    root: bool | None = None,
    q: str | None = None,
) -> tuple[list[Container], int]:
    if parent_id is not None and root is not None:
        raise Unprocessable("Use either parent_id or root, not both.")
    stmt = select(Container).order_by(Container.id)
    if parent_id is not None:
        stmt = stmt.where(Container.parent_container_id == parent_id)
    if root is True:
        stmt = stmt.where(Container.parent_container_id.is_(None))
    elif root is False:
        stmt = stmt.where(Container.parent_container_id.is_not(None))
    if q:
        stmt = stmt.where(func.lower(Container.name).contains(q.lower(), autoescape=True))
    return paginate(s, stmt, limit, offset)


def children(s: Session, container_id: int) -> list[Container]:
    get_container(s, container_id)
    return list(
        s.scalars(select(Container).where(Container.parent_container_id == container_id).order_by(Container.id))
    )


def detail(s: Session, container_id: int) -> dict:
    c = get_container(s, container_id)
    parent = s.get(Container, c.parent_container_id) if c.parent_container_id is not None else None
    return {
        **c.to_dict(),
        "parent": parent.to_dict() if parent else None,
        "children": [ch.to_dict() for ch in children(s, container_id)],
    }


def create_container(s: Session, data: dict) -> Container:
    parent_id = data.get("parent_container_id")
    if parent_id is not None:
        get_container(s, parent_id, exc=Unprocessable)
    c = Container(name=data["name"], parent_container_id=parent_id)
    s.add(c)
    s.flush()
    return c


def update_container(s: Session, container_id: int, data: dict) -> Container:
    c = get_container(s, container_id)
    if "parent_container_id" in data:
        new_parent = data["parent_container_id"]
        if new_parent is not None:
            get_container(s, new_parent, exc=Unprocessable)
            _ensure_no_cycle(s, container_id, new_parent)
        c.parent_container_id = new_parent
    if "name" in data:
        c.name = data["name"]
    s.flush()
    return c


def _ensure_no_cycle(s: Session, container_id: int, new_parent_id: int) -> None:
    """Moving container_id under new_parent_id is a cycle iff container_id is
    new_parent_id itself or one of its ancestors."""
    if container_id == new_parent_id:
        raise Unprocessable("A container cannot be its own parent.")
    anc = ancestors_cte(new_parent_id)
    if s.scalar(select(anc.c.id).where(anc.c.id == container_id).limit(1)) is not None:
        raise Unprocessable(
            f"Cannot move container {container_id} into {new_parent_id}: "
            f"{new_parent_id} is inside {container_id}.",
        )


def delete_container(s: Session, container_id: int) -> None:
    c = get_container(s, container_id)
    child_ids = list(
        s.scalars(select(Container.id).where(Container.parent_container_id == container_id).order_by(Container.id))
    )
    stocked = list(
        s.scalars(
            select(ContainerSkuContent.sku_id)
            .where(ContainerSkuContent.container_id == container_id, ContainerSkuContent.count > 0)
            .order_by(ContainerSkuContent.sku_id)
        )
    )
    if child_ids or stocked:
        reasons = []
        if child_ids:
            reasons.append(f"{len(child_ids)} child container(s)")
        if stocked:
            reasons.append(f"{len(stocked)} stocked SKU(s)")
        raise Conflict(
            f"Container {container_id} is not empty: it holds {' and '.join(reasons)}. Move them elsewhere first.",
            child_container_ids=child_ids,
            non_empty_sku_ids=stocked,
        )
    # Only zero-count slots remain; drop them, then the container.
    s.execute(delete(ContainerSkuContent).where(ContainerSkuContent.container_id == container_id))
    s.delete(c)
    s.flush()


def tree(s: Session, container_id: int) -> dict:
    get_container(s, container_id)
    d = descendants_cte(container_id)
    rows = s.execute(select(d.c.id, d.c.name, d.c.parent_container_id).order_by(d.c.depth, d.c.id)).all()
    nodes = {r.id: {"id": r.id, "name": r.name, "parent_container_id": r.parent_container_id, "children": []} for r in rows}
    for r in rows:
        if r.id != container_id and r.parent_container_id in nodes:
            nodes[r.parent_container_id]["children"].append(nodes[r.id])
    return nodes[container_id]


def path(s: Session, container_id: int) -> list[dict]:
    get_container(s, container_id)
    a = ancestors_cte(container_id)
    rows = s.execute(select(a.c.id, a.c.name, a.c.parent_container_id).order_by(a.c.depth.desc())).all()
    return [{"id": r.id, "name": r.name, "parent_container_id": r.parent_container_id} for r in rows]
