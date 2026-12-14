"""Engine creation, per-request sessions and schema bootstrap."""

from __future__ import annotations

from pathlib import Path

from flask import current_app, g
from sqlalchemy import Engine, create_engine, event, text
from sqlalchemy.orm import Session, sessionmaker

SCHEMA_DIR = Path(__file__).resolve().parent.parent
SCHEMA_FILES = {
    "sqlite": SCHEMA_DIR / "schema_sqlite.sql",
    "postgresql": SCHEMA_DIR / "schema_postgres.sql",
}
# Reverse dependency order, for dropping.
TABLES = ("container_sku_contents", "containers", "skus")

_EXT_KEY = "omniventory_sessionmaker"


def make_engine(url: str, echo: bool = False) -> Engine:
    kwargs: dict = {"echo": echo, "future": True}
    if url.startswith("sqlite"):
        # Flask views run in a thread pool under Connexion/ASGI.
        kwargs["connect_args"] = {"check_same_thread": False}
    else:
        kwargs["pool_pre_ping"] = True

    engine = create_engine(url, **kwargs)

    if engine.dialect.name == "sqlite":

        @event.listens_for(engine, "connect")
        def _sqlite_pragmas(dbapi_conn, _record):  # pragma: no cover - trivial
            # FK enforcement is off by default in SQLite and is per connection.
            cur = dbapi_conn.cursor()
            cur.execute("PRAGMA foreign_keys = ON")
            cur.close()

    return engine


def init_app(flask_app, engine: Engine) -> None:
    flask_app.extensions[_EXT_KEY] = sessionmaker(bind=engine, expire_on_commit=False)

    @flask_app.teardown_appcontext
    def _close_session(exc):
        session: Session | None = g.pop("db_session", None)
        if session is not None:
            if exc is not None:
                session.rollback()
            session.close()


def session() -> Session:
    """The request-scoped session. Handlers commit explicitly."""
    if "db_session" not in g:
        g.db_session = current_app.extensions[_EXT_KEY]()
    return g.db_session


def schema_file_for(engine: Engine) -> Path:
    try:
        return SCHEMA_FILES[engine.dialect.name]
    except KeyError:
        raise RuntimeError(f"Unsupported database dialect: {engine.dialect.name}") from None


def create_schema(engine: Engine) -> None:
    """Create tables by running the dialect's .sql file (the source of truth)."""
    sql = schema_file_for(engine).read_text()
    raw = engine.raw_connection()
    try:
        if engine.dialect.name == "sqlite":
            raw.driver_connection.executescript(sql)
        else:
            with raw.cursor() as cur:
                cur.execute(sql)
        raw.commit()
    finally:
        raw.close()


def drop_schema(engine: Engine) -> None:
    with engine.begin() as conn:
        for table in TABLES:
            suffix = " CASCADE" if engine.dialect.name == "postgresql" else ""
            conn.execute(text(f"DROP TABLE IF EXISTS {table}{suffix}"))
