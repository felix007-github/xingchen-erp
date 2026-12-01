"""Top-level API blueprint registration."""

from __future__ import annotations

from flask import Flask

from app.api.v1 import register_v1_blueprints


def register_blueprints(app: Flask) -> None:
    """Mount all versioned API blueprints onto the Flask app."""
    register_v1_blueprints(app)
