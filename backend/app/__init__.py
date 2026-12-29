"""TruClaim Flask application factory."""

from __future__ import annotations

import os
from typing import Any

from dotenv import load_dotenv
from flask import Flask
from flask_cors import CORS

from app.api import api_v1_bp
from app.config import load_config
from app.extensions import db, migrate
from app.utils.errors import register_error_handlers
from app.utils.logging import configure_logging


def create_app(
    config_name: str | None = None,
    config_overrides: dict[str, Any] | None = None,
) -> Flask:
    """Create and configure a TruClaim Flask application instance."""
    if not os.getenv("PYTEST_CURRENT_TEST"):
        load_dotenv()

    flask_app = Flask(__name__)
    loaded_config = load_config(config_name=config_name, overrides=config_overrides)
    flask_app.config.from_mapping(loaded_config)

    configure_logging(flask_app)

    db.init_app(flask_app)
    migrate.init_app(flask_app, db)

    # Import models so Alembic/Flask-Migrate discovers metadata.
    import app.models  # noqa: F401

    CORS(
        flask_app,
        resources={r"/api/*": {"origins": flask_app.config.get("CORS_ORIGINS", [])}},
        supports_credentials=False,
    )

    flask_app.register_blueprint(api_v1_bp)
    register_error_handlers(flask_app)

    @flask_app.after_request
    def _apply_security_headers(response):
        response.headers.setdefault("X-Content-Type-Options", "nosniff")
        response.headers.setdefault("X-Frame-Options", "DENY")
        response.headers.setdefault("Referrer-Policy", "strict-origin-when-cross-origin")
        response.headers.setdefault(
            "Permissions-Policy", "geolocation=(), microphone=(), camera=()"
        )
        response.headers.setdefault("Content-Security-Policy", "default-src 'none'; frame-ancestors 'none'")
        if response.mimetype != "text/event-stream":
            response.headers.setdefault("Cache-Control", "no-store")
        return response

    flask_app.logger.info(
        "TruClaim API initialized (env=%s, api_version=%s)",
        flask_app.config.get("ENV_NAME"),
        flask_app.config.get("API_VERSION"),
    )
    return flask_app
