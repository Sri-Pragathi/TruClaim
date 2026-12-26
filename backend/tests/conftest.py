"""Pytest fixtures for TruClaim backend foundation tests."""

from __future__ import annotations

import pytest
from flask import Flask
from flask.testing import FlaskClient

from app import create_app
from app.extensions import db


@pytest.fixture()
def app() -> Flask:
    """Create a fresh Flask app configured with an in-memory SQLite database."""
    test_app = create_app(config_name="testing")
    with test_app.app_context():
        db.create_all()
        yield test_app
        db.session.remove()
        db.drop_all()


@pytest.fixture()
def client(app: Flask) -> FlaskClient:
    """Return a Flask test client."""
    return app.test_client()
