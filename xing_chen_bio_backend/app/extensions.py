"""Third-party Flask extension singletons."""

from __future__ import annotations

from typing import Any

from flask import Flask
from flask_cors import CORS
from flask_jwt_extended import JWTManager
from flask_migrate import Migrate
from flask_sqlalchemy import SQLAlchemy
from sqlalchemy.orm import DeclarativeBase


class Base(DeclarativeBase):
    """SQLAlchemy 2.x declarative base class."""


db = SQLAlchemy(model_class=Base)
migrate = Migrate()
cors = CORS()
jwt = JWTManager()


class RedisExtension:
    """Lazy Redis client wrapper compatible with Flask's init_app pattern."""

    def __init__(self) -> None:
        self._client: Any = None
        self._url: str = ""

    def init_app(self, app: Flask) -> None:
        self._url = app.config.get("REDIS_URL", "")
        self._client = None
        if not self._url:
            return
        try:
            import redis

            self._client = redis.from_url(self._url, decode_responses=True)
        except Exception:
            self._client = None

    @property
    def client(self) -> Any:
        return self._client

    def ping(self) -> bool:
        if self._client is None:
            return False
        try:
            return bool(self._client.ping())
        except Exception:
            return False


redis_client = RedisExtension()
