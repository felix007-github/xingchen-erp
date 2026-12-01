"""Multi-environment configuration classes (Dev / Test / Prod)."""

from __future__ import annotations

import os
from datetime import timedelta


def _as_bool(value: str | None, default: bool = False) -> bool:
    if value is None:
        return default
    return value.strip().lower() in {"1", "true", "yes", "on"}


class BaseConfig:
    """Shared base configuration."""

    APP_NAME = "xing_chen_bio_backend"
    SECRET_KEY = os.getenv("SECRET_KEY", "dev-secret-key-change-me")
    ALLOW_TENANT_BOOTSTRAP = _as_bool(os.getenv("ALLOW_TENANT_BOOTSTRAP"), False)
    BOOTSTRAP_SECRET = os.getenv("BOOTSTRAP_SECRET", "")
    JSON_AS_ASCII = False
    JSON_SORT_KEYS = False

    # SQLAlchemy
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "mysql+pymysql://root:xingchen123@127.0.0.1:3306/xing_chen_bio?charset=utf8mb4",
    )
    SQLALCHEMY_TRACK_MODIFICATIONS = False
    SQLALCHEMY_ECHO = _as_bool(os.getenv("SQLALCHEMY_ECHO"), False)
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
    }
    SLOW_QUERY_THRESHOLD_MS = int(os.getenv("SLOW_QUERY_THRESHOLD_MS", "500"))

    # JWT
    JWT_SECRET_KEY = os.getenv(
        "JWT_SECRET_KEY",
        "dev-jwt-secret-key-change-in-production-32bytes!",
    )
    JWT_ACCESS_TOKEN_EXPIRES = timedelta(
        minutes=int(os.getenv("JWT_ACCESS_TOKEN_EXPIRES_MINUTES", "120"))
    )
    JWT_REFRESH_TOKEN_EXPIRES = timedelta(
        days=int(os.getenv("JWT_REFRESH_TOKEN_EXPIRES_DAYS", "7"))
    )
    JWT_TOKEN_LOCATION = ["headers"]
    JWT_HEADER_NAME = "Authorization"
    JWT_HEADER_TYPE = "Bearer"

    # Redis & Celery
    REDIS_URL = os.getenv("REDIS_URL", "redis://127.0.0.1:6379/0")
    CELERY_BROKER_URL = os.getenv("CELERY_BROKER_URL", "redis://127.0.0.1:6379/1")
    CELERY_RESULT_BACKEND = os.getenv("CELERY_RESULT_BACKEND", "redis://127.0.0.1:6379/2")

    # CORS
    CORS_ORIGINS = os.getenv("CORS_ORIGINS", "*")

    # Logging
    LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO")
    LOG_DIR = os.getenv("LOG_DIR", "logs")
    LOG_TO_FILE = True

    # Integrations
    OSS_PROVIDER = os.getenv("OSS_PROVIDER", "minio")
    OSS_ENDPOINT = os.getenv("OSS_ENDPOINT", "http://127.0.0.1:9000")
    OSS_BUCKET = os.getenv("OSS_BUCKET", "xingchen-bio-docs")
    OSS_ACCESS_KEY = os.getenv("OSS_ACCESS_KEY", "")
    OSS_SECRET_KEY = os.getenv("OSS_SECRET_KEY", "")

    LOGISTICS_PROVIDER = os.getenv("LOGISTICS_PROVIDER", "kuaidi100")
    LOGISTICS_APP_KEY = os.getenv("LOGISTICS_APP_KEY", "")
    LOGISTICS_CUSTOMER_CODE = os.getenv("LOGISTICS_CUSTOMER_CODE", "")


class DevelopmentConfig(BaseConfig):
    """Local development settings."""

    DEBUG = True
    ENV = "development"
    ALLOW_TENANT_BOOTSTRAP = _as_bool(os.getenv("ALLOW_TENANT_BOOTSTRAP"), True)
    SQLALCHEMY_DATABASE_URI = os.getenv(
        "DATABASE_URL",
        "sqlite:///xingchen_bio_dev.db",
    )


class TestingConfig(BaseConfig):
    """Automated test suite settings (in-memory SQLite, no file logs)."""

    TESTING = True
    DEBUG = False
    ENV = "testing"
    ALLOW_TENANT_BOOTSTRAP = True
    SQLALCHEMY_DATABASE_URI = "sqlite:///:memory:"
    SQLALCHEMY_ENGINE_OPTIONS = {}
    LOG_TO_FILE = False
    LOG_LEVEL = "WARNING"
    REDIS_URL = ""
    JWT_SECRET_KEY = "test-jwt-secret-key-at-least-32-bytes-long!"


class ProductionConfig(BaseConfig):
    """Production runtime settings."""

    DEBUG = False
    TESTING = False
    ENV = "production"
    SQLALCHEMY_ENGINE_OPTIONS = {
        "pool_pre_ping": True,
        "pool_recycle": 1800,
        "pool_size": 10,
        "max_overflow": 20,
    }


CONFIG_MAP: dict[str, type[BaseConfig]] = {
    "development": DevelopmentConfig,
    "dev": DevelopmentConfig,
    "testing": TestingConfig,
    "test": TestingConfig,
    "production": ProductionConfig,
    "prod": ProductionConfig,
}
