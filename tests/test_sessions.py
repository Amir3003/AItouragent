"""Audit CRIT-03: server-side, signed, isolated sessions."""

import time

from fastapi.testclient import TestClient

from main import create_app
from schemas import SessionState
from security import SESSION_COOKIE, SessionSigner
from tests.conftest import future, make_settings, search_message


def _chat(client, text, lang="en"):
    return client.post("/api/agent/chat", json={"message": text, "lang": lang})


def test_request_without_cookie_creates_new_httponly_session(client):
    r = _chat(client, "Turkey for 7 nights")
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert cookie.startswith(f"{SESSION_COOKIE}=")
    assert "HttpOnly" in cookie and "SameSite=lax" in cookie
    sid = client.app.state.signer.verify(cookie.split(";")[0].split("=", 1)[1])
    assert sid and len(sid) == 43  # secrets.token_urlsafe(32)
    assert client.app.state.db.count_sessions() == 1


def test_client_cannot_dictate_session_id_in_body(client):
    r = client.post("/api/agent/chat", json={"message": "hello there", "session_id": "default"})
    assert r.status_code == 422


def test_sessions_are_isolated_between_browsers(client_factory):
    a = client_factory()
    b = TestClient(a.app)  # shares the app, but has its own cookie jar
    _chat(a, "Turkey for 10 nights, budget 4 million tenge")
    slots_a = a.get("/api/agent/session").json()["slots"]
    assert slots_a["destination_country"] == "Turkey" and slots_a["nights"] == 10
    slots_b = b.get("/api/agent/session").json()["slots"]
    assert slots_b["destination_country"] is None and slots_b["nights"] is None


def _cookie_value(response):
    return response.headers["set-cookie"].split(";")[0].split("=", 1)[1]


def test_forged_and_foreign_cookies_get_a_fresh_session(client_factory):
    victim = client_factory()
    r = _chat(victim, "Maldives for 7 nights, budget 9 million tenge")
    victim_sid = _cookie_value(r).split(".")[0]
    forged = f"{SESSION_COOKIE}={victim_sid}.{'A' * 43}"      # real id, forged signature
    unsigned = f"{SESSION_COOKIE}={victim_sid}"                 # bare id, no signature

    for cookie in (forged, unsigned):
        attacker = TestClient(victim.app)
        data = attacker.get("/api/agent/session", headers={"Cookie": cookie}).json()
        assert data["slots"]["destination_country"] is None and data["messages"] == []

    attacker = TestClient(victim.app)
    r = attacker.post("/api/agent/chat", json={"message": "Spain for 3 nights", "lang": "en"}, headers={"Cookie": forged})
    assert r.status_code == 200
    assert _cookie_value(r).split(".")[0] != victim_sid          # attacker got a brand-new isolated session
    assert victim.get("/api/agent/session").json()["slots"]["destination_country"] == "Maldives"


def test_signer_rejects_malformed_values():
    signer = SessionSigner("k" * 40)
    sid = signer.new_session_id()
    assert signer.verify(signer.sign(sid)) == sid
    assert signer.verify(None) is None
    assert signer.verify("") is None
    assert signer.verify("x" * 500) is None
    assert signer.verify(sid + ".bad") is None
    assert SessionSigner("another-secret-" + "z" * 30).verify(signer.sign(sid)) is None


def test_get_session_does_not_write_to_db(client):
    assert client.get("/api/agent/session").status_code == 200
    assert client.get("/api/agent/session").status_code == 200
    assert client.app.state.db.count_sessions() == 0


def test_session_ttl_and_cleanup(client):
    db = client.app.state.db
    db.save_session("s" * 43, SessionState(), ttl_s=100, now=1_000)
    assert db.get_session("s" * 43, now=1_050) is not None
    assert db.get_session("s" * 43, now=1_101) is None  # expired rows are invisible immediately
    assert db.purge_expired_sessions(now=1_101) == 1
    assert db.count_sessions() == 0


def test_conversation_survives_reload_and_reset_clears_it(client):
    iso = future().isoformat()
    _chat(client, search_message(iso))
    restored = client.get("/api/agent/session").json()
    assert restored["state"] == "COMPLETE" and restored["results"]
    assert [m["role"] for m in restored["messages"]] == ["user", "assistant"]
    assert client.post("/api/agent/reset", json={}).status_code == 200
    after = client.get("/api/agent/session").json()
    assert after["messages"] == [] and after["slots"]["destination_country"] is None


def test_chat_rate_limit_returns_429(tmp_path):
    with TestClient(create_app(make_settings(tmp_path, chat_rate_limit=3))) as c:
        codes = [_chat(c, "Turkey").status_code for _ in range(4)]
    assert codes == [200, 200, 200, 429]


def test_429_has_retry_after(tmp_path):
    with TestClient(create_app(make_settings(tmp_path, chat_rate_limit=1))) as c:
        _chat(c, "Turkey")
        r = _chat(c, "Turkey")
    assert r.status_code == 429 and int(r.headers["retry-after"]) >= 1
    assert r.json()["status"] == "error"


def test_rate_limiter_window_slides():
    from security import RateLimiter

    now = [0.0]
    limiter = RateLimiter(2, 10, clock=lambda: now[0])
    assert limiter.check("ip")[0] and limiter.check("ip")[0]
    assert limiter.check("ip")[0] is False
    now[0] = 11
    assert limiter.check("ip")[0] is True
    time.sleep(0)
