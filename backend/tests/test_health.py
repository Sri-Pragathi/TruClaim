"""Health, readiness, database connectivity, and error handling tests."""

from __future__ import annotations

from flask import Flask
from flask.testing import FlaskClient
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db
from app.models import SystemProbe


def test_app_starts_in_testing_mode(app: Flask) -> None:
    assert app is not None
    assert app.config["TESTING"] is True
    assert app.config["ENV_NAME"] == "testing"


def test_health_endpoint_returns_expected_payload(client: FlaskClient) -> None:
    response = client.get("/api/v1/health")
    assert response.status_code == 200
    data = response.get_json()
    assert data == {
        "status": "ok",
        "api_version": "v1",
        "database": "connected",
        "environment": "testing",
    }


def test_readiness_endpoint_succeeds_when_db_connected(client: FlaskClient) -> None:
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 200
    data = response.get_json()
    assert data == {
        "status": "ready",
        "api_version": "v1",
        "database": "connected",
        "environment": "testing",
    }


def test_readiness_returns_503_when_db_fails(
    client: FlaskClient, monkeypatch: object
) -> None:
    def _broken_execute(*_args: object, **_kwargs: object) -> None:
        raise SQLAlchemyError("simulated connection failure")

    monkeypatch.setattr(db.session, "execute", _broken_execute)  # type: ignore[attr-defined]
    response = client.get("/api/v1/health/ready")
    assert response.status_code == 503
    data = response.get_json()
    assert data["status"] == "not_ready"
    assert data["database"] == "disconnected"
    assert "simulated connection failure" not in str(data)


def test_sqlite_foreign_keys_enabled_and_probe_persists(app: Flask) -> None:
    with app.app_context():
        fk_status = db.session.execute(text("PRAGMA foreign_keys")).scalar()
        assert fk_status == 1

        probe = SystemProbe(probe_key="phase1_init")
        db.session.add(probe)
        db.session.commit()

        saved = SystemProbe.query.filter_by(probe_key="phase1_init").first()
        assert saved is not None
        assert saved.probe_key == "phase1_init"


def test_invalid_route_returns_404_json(client: FlaskClient) -> None:
    response = client.get("/api/v1/nonexistent")
    assert response.status_code == 404
    data = response.get_json()
    assert data["status"] == "error"
    assert data["error"] == "not_found"


def test_invalid_method_returns_405_json(client: FlaskClient) -> None:
    response = client.post("/api/v1/health")
    assert response.status_code == 405
    data = response.get_json()
    assert data["status"] == "error"
    assert data["error"] == "method_not_allowed"
