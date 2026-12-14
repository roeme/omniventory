"""ORM mapping of the tables defined in schema_*.sql.

These classes only mirror the schema; tables are created from the .sql files
(see omniventory.db.create_schema), never via metadata.create_all().
"""

from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column


class Base(DeclarativeBase):
    pass


class Sku(Base):
    __tablename__ = "skus"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    description: Mapped[str | None] = mapped_column(Text)
    sku_identifier: Mapped[str] = mapped_column(String(100), unique=True)
    picture: Mapped[str | None] = mapped_column(Text)

    def to_dict(self) -> dict:
        return {
            "id": self.id,
            "name": self.name,
            "description": self.description,
            "sku_identifier": self.sku_identifier,
            "picture": self.picture,
        }


class Container(Base):
    __tablename__ = "containers"

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    name: Mapped[str] = mapped_column(String(255))
    parent_container_id: Mapped[int | None] = mapped_column(ForeignKey("containers.id"))

    def to_dict(self) -> dict:
        return {"id": self.id, "name": self.name, "parent_container_id": self.parent_container_id}


class ContainerSkuContent(Base):
    __tablename__ = "container_sku_contents"

    container_id: Mapped[int] = mapped_column(ForeignKey("containers.id"), primary_key=True)
    sku_id: Mapped[int] = mapped_column(ForeignKey("skus.id"), primary_key=True)
    count: Mapped[int] = mapped_column(Integer)

    def to_dict(self) -> dict:
        return {"container_id": self.container_id, "sku_id": self.sku_id, "count": self.count}
