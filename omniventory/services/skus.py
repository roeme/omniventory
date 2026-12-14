from __future__ import annotations

from sqlalchemy import delete, func, or_, select
from sqlalchemy.orm import Session

from ..errors import Conflict, NotFound
from ..models import Container, ContainerSkuContent, Sku
from .common import get_sku, paginate

FIELDS = ("name", "description", "sku_identifier", "picture")


def list_skus(s: Session, limit: int, offset: int, q: str | None = None) -> tuple[list[Sku], int]:
    stmt = select(Sku).order_by(Sku.id)
    if q:
        needle = q.lower()
        stmt = stmt.where(
            or_(
                func.lower(Sku.name).contains(needle, autoescape=True),
                func.lower(Sku.sku_identifier).contains(needle, autoescape=True),
            )
        )
    return paginate(s, stmt, limit, offset)


def get_by_identifier(s: Session, sku_identifier: str) -> Sku:
    sku = s.scalar(select(Sku).where(Sku.sku_identifier == sku_identifier))
    if sku is None:
        raise NotFound(f"No SKU with sku_identifier {sku_identifier!r}.")
    return sku


def _ensure_identifier_free(s: Session, sku_identifier: str, except_id: int | None = None) -> None:
    stmt = select(Sku.id).where(Sku.sku_identifier == sku_identifier)
    if except_id is not None:
        stmt = stmt.where(Sku.id != except_id)
    existing = s.scalar(stmt)
    if existing is not None:
        raise Conflict(
            f"sku_identifier {sku_identifier!r} is already used by SKU {existing}.",
            existing_sku_id=existing,
        )


def create_sku(s: Session, data: dict) -> Sku:
    _ensure_identifier_free(s, data["sku_identifier"])
    sku = Sku(**{k: data.get(k) for k in FIELDS})
    s.add(sku)
    s.flush()
    return sku


def update_sku(s: Session, sku_id: int, data: dict) -> Sku:
    sku = get_sku(s, sku_id)
    if "sku_identifier" in data and data["sku_identifier"] != sku.sku_identifier:
        _ensure_identifier_free(s, data["sku_identifier"], except_id=sku_id)
    for key in FIELDS:
        if key in data:
            setattr(sku, key, data[key])
    s.flush()
    return sku


def delete_sku(s: Session, sku_id: int) -> None:
    sku = get_sku(s, sku_id)
    holding = list(
        s.scalars(
            select(ContainerSkuContent.container_id)
            .where(ContainerSkuContent.sku_id == sku_id, ContainerSkuContent.count > 0)
            .order_by(ContainerSkuContent.container_id)
        )
    )
    if holding:
        raise Conflict(
            f"SKU {sku_id} is still stocked in {len(holding)} container(s); move or zero the stock first.",
            container_ids=holding,
        )
    s.execute(delete(ContainerSkuContent).where(ContainerSkuContent.sku_id == sku_id))
    s.delete(sku)
    s.flush()


def locations(s: Session, sku_id: int) -> dict:
    get_sku(s, sku_id)
    rows = s.execute(
        select(Container.id, Container.name, ContainerSkuContent.count)
        .join(ContainerSkuContent, ContainerSkuContent.container_id == Container.id)
        .where(ContainerSkuContent.sku_id == sku_id)
        .order_by(Container.id)
    ).all()
    return {
        "sku_id": sku_id,
        "total": sum(r.count for r in rows),
        "locations": [{"container_id": r.id, "container_name": r.name, "count": r.count} for r in rows],
    }
