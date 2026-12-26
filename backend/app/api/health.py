"""Health and readiness endpoints for TruClaim API v1."""

from __future__ import annotations

from flask import Blueprint, Response, current_app, jsonify
from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from app.extensions import db

health_bp = Blueprint("health", __name__)


def _check_database() -> bool:
    """Verify database connectivity with a lightweight read query."""
    try:
        db.session.execute(text("SELECT 1"))
        return True
    except SQLAlchemyError:
        current_app.logger.warning("Database connectivity check failed")
        return False


@health_bp.get("/health")
def health_status() -> tuple[Response, int]:
    """Return application health, API version, database status, and environment."""
    db_connected = _check_database()
    status_text = "ok" if db_connected else "degraded"
    payload = {
        "status": status_text,
        "api_version": current_app.config.get("API_VERSION", "v1"),
        "database": "connected" if db_connected else "disconnected",
        "environment": current_app.config.get("ENV_NAME", "unknown"),
    }
    return jsonify(payload), (200 if db_connected else 503)


@health_bp.get("/health/ready")
def readiness_status() -> tuple[Response, int]:
    """Return readiness only when core app components and database are functioning."""
    db_ready = _check_database()
    if not db_ready:
        return (
            jsonify(
                {
                    "status": "not_ready",
                    "api_version": current_app.config.get("API_VERSION", "v1"),
                    "database": "disconnected",
                    "environment": current_app.config.get("ENV_NAME", "unknown"),
                }
            ),
            503,
        )

    return (
        jsonify(
            {
                "status": "ready",
                "api_version": current_app.config.get("API_VERSION", "v1"),
                "database": "connected",
                "environment": current_app.config.get("ENV_NAME", "unknown"),
            }
        ),
        200,
    )
