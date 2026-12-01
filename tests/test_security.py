"""Headers, docs exposure, CORS, config hardening and static-asset hygiene."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from main import create_app
from tests.conftest import make_settings

ROOT = Path(__file__).resolve().parent.parent
PROD = dict(environment="production", session_secret_key="p" * 48)


def test_security_headers_present_everywhere(client):
    for path in ("/", "/health", "/nope", "/static/favicon.svg"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "frame-ancestors 'none'" in h["content-security-policy"]


def test_csp_has_no_unsafe_inline_for_scripts(client):
    csp = client.get("/").headers["content-security-policy"]
    script_src = next(p for p in csp.split(";") if p.strip().startswith("script-src"))
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src
    style_src = next(p for p in csp.split(";") if p.strip().startswith("style-src "))
    assert "'unsafe-inline'" not in style_src
    assert "openrouter" not in csp and "openai" not in csp


def test_error_responses_also_carry_headers_and_hide_internals(client):
    r = client.post("/api/leads", content=b"x" * 70_000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and "content-security-policy" in r.headers
    r = client.get("/api/flights/search?depart_date=bad")
    assert r.status_code == 422 and "Traceback" not in r.text and "/home/" not in r.text


def test_unhandled_error_does_not_leak_stack_trace(settings):
    app = create_app(settings)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret internal path /srv/app")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/boom")
    assert r.status_code == 500 and r.json() == {"status": "error", "message": "Internal server error."}


def test_docs_are_open_in_dev_and_closed_in_production(client, client_factory):
    assert client.get("/docs").status_code == 200
    prod = client_factory(**PROD)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert prod.get(path).status_code == 404


def test_production_headers_and_secure_cookie(client_factory):
    prod = client_factory(**PROD)
    r = prod.post("/api/agent/chat", json={"message": "Turkey", "lang": "en"})
    assert "strict-transport-security" in r.headers
    assert "Secure" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]


def test_production_refuses_weak_secret(tmp_path):
    for secret in ("change-me-to-random-32-bytes-hex", "short"):
        with pytest.raises(RuntimeError):
            create_app(make_settings(tmp_path, environment="production", session_secret_key=secret))


def test_cors_allows_only_configured_origins(client_factory):
    c = client_factory(allowed_origins="https://voyage-ai.kz,*")
    ok = c.options("/api/agent/chat", headers={"Origin": "https://voyage-ai.kz", "Access-Control-Request-Method": "POST"})
    bad = c.options("/api/agent/chat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "https://voyage-ai.kz"
    assert "access-control-allow-origin" not in bad.headers
    assert "*" not in c.app.state.settings.origins


def test_removed_endpoints_stay_removed(client):
    assert client.post("/api/v1/search", json={}).status_code in (404, 405)


def test_frontend_has_no_inline_handlers_or_unsafe_sinks():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"\son[a-z]+\s*=", html), "inline event handler in index.html"
    assert "javascript:" not in html and "<script>" not in html
    assert not re.search(r"onclick\s*=", js) and "eval(" not in js and "document.write" not in js
    assert "dangerouslySetInnerHTML" not in js


def test_frontend_api_wrapper_has_timeout_and_abort():
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "AbortController" in js and "timeoutMs = 15000" in js and "res.ok" in js
    assert "/api/leads" in js and "/api/v1/reprice" in js and "/api/agent/session" in js


def test_index_is_served_and_static_dir_is_not_listable(client):
    assert client.get("/").status_code == 200 and "Voyage AI" in client.get("/").text
    assert client.get("/static/").status_code == 404
    assert client.get("/static/../main.py").status_code in (400, 404)
