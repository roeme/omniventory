"""Domain errors and their mapping to RFC 7807 problem+json responses.

Domain errors are deliberately *not* werkzeug HTTPExceptions: Connexion's
FlaskApp re-raises those as plain Starlette errors and would drop our
problem details. Instead they are handled by a Flask error handler.
"""

from __future__ import annotations

import json
import logging

from flask import Response
from sqlalchemy.exc import IntegrityError

log = logging.getLogger(__name__)


class AppError(Exception):
    status = 500
    title = "Internal Server Error"

    def __init__(self, detail: str, **ext):
        super().__init__(detail)
        self.detail = detail
        self.ext = ext


class NotFound(AppError):
    status = 404
    title = "Not Found"


class Conflict(AppError):
    status = 409
    title = "Conflict"


class Unprocessable(AppError):
    status = 422
    title = "Unprocessable Content"


def problem_response(status: int, title: str, detail: str, **ext) -> Response:
    body = {"type": "about:blank", "title": title, "status": status, "detail": detail, **ext}
    return Response(json.dumps(body), status=status, mimetype="application/problem+json")


def register(flask_app) -> None:
    @flask_app.errorhandler(AppError)
    def _app_error(exc: AppError):
        return problem_response(exc.status, exc.title, exc.detail, **exc.ext)

    @flask_app.errorhandler(IntegrityError)
    def _integrity_error(exc: IntegrityError):
        # Fallback for races the service layer couldn't pre-check
        # (e.g. two concurrent inserts of the same sku_identifier).
        log.info("IntegrityError mapped to 409: %s", exc.orig)
        return problem_response(409, "Conflict", "The request conflicts with the current state of the data.")
