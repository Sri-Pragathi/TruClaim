"""Environment-based configuration and validation for TruClaim."""

from __future__ import annotations

import os
from pathlib import Path
from typing import Any


BASE_DIR = Path(__file__).resolve().parents[2]
REPO_ROOT = BASE_DIR.parent
DEFAULT_DATA_DIR = REPO_ROOT / "data"


class ConfigurationError(ValueError):
    """Raised when required application configuration is missing or invalid."""


def _parse_cors_origins(raw_origins: str | None) -> list[str]:
    if not raw_origins or not raw_origins.strip():
        return ["http://localhost:5173"]
    origins = [origin.strip() for origin in raw_origins.split(",") if origin.strip()]
    if not origins:
        raise ConfigurationError("CORS_ORIGINS must contain at least one valid origin.")
    for origin in origins:
        if origin == "*":
            raise ConfigurationError("Wildcard '*' is not permitted in CORS_ORIGINS.")
        if not (origin.startswith("http://") or origin.startswith("https://")):
            raise ConfigurationError(f"Invalid CORS origin format: {origin}")
    return origins


def _default_sqlite_uri(filename: str) -> str:
    DEFAULT_DATA_DIR.mkdir(parents=True, exist_ok=True)
    db_path = (DEFAULT_DATA_DIR / filename).resolve()
    return f"sqlite:///{db_path.as_posix()}"


def _resolve_database_uri(raw_uri: str | None, fallback_filename: str) -> str:
    if not raw_uri or not raw_uri.strip():
        return _default_sqlite_uri(fallback_filename)
    uri = raw_uri.strip()
    if uri.startswith("sqlite:///"):
        raw_path = uri.removeprefix("sqlite:///")
        if raw_path != ":memory:":
            candidate = Path(raw_path)
            if not candidate.is_absolute():
                candidate = (BASE_DIR / candidate).resolve()
            candidate.parent.mkdir(parents=True, exist_ok=True)
            return f"sqlite:///{candidate.as_posix()}"
    return uri


class BaseConfig:
    """Base configuration shared across environments."""

    API_VERSION = "v1"
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    JSON_SORT_KEYS = False
    TESTING = False
    DEBUG = False


class DevelopmentConfig(BaseConfig):
    """Local development configuration using SQLite outside source directories."""

    ENV_NAME = "development"
    DEBUG = True

    def __init__(self) -> None:
        self.SECRET_KEY = os.getenv("SECRET_KEY", "truclaim-local-dev-only-key")
        if not self.SECRET_KEY or not self.SECRET_KEY.strip():
            raise ConfigurationError("SECRET_KEY cannot be empty.")
        self.SQLALCHEMY_DATABASE_URI = _resolve_database_uri(
            os.getenv("DATABASE_URL"), "truclaim_dev.db"
        )
        self.CORS_ORIGINS = _parse_cors_origins(os.getenv("CORS_ORIGINS"))


class TestingConfig(BaseConfig):
    """Automated testing configuration."""

    ENV_NAME = "testing"
    TESTING = True
    DEBUG = False

    def __init__(self) -> None:
        self.SECRET_KEY = "truclaim-test-suite-key"
        self.SQLALCHEMY_DATABASE_URI = os.getenv(
            "TEST_DATABASE_URL", "sqlite:///:memory:"
        )
        self.CORS_ORIGINS = ["http://localhost:5173"]


class ProductionConfig(BaseConfig):
    """Production configuration requiring explicit environment variables."""

    ENV_NAME = "production"
    DEBUG = False

    def __init__(self) -> None:
        secret = os.getenv("SECRET_KEY", "").strip()
        if not secret or secret == "replace-with-local-dev-secret-key":
            raise ConfigurationError(
                "A strong SECRET_KEY environment variable is required in production."
            )
        db_url = os.getenv("DATABASE_URL", "").strip()
        if not db_url:
            raise ConfigurationError(
                "DATABASE_URL environment variable is required in production."
            )
        self.SECRET_KEY = secret
        self.SQLALCHEMY_DATABASE_URI = db_url
        self.CORS_ORIGINS = _parse_cors_origins(os.getenv("CORS_ORIGINS"))


CONFIG_MAP: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "testing": TestingConfig,
    "production": ProductionConfig,
}


def load_config(
    config_name: str | None = None,
    overrides: dict[str, Any] | None = None,
) -> dict[str, Any]:
    """Load and validate environment configuration."""
    env = (config_name or os.getenv("FLASK_ENV", "development")).strip().lower()
    if env not in CONFIG_MAP:
        raise ConfigurationError(
            f"Unsupported environment '{env}'. Expected one of: {', '.join(CONFIG_MAP)}."
        )

    cfg_obj = CONFIG_MAP[env]()
    config_dict: dict[str, Any] = {
        key: getattr(cfg_obj, key)
        for key in dir(cfg_obj)
        if key.isupper()
    }

    if overrides:
        config_dict.update(overrides)

    if not config_dict.get("SECRET_KEY"):
        raise ConfigurationError("SECRET_KEY must be configured.")
    if not config_dict.get("SQLALCHEMY_DATABASE_URI"):
        raise ConfigurationError("SQLALCHEMY_DATABASE_URI must be configured.")

    return config_dict
