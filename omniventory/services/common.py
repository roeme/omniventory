from __future__ import annotations

from sqlalchemy import Integer, Select, func, literal, select
from sqlalchemy.orm import Session

from ..errors import AppError, NotFound
from ..models import Container, ContainerSkuContent, Sku

# Guard for recursive queries in case the data ever contains a cycle
# (the API prevents them, but rows may be written by other tools).
MAX_DEPTH = 1000

containers_t = Container.__table__
skus_t = Sku.__table__
contents_t = ContainerSkuContent.__table__


def get_container(s: Session, container_id: int, exc: type[AppError] = NotFound) -> Container:
    c = s.get(Container, container_id)
    if c is None:
        raise exc(f"Container {container_id} does not exist.", container_id=container_id)
    return c


def get_sku(s: Session, sku_id: int, exc: type[AppError] = NotFound) -> Sku:
    sku = s.get(Sku, sku_id)
    if sku is None:
        raise exc(f"SKU {sku_id} does not exist.", sku_id=sku_id)
    return sku


def paginate(s: Session, stmt: Select, limit: int, offset: int) -> tuple[list, int]:
    total = s.scalar(select(func.count()).select_from(stmt.order_by(None).subquery()))
    items = list(s.scalars(stmt.limit(limit).offset(offset)))
    return items, total


def descendants_cte(root_id: int):
    """CTE (id, name, parent_container_id, depth) of root_id and everything below it."""
    c = containers_t
    base = select(c.c.id, c.c.name, c.c.parent_container_id, literal(0, Integer).label("depth")).where(
        c.c.id == root_id
    )
    cte = base.cte("descendants", recursive=True)
    step = (
        select(c.c.id, c.c.name, c.c.parent_container_id, (cte.c.depth + 1).label("depth"))
        .join(cte, c.c.parent_container_id == cte.c.id)
        .where(cte.c.depth < MAX_DEPTH)
    )
    return cte.union_all(step)


def ancestors_cte(start_id: int):
    """CTE (id, name, parent_container_id, depth) of start_id and every ancestor (depth 0 = start)."""
    c = containers_t
    base = select(c.c.id, c.c.name, c.c.parent_container_id, literal(0, Integer).label("depth")).where(
        c.c.id == start_id
    )
    cte = base.cte("ancestors", recursive=True)
    step = (
        select(c.c.id, c.c.name, c.c.parent_container_id, (cte.c.depth + 1).label("depth"))
        .join(cte, c.c.id == cte.c.parent_container_id)
        .where(cte.c.depth < MAX_DEPTH)
    )
    return cte.union_all(step)


def dialect_insert(s: Session):
    name = s.get_bind().dialect.name
    if name == "sqlite":
        from sqlalchemy.dialects.sqlite import insert
    elif name == "postgresql":
        from sqlalchemy.dialects.postgresql import insert
    else:  # pragma: no cover
        raise RuntimeError(f"Unsupported dialect {name}")
    return insert
