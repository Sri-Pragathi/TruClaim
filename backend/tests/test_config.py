"""Configuration validation and safety tests."""

from __future__ import annotations

import pytest

from app import create_app
from app.config import ConfigurationError


def test_invalid_environment_raises_configuration_error() -> None:
    with pytest.raises(ConfigurationError, match="Unsupported environment"):
        create_app(config_name="invalid_env")


def test_production_without_secret_key_fails_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.delenv("SECRET_KEY", raising=False)
    monkeypatch.setenv("JWT_SECRET_KEY", "strong-test-jwt-secret-for-validation")
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    with pytest.raises(ConfigurationError, match="SECRET_KEY"):
        create_app(config_name="production")


def test_production_without_jwt_secret_key_fails_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_KEY", "strong-test-secret-for-validation")
    monkeypatch.delenv("JWT_SECRET_KEY", raising=False)
    monkeypatch.setenv("DATABASE_URL", "sqlite:///:memory:")
    with pytest.raises(ConfigurationError, match="JWT_SECRET_KEY"):
        create_app(config_name="production")


def test_production_without_database_url_fails_safely(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setenv("SECRET_KEY", "strong-test-secret-for-validation")
    monkeypatch.setenv("JWT_SECRET_KEY", "strong-test-jwt-secret-for-validation")
    monkeypatch.delenv("DATABASE_URL", raising=False)
    with pytest.raises(ConfigurationError, match="DATABASE_URL"):
        create_app(config_name="production")


def test_wildcard_cors_rejected(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("CORS_ORIGINS", "*")
    with pytest.raises(ConfigurationError, match="Wildcard"):
        create_app(config_name="development")
