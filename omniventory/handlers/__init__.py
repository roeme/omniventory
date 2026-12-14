"""Connexion view functions, bound via operationId in openapi/omniventory.yaml.

Each handler: take validated params, call a service, commit, serialize.
"""

from flask import Response

JSON = {"Content-Type": "application/json"}


class _EmptyResponse(Response):
    default_mimetype = None  # no Content-Type header on bodiless responses


def ok(body, status: int = 200):
    # Operations declare both application/json (success) and
    # application/problem+json (errors), so Connexion needs to be told which
    # content type a successful response uses.
    return body, status, JSON


def no_content():
    return _EmptyResponse(status=204)
