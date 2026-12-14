"""Container contents. Uses Core statements (not ORM objects) for rows in
container_sku_contents so that atomic UPDATE/UPSERTs never fight a stale
identity map."""

from __future__ import annotations

from sqlalchemy import and_, delete, func, select, update
from sqlalchemy.orm import Session

from ..errors import Conflict, NotFound
from .common import contents_t, descendants_cte, dialect_insert, get_container, get_sku, skus_t


def _pk(container_id: int, sku_id: int):
    return and_(contents_t.c.container_id == container_id, contents_t.c.sku_id == sku_id)


def read_count(s: Session, container_id: int, sku_id: int) -> int | None:
    return s.scalar(select(contents_t.c["count"]).where(_pk(container_id, sku_id)))


def _row(container_id: int, sku_id: int, count: int) -> dict:
    return {"container_id": container_id, "sku_id": sku_id, "count": count}


def list_contents(s: Session, container_id: int, recursive: bool = False) -> dict:
    get_container(s, container_id)
    if recursive:
        d = descendants_cte(container_id)
        container_filter = contents_t.c.container_id.in_(select(d.c.id))
    else:
        container_filter = contents_t.c.container_id == container_id
    rows = s.execute(
        select(skus_t.c.id, skus_t.c.sku_identifier, skus_t.c.name, func.sum(contents_t.c["count"]).label("count"))
        .join(skus_t, skus_t.c.id == contents_t.c.sku_id)
        .where(container_filter)
        .group_by(skus_t.c.id, skus_t.c.sku_identifier, skus_t.c.name)
        .order_by(skus_t.c.sku_identifier)
    ).all()
    return {
        "container_id": container_id,
        "recursive": recursive,
        "items": [
            {"sku_id": r.id, "sku_identifier": r.sku_identifier, "name": r.name, "count": int(r.count)} for r in rows
        ],
    }


def get_content(s: Session, container_id: int, sku_id: int) -> dict:
    get_container(s, container_id)
    get_sku(s, sku_id)
    count = read_count(s, container_id, sku_id)
    if count is None:
        raise NotFound(f"Container {container_id} has no slot for SKU {sku_id}.")
    return _row(container_id, sku_id, count)


def set_content(s: Session, container_id: int, sku_id: int, count: int) -> tuple[dict, bool]:
    """Set an absolute count. Returns (row, created)."""
    get_container(s, container_id)
    get_sku(s, sku_id)
    created = read_count(s, container_id, sku_id) is None
    insert = dialect_insert(s)
    stmt = insert(contents_t).values(container_id=container_id, sku_id=sku_id, count=count)
    stmt = stmt.on_conflict_do_update(
        index_elements=[contents_t.c.container_id, contents_t.c.sku_id],
        set_={"count": stmt.excluded["count"]},
    )
    s.execute(stmt)
    return _row(container_id, sku_id, count), created


def add_stock(s: Session, container_id: int, sku_id: int, n: int) -> None:
    """Atomically add n >= 0, creating the slot if needed."""
    insert = dialect_insert(s)
    stmt = insert(contents_t).values(container_id=container_id, sku_id=sku_id, count=n)
    stmt = stmt.on_conflict_do_update(
        index_elements=[contents_t.c.container_id, contents_t.c.sku_id],
        set_={"count": contents_t.c["count"] + n},
    )
    s.execute(stmt)


def remove_stock(s: Session, container_id: int, sku_id: int, n: int) -> None:
    """Atomically subtract n >= 0; 409 if the slot is missing or has fewer than n."""
    result = s.execute(
        update(contents_t)
        .where(_pk(container_id, sku_id), contents_t.c["count"] >= n)
        .values(count=contents_t.c["count"] - n)
    )
    if result.rowcount != 1:
        available = read_count(s, container_id, sku_id) or 0
        raise Conflict(
            f"Insufficient stock of SKU {sku_id} in container {container_id}: requested {n}, available {available}.",
            container_id=container_id,
            sku_id=sku_id,
            requested=n,
            available=available,
        )


def adjust_content(s: Session, container_id: int, sku_id: int, delta: int) -> dict:
    get_container(s, container_id)
    get_sku(s, sku_id)
    if delta >= 0:
        add_stock(s, container_id, sku_id, delta)
    else:
        remove_stock(s, container_id, sku_id, -delta)
    return _row(container_id, sku_id, read_count(s, container_id, sku_id))


def delete_content(s: Session, container_id: int, sku_id: int) -> None:
    current = get_content(s, container_id, sku_id)["count"]
    if current != 0:
        raise Conflict(
            f"Container {container_id} still holds {current} of SKU {sku_id}; move or zero the stock first.",
            count=current,
        )
    s.execute(delete(contents_t).where(_pk(container_id, sku_id)))
