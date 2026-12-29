"""Structured logging configuration for TruClaim."""

from __future__ import annotations

import json
import logging
from datetime import datetime, timezone
import re
from typing import Any

from flask import Flask

_SECRET_PATTERNS = (
    (re.compile(r"(?i)(bearer\s+)[A-Za-z0-9\-._~+/]+=*"), r"\1[REDACTED]"),
    (re.compile(r"AIza[0-9A-Za-z\-_]{20,}"), "[REDACTED_API_KEY]"),
    (re.compile(r"(?i)(password|secret_key|jwt_secret|api_key)\s*[=:]\s*\S+"), r"\1=[REDACTED]"),
)


def _redact_secrets(text: str) -> str:
    cleaned = text
    for pattern, repl in _SECRET_PATTERNS:
        cleaned = pattern.sub(repl, cleaned)
    return cleaned


class StructuredFormatter(logging.Formatter):
    """Formats log records as single-line structured JSON."""

    def format(self, record: logging.LogRecord) -> str:
        payload: dict[str, Any] = {
            "timestamp": datetime.now(timezone.utc).isoformat(),
            "level": record.levelname,
            "logger": record.name,
            "message": _redact_secrets(record.getMessage()),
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
