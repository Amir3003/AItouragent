"""Security hardening: admin brute-force lock, per-IP limits, honeypot, real client address, headers, closed docs, XSS."""

import inspect
import re
from pathlib import Path

import pytest

import admin
from config import Settings
from security import ADMIN_COOKIE, LoginGuard, forwarded_client_ip
from tests.conftest import future
from tests.test_leads import lead
from tests.test_agent_cabinet import tourist

PASSWORD = "correct-horse-battery"
ROOT = Path(__file__).resolve().parent.parent


def login(c, password="nope", **headers):
    return c.post("/api/admin/login", json={"password": password}, headers=headers)


# ── 1. admin brute-force ─────────────────────────────────────────────────────
def test_five_failures_lock_the_ip_for_fifteen_minutes_with_a_clear_message(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert [login(c).status_code for _ in range(5)] == [401] * 5
    r = login(c)
    assert r.status_code == 429
    assert 800 < int(r.headers["retry-after"]) <= 900
    assert "Слишком много неудачных попыток" in r.json()["message"] and "15 мин" in r.json()["message"]
    assert login(c, PASSWORD).status_code == 429                       # even the right password waits out the lock
    assert c.get("/api/admin/leads").status_code == 401                # and no session was issued


def test_a_correct_login_resets_the_failure_counter(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert [login(c).status_code for _ in range(4)] == [401] * 4
    assert login(c, PASSWORD).status_code == 200
    c.cookies.clear()
    assert [login(c).status_code for _ in range(4)] == [401] * 4      # four more are fine again: "in a row" means in a row


def test_lock_expires_and_failures_decay():
    now = [1000.0]
    g = LoginGuard(5, 900, clock=lambda: now[0])
    for _ in range(5):
        g.failure("ip")
    assert 890 < g.locked_for("ip") <= 900
    now[0] += 901
    assert g.locked_for("ip") == 0
    for _ in range(4):
        g.failure("ip")
    now[0] += 901                                                      # stale typos are forgotten
    g.failure("ip")
    assert g.locked_for("ip") == 0 and g.failure("other") == 0


def test_the_lock_is_per_ip_and_a_faked_forwarded_header_cannot_dodge_it(client_factory):
    c = client_factory(admin_password=PASSWORD, trust_forwarded_for=True)
    for i in range(5):                                                  # the bot invents a new left-most address every time
        assert login(c, **{"X-Forwarded-For": f"198.51.100.{i}, 203.0.113.9, 10.1.2.3"}).status_code == 401
    assert login(c, **{"X-Forwarded-For": "198.51.100.77, 203.0.113.9, 10.1.2.3"}).status_code == 429
    assert login(c, PASSWORD, **{"X-Forwarded-For": "203.0.113.50, 10.1.2.3"}).status_code == 200   # another real client is unaffected


def test_client_ip_is_the_rightmost_address_that_is_not_our_own_proxy():
    assert forwarded_client_ip("6.6.6.6, 203.0.113.9, 172.70.1.1, 10.0.0.4", "10.0.0.4") == "203.0.113.9"
    assert forwarded_client_ip("203.0.113.9", "10.0.0.4") == "203.0.113.9"
    assert forwarded_client_ip("203.0.113.9:5555", None) == "203.0.113.9"
    assert forwarded_client_ip("2001:db8::7, 2606:4700::1", None) == "2001:db8::7"
    assert forwarded_client_ip("", "192.0.2.1") == "192.0.2.1" and forwarded_client_ip("10.1.1.1", None) == "unknown"


def test_forwarded_header_is_ignored_when_no_proxy_is_in_front(client_factory):
    c = client_factory(admin_password=PASSWORD)                         # development default
    for i in range(5):
        login(c, **{"X-Forwarded-For": f"198.51.100.{i}"})
    assert login(c, **{"X-Forwarded-For": "198.51.100.99"}).status_code == 429


def test_password_is_compared_in_constant_time():
    assert "hmac.compare_digest(body.password" in inspect.getsource(admin)


def test_admin_cookie_flags_in_production(client_factory):
    c = client_factory(environment="production", session_secret_key="p" * 48, admin_password=PASSWORD)
    r = login(c, PASSWORD)
    cookie = r.headers["set-cookie"]
    assert r.status_code == 200 and cookie.startswith(f"{ADMIN_COOKIE}=")
    assert "HttpOnly" in cookie and "Secure" in cookie and re.search(r"SameSite=lax", cookie, re.I)


def test_admin_cookie_is_httponly_lax_in_development(client_factory):
    cookie = login(client_factory(admin_password=PASSWORD), PASSWORD).headers["set-cookie"]
    assert "HttpOnly" in cookie and re.search(r"SameSite=lax", cookie, re.I) and "Secure" not in cookie


# ── 2. public forms: rate limits, length, honeypot, passport token ───────────
def test_leads_default_to_five_per_ten_minutes(client_factory):
    s = Settings(_env_file=None)
    assert (s.lead_rate_limit, s.lead_rate_window_s) == (5, 600)
    c = client_factory()
    codes = [c.post("/api/leads", json=lead(phone=f"+7 701 000 00 0{i}")).status_code for i in range(7)]
    assert codes == [200] * 5 + [429] * 2


def test_chat_defaults_to_25_per_minute_and_limits_the_message_length(client_factory):
    s = Settings(_env_file=None)
    assert (s.chat_rate_limit, s.chat_rate_window_s) == (25, 60)
    c = client_factory()
    assert c.post("/api/agent/chat", json={"message": "x" * 1001}).status_code == 422
    assert c.post("/api/agent/chat", json={"message": "x" * 1000}).status_code == 200
    codes = [c.post("/api/agent/chat", json={"message": "привет"}).status_code for _ in range(26)]
    assert codes[:24] == [200] * 24 and codes[24:] == [429, 429]       # 1 + 24 = 25 allowed


def test_passport_data_is_limited_to_five_attempts_per_ten_minutes(client_factory):
    c = client_factory()
    codes = [c.post("/api/leads/1/tourists", json={"tourists": [tourist()]}, headers={"x-upload-token": "x"}).status_code for _ in range(7)]
    assert codes == [404] * 5 + [429] * 2


def test_passport_data_needs_the_leads_own_token(client_factory):
    c = client_factory()
    mine = c.post("/api/leads", json=lead()).json()
    url = f"/api/leads/{mine['lead_id']}/tourists"
    assert c.post(url, json={"tourists": [tourist()]}).status_code == 404                                   # no token
    assert c.post(url, json={"tourists": [tourist()]}, headers={"x-upload-token": "guess"}).status_code == 404
    other = c.post("/api/leads", json=lead(phone="+7 702 111 22 33")).json()
    assert c.post(url, json={"tourists": [tourist()]}, headers={"x-upload-token": other["upload_token"]}).status_code == 404  # another lead's token
    assert c.post(url, json={"tourists": [tourist()]}, headers={"x-upload-token": mine["upload_token"]}).status_code == 200


def test_guessing_tokens_locks_the_ip_out_even_for_a_correct_pair(client_factory):
    c = client_factory(passport_rate_limit=100, upload_rate_limit=100)
    mine = c.post("/api/leads", json=lead()).json()
    for i in range(10):
        assert c.get(f"/api/leads/{mine['lead_id']}/passport-status", headers={"x-upload-token": f"bad{i}"}).status_code == 404
    r = c.get(f"/api/leads/{mine['lead_id']}/passport-status", headers={"x-upload-token": mine["upload_token"]})
    assert r.status_code == 429 and "retry-after" in r.headers


def test_honeypot_field_drops_the_lead_silently(client_factory):
    c = client_factory()
    r = c.post("/api/leads", json=lead(website="http://buy-pills.example"))
    assert r.status_code == 200 and r.json()["status"] == "success" and r.json()["lead_id"] == 0     # looks like a success to the bot
    assert c.app.state.db.get_lead(1) is None                                                          # ...but nothing was stored
    assert c.post("/api/leads", json=lead(website="")).json()["lead_id"] > 0                           # an empty field is a person


def test_the_booking_form_has_the_invisible_field_and_sends_it():
    html = (ROOT / "static/index.html").read_text(encoding="utf-8")
    assert re.search(r'<div class="hp-field" aria-hidden="true">.*?name="website".*?tabindex="-1"', html, re.S)
    assert "website: $('guest-website').value" in (ROOT / "static/app.js").read_text(encoding="utf-8")
    assert ".hp-field" in (ROOT / "static/styles.css").read_text(encoding="utf-8")


# ── 3. public surfaces and headers ───────────────────────────────────────────
def test_api_docs_are_closed_in_production_and_open_in_development(client_factory):
    prod = client_factory(environment="production", session_secret_key="p" * 48)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert prod.get(path).status_code == 404, path
    assert client_factory().get("/openapi.json").status_code == 200


@pytest.mark.parametrize("path", ["/", "/admin", "/health", "/api/v1/meta", "/api/admin/leads", "/nope"])
def test_security_headers_on_every_kind_of_response(client, path):
    h = client.get(path).headers
    assert h["x-content-type-options"] == "nosniff"
    assert h["x-frame-options"] == "DENY"
    assert h["referrer-policy"] == "strict-origin-when-cross-origin"
    assert "frame-ancestors 'none'" in h["content-security-policy"]


def test_error_responses_carry_the_headers_too(client):
    r = client.post("/api/agent/chat", json={"message": ""})
    assert r.status_code == 422 and r.headers["x-content-type-options"] == "nosniff" and r.headers["x-frame-options"] == "DENY"


# ── 4. XSS in /admin ─────────────────────────────────────────────────────────
USER_FIELDS = ("client_name", "comment", "passport_notes", "hotel_name", "destination", "departure_city", "flight_info", "room_name",
               "manager_note", "customer_address", "customer_iin", "tour_operator", "filename", "legal_name", "license_text",
               "license_number", "meal_label", "phone", "name", "children_ages", "resort", "country")   # (`tourists` go through touristRow, which escapes each cell)


def test_admin_js_never_puts_user_text_into_html_unescaped():
    src = (ROOT / "static/admin.js").read_text(encoding="utf-8")
    assert "const esc = (v) => String(v ?? '').replace(/[&<>\"']/g" in src
    bad = []
    for n, line in enumerate(src.splitlines(), 1):
        if "${" not in line or ("<" not in line and "innerHTML" not in line):
            continue
        for m in re.finditer(r"\$\{((?:[^{}]|\{[^{}]*\})*)\}", line):
            expr = m.group(1)
            if re.search(r"\b(?:l|lead|o|t|d|h|op|s|current)\.(?:%s)\b" % "|".join(USER_FIELDS), expr) and not re.search(r"\besc\(", expr):
                bad.append((n, expr))
    assert bad == [], f"user text in HTML without esc(): {bad}"
    assert "document.write" not in src and "eval(" not in src


def test_malicious_lead_text_is_served_only_as_json_data(client_factory):
    """The server keeps the text exactly as typed (escaping is done where it is rendered: admin.js esc()), and hands it out
    only as application/json with nosniff, so the browser can never treat it as a page."""
    c = client_factory(admin_password=PASSWORD)
    payload = "<img src=x onerror=alert(1)>\"'<script>alert(2)</script>"
    assert c.post("/api/leads", json=lead(client_name=payload, comment=payload)).json()["lead_id"] > 0
    assert login(c, PASSWORD).status_code == 200
    r = c.get("/api/admin/leads")
    assert r.headers["content-type"].startswith("application/json") and r.headers["x-content-type-options"] == "nosniff"
    assert r.json()["leads"][0]["client_name"] == payload
