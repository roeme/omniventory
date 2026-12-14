"""Omniventory REST API (Connexion 3 + Flask + SQLAlchemy)."""

from __future__ import annotations

import warnings
from pathlib import Path

# Connexion imports starlette.testclient at module load, which warns on every
# server start. Not actionable on our side.
warnings.filterwarnings("ignore", message="Using `httpx` with `starlette.testclient` is deprecated")

import connexion  # noqa: E402
from connexion.options import SwaggerUIOptions  # noqa: E402

from . import db, errors  # noqa: E402
from .config import Settings  # noqa: E402

SPEC_DIR = Path(__file__).resolve().parent / "openapi"


def create_app(settings: Settings | None = None) -> connexion.FlaskApp:
    settings = settings or Settings.from_env()

    cnx_app = connexion.FlaskApp(
        __name__,
        specification_dir=SPEC_DIR,
        validate_responses=settings.validate_responses,
        swagger_ui_options=SwaggerUIOptions(swagger_ui=settings.swagger_ui),
    )
    cnx_app.add_api(
        "omniventory.yaml",
        base_path=settings.api_prefix,
        strict_validation=True,  # unknown query params -> 400
    )

    flask_app = cnx_app.app
    flask_app.config["OMNIVENTORY_SETTINGS"] = settings
    engine = db.make_engine(settings.database_url, echo=settings.sql_echo)
    flask_app.config["OMNIVENTORY_ENGINE"] = engine
    db.init_app(flask_app, engine)
    errors.register(flask_app)

    return cnx_app
