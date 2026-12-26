"""Centralized, safe JSON error handlers for the Flask API."""

from __future__ import annotations

from flask import Flask, Response, jsonify
from werkzeug.exceptions import HTTPException


def _error_response(code: int, error: str, message: str) -> tuple[Response, int]:
    return (
        jsonify(
            {
                "status": "error",
                "error": error,
                "message": message,
            }
        ),
        code,
    )


def register_error_handlers(app: Flask) -> None:
    """Register centralized HTTP and unexpected exception handlers."""

    @app.errorhandler(400)
    def handle_bad_request(_exc: HTTPException) -> tuple[Response, int]:
        return _error_response(400, "bad_request", "Invalid request payload or parameters.")

    @app.errorhandler(404)
    def handle_not_found(_exc: HTTPException) -> tuple[Response, int]:
        return _error_response(404, "not_found", "The requested resource was not found.")

    @app.errorhandler(405)
    def handle_method_not_allowed(_exc: HTTPException) -> tuple[Response, int]:
        return _error_response(405, "method_not_allowed", "HTTP method not allowed.")

    @app.errorhandler(Exception)
    def handle_unexpected_error(exc: Exception) -> tuple[Response, int]:
        if isinstance(exc, HTTPException):
            return _error_response(
                exc.code or 500,
                exc.name.lower().replace(" ", "_"),
                exc.description or "Request error.",
            )
        app.logger.exception("Unhandled server exception")
        return _error_response(
            500,
            "internal_server_error",
            "An unexpected internal error occurred.",
        )
