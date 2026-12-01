"""Integration tests for health probes, TraceID middleware, and JWT auth."""

from __future__ import annotations


def test_health_and_readiness(client):
    resp = client.get("/api/v1/health", headers={"X-Trace-ID": "trace-demo-001"})
    assert resp.status_code == 200
    assert resp.headers["X-Trace-ID"] == "trace-demo-001"
    body = resp.get_json()
    assert body["code"] == 0
    assert body["data"]["status"] == "alive"
    assert body["trace_id"] == "trace-demo-001"

    ready = client.get("/api/v1/health/ready")
    assert ready.status_code == 200
    assert ready.get_json()["data"]["database"] == "up"


def test_auth_me_requires_token(client, auth_headers):
    unauth = client.get("/api/v1/auth/me")
    assert unauth.status_code == 401

    me = client.get("/api/v1/auth/me", headers=auth_headers)
    assert me.status_code == 200
    data = me.get_json()["data"]
    assert data["username"] == "admin"
    assert data["is_super_admin"] is True


def test_openapi_and_swagger_ui(client):
    spec_resp = client.get("/api/v1/openapi.json")
    assert spec_resp.status_code == 200
    spec = spec_resp.get_json()
    assert spec["openapi"] == "3.0.3"
    assert "/api/v1/auth/login" in spec["paths"]
    assert "/api/v1/orders" in spec["paths"]
    assert "BearerAuth" in spec["components"]["securitySchemes"]

    docs_resp = client.get("/api/v1/docs")
    assert docs_resp.status_code == 200
    assert b"SwaggerUIBundle" in docs_resp.data

