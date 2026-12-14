from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from ..errors import Unprocessable
from .common import contents_t, get_container, get_sku
from .contents import add_stock, read_count, remove_stock


def transfer(
    s: Session,
    from_container_id: int,
    to_container_id: int,
    sku_id: int | None = None,
    count: int | None = None,
) -> dict:
    """Move stock between containers. All-or-nothing: the caller commits only
    if this returns, and any raised error leaves the transaction uncommitted."""
    if from_container_id == to_container_id:
        raise Unprocessable("Source and destination container are the same.")
    if count is not None and sku_id is None:
        raise Unprocessable("count requires sku_id.")
    get_container(s, from_container_id, exc=Unprocessable)
    get_container(s, to_container_id, exc=Unprocessable)

    if sku_id is not None:
        get_sku(s, sku_id, exc=Unprocessable)
        n = count if count is not None else (read_count(s, from_container_id, sku_id) or 0)
        plan = [(sku_id, n)]
    else:
        plan = [
            (row.sku_id, row.count)
            for row in s.execute(
                select(contents_t.c.sku_id, contents_t.c["count"])
                .where(contents_t.c.container_id == from_container_id, contents_t.c["count"] > 0)
                .order_by(contents_t.c.sku_id)
            )
        ]

    moved = []
    for sid, n in plan:
        if n == 0:
            continue
        remove_stock(s, from_container_id, sid, n)
        add_stock(s, to_container_id, sid, n)
        moved.append({"sku_id": sid, "count": n})

    return {"from_container_id": from_container_id, "to_container_id": to_container_id, "moved": moved}
