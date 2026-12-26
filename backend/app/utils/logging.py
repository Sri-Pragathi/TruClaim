"""Structured logging configuration for TruClaim."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
from typing import Any

from flask import Flask


class StructuredFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": record.getMessage(),
        }
        if hasattr(record, "request_method"):
            payload["method"] = record.request_method
        if hasattr(record, "request_path"):
            payload["path"] = record.request_path
        if hasattr(record, "status_code"):
            payload["status_code"] = record.status_code
        return json.dumps(payload, ensure_ascii=True)


def configure_logging(app: Flask) -> None:
    """Attach structured logging handler to the Flask application."""
    handler = logging.StreamHandler()
    handler.setFormatter(StructuredFormatter())

    app.logger.handlers.clear()
    app.logger.addHandler(handler)
    app.logger.setLevel(logging.INFO if not app.config.get("DEBUG") else logging.DEBUG)
    app.logger.propagate = False
