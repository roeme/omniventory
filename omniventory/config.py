"""Configuration, read from environment variables."""

from __future__ import annotations

import os
from dataclasses import dataclass


def _bool(value: str | None, default: bool) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


@dataclass(frozen=True)
class Settings:
    # sqlite:///./omniventory.db  or  postgresql+psycopg://user:pass@host/dbname
    database_url: str = "sqlite:///./omniventory.db"
    # Path prefix the API is mounted under.
    api_prefix: str = "/api/v1"
    # Validate every response against the OpenAPI spec (useful in dev/tests, costs CPU).
    validate_responses: bool = False
    # Serve Swagger UI at <api_prefix>/ui
    swagger_ui: bool = True
    # Log SQL statements.
    sql_echo: bool = False

    @classmethod
    def from_env(cls) -> "Settings":
        return cls(
            database_url=os.environ.get("DATABASE_URL", cls.database_url),
            api_prefix=os.environ.get("API_PREFIX", cls.api_prefix).rstrip("/"),
            validate_responses=_bool(os.environ.get("VALIDATE_RESPONSES"), cls.validate_responses),
            swagger_ui=_bool(os.environ.get("SWAGGER_UI"), cls.swagger_ui),
            sql_echo=_bool(os.environ.get("SQL_ECHO"), cls.sql_echo),
        )
