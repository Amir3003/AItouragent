"""Manager CRM: password login, 401 guard, leads (status / note / delete), exchange rates, hotel price list."""

from __future__ import annotations

import sqlite3
import time

import pytest
from fastapi.testclient import TestClient

import pricing_engine as pe
from admin import apply_hotel_patch, HotelPatch, whatsapp_digits, whatsapp_url
from catalog import build_catalog
from db import SCHEMA_VERSION, Database
from main import create_app
from security import ADMIN_COOKIE, AdminSigner
from tests.conftest import future, make_settings

PASSWORD = "s3cret-manager-pass"


@pytest.fixture
def admin(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
    return c


def make_lead(client, **over):
    body = dict(client_name="Aliya Nurova", phone="8 701 999 88 77", hotel_id="htl-011", nights=7, adults=2,
                check_in=future().isoformat(), meal_plan="BB", has_valid_passports=True, privacy_consent=True)
    body.update(over)
    r = client.post("/api/leads", json=body)
    assert r.status_code == 200, r.text
    return r.json()["lead_id"]


# ── auth ─────────────────────────────────────────────────────────────────────
ENDPOINTS = [("get", "/api/admin/leads"), ("patch", "/api/admin/leads/1"), ("delete", "/api/admin/leads/1"),
             ("get", "/api/admin/settings"), ("patch", "/api/admin/settings"), ("get", "/api/admin/hotels"),
             ("patch", "/api/admin/hotels/htl-011"), ("get", "/api/admin/me"),
             ("post", "/api/admin/settings/sync-nbk")]


@pytest.mark.parametrize("method,path", ENDPOINTS)
def test_every_admin_endpoint_is_401_without_a_session(client_factory, method, path):
    c = client_factory(admin_password=PASSWORD)
    r = getattr(c, method)(path, **({"json": {"status": "booked"}} if method in ("patch",) else {}))
    assert r.status_code == 401 and r.json()["status"] == "error"


def test_login_sets_a_signed_httponly_samesite_cookie_for_30_days(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert c.post("/api/admin/login", json={"password": "wrong"}).status_code == 401
    r = c.post("/api/admin/login", json={"password": PASSWORD})
    assert r.status_code == 200
    cookie = r.headers["set-cookie"]
    assert f"{ADMIN_COOKIE}=" in cookie and "HttpOnly" in cookie and "SameSite=lax" in cookie
    assert f"Max-Age={30 * 86400}" in cookie
    assert c.get("/api/admin/me").json()["authenticated"] is True


def test_logout_removes_the_session(admin):
    assert admin.get("/api/admin/leads").status_code == 200
    assert admin.post("/api/admin/logout", json={}).status_code == 200
    admin.cookies.clear()
    assert admin.get("/api/admin/leads").status_code == 401


def test_forged_expired_and_foreign_password_cookies_are_rejected(client_factory):
    c = client_factory(admin_password=PASSWORD)
    secret = "t" * 48
    for bad in ("garbage", "9999999999.AAAA", f"1.{AdminSigner(secret, PASSWORD)._mac(1)}",
                AdminSigner(secret, "another-password").issue(3600)):
        c.cookies.clear()
        c.cookies.set(ADMIN_COOKIE, bad)
        assert c.get("/api/admin/leads").status_code == 401, bad
    c.cookies.set(ADMIN_COOKIE, AdminSigner(secret, PASSWORD).issue(3600))
    assert c.get("/api/admin/leads").status_code == 200


def test_signer_expiry_and_password_change():
    s = AdminSigner("k" * 40, "pw")
    token = s.issue(60, now=1000)
    assert s.verify(token, now=1030) and not s.verify(token, now=1061)
    assert not AdminSigner("k" * 40, "pw2").verify(token, now=1030)


def test_login_is_locked_after_five_failures(client_factory):
    c = client_factory(admin_password=PASSWORD)
    codes = [c.post("/api/admin/login", json={"password": "nope"}).status_code for _ in range(8)]
    assert codes == [401] * 5 + [429] * 3
    blocked = c.post("/api/admin/login", json={"password": PASSWORD})
    assert blocked.status_code == 429 and int(blocked.headers["retry-after"]) > 800     # the right password is refused too
    assert "15 мин" in blocked.json()["message"]


def test_production_without_password_disables_the_panel(client_factory):
    c = client_factory(environment="production", session_secret_key="p" * 48)
    assert c.post("/api/admin/login", json={"password": ""}).status_code == 503
    assert c.post("/api/admin/login", json={"password": "altolite-admin-local"}).status_code == 503
    assert c.get("/api/admin/leads").status_code == 401


def test_development_default_password_and_admin_page(client):
    assert client.post("/api/admin/login", json={"password": "altolite-admin-local"}).status_code == 200
    page = client.get("/admin")
    assert page.status_code == 200 and "Панель менеджера" in page.text
    assert page.headers["cache-control"] == "no-store" and "noindex" in page.headers["x-robots-tag"]


def test_cross_origin_writes_are_refused(admin):
    r = admin.patch("/api/admin/settings", json={"usd_kzt": 510}, headers={"Origin": "https://evil.example"})
    assert r.status_code == 403
    ok = admin.patch("/api/admin/settings", json={"usd_kzt": 510}, headers={"Origin": "http://testserver"})
    assert ok.status_code == 200


# ── leads ────────────────────────────────────────────────────────────────────
def test_leads_list_has_kpis_whatsapp_link_and_passport_warning(admin):
    a = make_lead(admin)
    b = make_lead(admin, client_name="Bolat Ismailov", phone="+7 777 111 22 33", has_valid_passports=False,
                  check_in=future(50).isoformat())
    data = admin.get("/api/admin/leads").json()
    assert [l["id"] for l in data["leads"]] == [b, a]                       # newest first
    assert data["stats"]["total"] == 2 and data["stats"]["new_count"] == 2 and data["stats"]["hot_count"] == 1
    assert data["stats"]["total_budget_kzt"] == sum(l["total_price_kzt"] for l in data["leads"])
    first, second = data["leads"][1], data["leads"][0]
    assert first["status"] == "new" and first["manager_note"] == "" and first["passport_warning"] is False
    assert first["lead_grade"] == "hot" and second["passport_warning"] is True and second["lead_grade"] == "cold"
    assert first["whatsapp_url"].startswith("https://wa.me/77019998877?text=")           # 8 701… -> 7 701…
    assert "Aliya" in __import__("urllib.parse", fromlist=["unquote"]).unquote(first["whatsapp_url"])


def test_whatsapp_number_normalisation():
    assert whatsapp_digits("87019998877") == "77019998877"
    assert whatsapp_digits("7019998877") == "77019998877"
    assert whatsapp_digits("+7 (701) 999-88-77") == "77019998877"
    url = whatsapp_url({"client_name": "Айя", "phone_digits": "77019998877", "hotel_name": "H", "destination": "Dubai, UAE",
                        "check_in": "2027-01-12", "check_out": "2027-01-19", "nights": 7, "adults": 2, "children": 1,
                        "departure_city": "Astana", "meal_plan": "BB", "total_price_kzt": 2884100})
    assert url.startswith("https://wa.me/77019998877?text=") and "%D0%90%D0%B9%D1%8F" in url and "12.01.2027" in __import__("urllib.parse", fromlist=["unquote"]).unquote(url)


def test_status_note_and_kpis_update(admin):
    lead_id = make_lead(admin)
    r = admin.patch(f"/api/admin/leads/{lead_id}", json={"status": "in_progress", "manager_note": "Позвонила, ждём паспорта"})
    assert r.status_code == 200 and r.json()["lead"]["status"] == "in_progress" and r.json()["lead"]["updated_at"]
    assert r.json()["stats"]["in_progress_count"] == 1 and r.json()["stats"]["new_count"] == 0
    admin.patch(f"/api/admin/leads/{lead_id}", json={"status": "booked"})
    row = admin.get("/api/admin/leads").json()
    assert row["leads"][0]["status"] == "booked" and row["leads"][0]["manager_note"] == "Позвонила, ждём паспорта"
    assert row["stats"]["booked_count"] == 1 and row["stats"]["booked_budget_kzt"] == row["leads"][0]["total_price_kzt"]
    admin.patch(f"/api/admin/leads/{lead_id}", json={"status": "rejected"})
    assert admin.get("/api/admin/leads").json()["stats"]["total_budget_kzt"] == 0     # rejected leads leave the turnover


@pytest.mark.parametrize("body", [{}, {"status": "done"}, {"manager_note": "x" * 2001}, {"status": "new", "extra": 1}])
def test_lead_patch_validation(admin, body):
    lead_id = make_lead(admin)
    assert admin.patch(f"/api/admin/leads/{lead_id}", json=body).status_code == 422


def test_unknown_lead_is_404_and_delete_works(admin):
    assert admin.patch("/api/admin/leads/999", json={"status": "booked"}).status_code == 404
    assert admin.delete("/api/admin/leads/999").status_code == 404
    lead_id = make_lead(admin)
    r = admin.delete(f"/api/admin/leads/{lead_id}")
    assert r.status_code == 200 and r.json()["stats"]["total"] == 0
    assert admin.get("/api/admin/leads").json()["leads"] == []


# ── migration ────────────────────────────────────────────────────────────────
def test_migration_adds_crm_columns_without_losing_leads(tmp_path):
    path = tmp_path / "old.db"
    db = Database(path)
    db.migrate()
    conn = sqlite3.connect(path)
    conn.executescript("ALTER TABLE leads DROP COLUMN manager_note; ALTER TABLE leads DROP COLUMN updated_at; PRAGMA user_version = 3;")
    conn.execute("""INSERT INTO leads (created_ts, client_name, phone, phone_digits, hotel_id, hotel_name, destination,
        departure_city, check_in, check_out, nights, adults, children, children_ages, meal_plan, room_id, room_name,
        flight_info, hotel_price_kzt, meal_price_kzt, flight_price_kzt, total_price_kzt, total_price_usd, status)
        VALUES (1, 'Old Client', '+7 701', '7701', 'h', 'H', 'D', 'Astana', '2027-01-01', '2027-01-08', 7, 2, 0, '[]',
        'BB', 'r', 'R', 'f', 1, 1, 1, 3, 1, 'booked')""")
    conn.commit()
    conn.close()
    assert Database(path).migrate() == SCHEMA_VERSION and Database(path).migrate() == SCHEMA_VERSION   # idempotent
    lead = Database(path).list_leads()[0]
    assert lead["client_name"] == "Old Client" and lead["status"] == "booked" and lead["manager_note"] == "" and lead["updated_at"] is None


# ── exchange rates ───────────────────────────────────────────────────────────
def test_rates_apply_instantly_and_survive_a_restart(tmp_path):
    settings = make_settings(tmp_path, admin_password=PASSWORD)
    body = dict(hotel_id="htl-011", nights=7, adults=2, check_in=future().isoformat(), meal_plan="BB")
    with TestClient(create_app(settings)) as c:
        c.post("/api/admin/login", json={"password": PASSWORD})
        before = c.post("/api/v1/reprice", json=body).json()["price"]
        r = c.patch("/api/admin/settings", json={"usd_kzt": 1000, "eur_kzt": 1100})
        out = r.json()
        assert {k: out[k] for k in ("usd_kzt", "eur_kzt", "usd_kzt_default")} == {"usd_kzt": 1000, "eur_kzt": 1100, "usd_kzt_default": 500}
        assert out["effective_usd_kzt"] == 1000 and out["effective_eur_kzt"] == 1100   # no official rate yet: manual values apply
        after = c.post("/api/v1/reprice", json=body).json()["price"]
        assert after["total_price_kzt"] == before["total_price_kzt"]                     # tenge prices are unchanged
        assert after["total_price_usd"] == round(before["total_price_kzt"] / 1000) != before["total_price_usd"]
        assert c.get("/api/admin/settings").json()["eur_kzt"] == 1100
    pe.set_rates(None, None)
    with TestClient(create_app(settings)) as c2:                                         # restart: the value comes from SQLite
        c2.post("/api/admin/login", json={"password": PASSWORD})
        assert c2.get("/api/admin/settings").json()["usd_kzt"] == 1000
        assert c2.post("/api/v1/reprice", json=body).json()["price"]["total_price_usd"] == after["total_price_usd"]


def test_usd_budget_in_chat_uses_the_manager_rate(admin):
    admin.patch("/api/admin/settings", json={"usd_kzt": 400})
    res = admin.post("/api/agent/chat", json={"message": f"Dubai for 7 nights, 2 adults, check in {future().isoformat()}, budget $7000", "lang": "en"}).json()
    assert res["slots"]["budget_kzt"] == 7000 * 400


@pytest.mark.parametrize("body", [{}, {"usd_kzt": 0}, {"usd_kzt": 99999}, {"eur_kzt": "abc"}, {"usd_kzt": 500, "gbp": 1}])
def test_rates_validation(admin, body):
    assert admin.patch("/api/admin/settings", json=body).status_code == 422


# ── hotel price list ─────────────────────────────────────────────────────────
def test_hotel_list_and_price_edit_changes_the_next_quote(admin):
    listing = admin.get("/api/admin/hotels").json()
    assert len(listing["hotels"]) == 110 and listing["rate_usd_kzt"] == 500
    hotel = next(h for h in listing["hotels"] if h["id"] == "htl-011")
    body = dict(hotel_id="htl-011", nights=7, adults=2, check_in=future().isoformat(), meal_plan="BB")
    before = admin.post("/api/v1/reprice", json=body).json()["price"]["hotel_price_kzt"]
    r = admin.patch("/api/admin/hotels/htl-011", json={"price_night_usd": 100})
    assert r.status_code == 200 and r.json()["hotel"]["base_price_kzt"] == 100 * 7 * 500 and r.json()["hotel"]["price_night_usd"] == 100
    after = admin.post("/api/v1/reprice", json=body).json()["price"]["hotel_price_kzt"]
    room = next(h for h in build_catalog() if h.id == "htl-011").rooms[0]
    assert after < before and after == pe.round100(350_000 * (1 + room.price_multiplier))     # $100/night x 7 nights x 500, base room
    assert hotel["price_night_usd"] > 100


def test_hotel_edit_is_persisted_and_covers_rating_and_first_line(tmp_path):
    settings = make_settings(tmp_path, admin_password=PASSWORD)
    with TestClient(create_app(settings)) as c:
        c.post("/api/admin/login", json={"password": PASSWORD})
        r = c.patch("/api/admin/hotels/htl-011", json={"rating": 4.2, "first_line": False})
        assert r.json()["hotel"]["rating"] == 4.2 and r.json()["hotel"]["first_line"] is False
        on = c.patch("/api/admin/hotels/htl-011", json={"first_line": True}).json()["hotel"]
        assert on["first_line"] is True and on["distance_beach_m"] == 0
        c.patch("/api/admin/hotels/htl-011", json={"first_line": False, "rating": 4.2})
    stored = {h.id: h for h in Database(settings.database_target).load_hotels()}["htl-011"]
    assert stored.rating == 4.2 and stored.distance_beach_m == 150 and "Beachfront (First Line)" not in [a.value for a in stored.amenities]
    with TestClient(create_app(settings)) as c2:                                            # a restart keeps the manager's edit
        c2.post("/api/admin/login", json={"password": PASSWORD})
        assert next(h for h in c2.get("/api/admin/hotels").json()["hotels"] if h["id"] == "htl-011")["rating"] == 4.2


def test_apply_hotel_patch_rounds_to_hundreds_and_rejects_conflicts():
    hotel = next(h for h in build_catalog() if h.id == "htl-011")
    assert apply_hotel_patch(hotel, HotelPatch(price_night_usd=123.4), 500).base_price_kzt == pe.round100(123.4 * 7 * 500)
    with pytest.raises(ValueError):
        HotelPatch(price_night_usd=100, base_price_kzt=1000)


@pytest.mark.parametrize("body", [{}, {"rating": 6}, {"price_night_usd": 0}, {"price_night_usd": 5, "base_price_kzt": 5}, {"name": "x"}])
def test_hotel_patch_validation_and_404(admin, body):
    assert admin.patch("/api/admin/hotels/htl-011", json=body).status_code == 422
    assert admin.patch("/api/admin/hotels/nope", json={"rating": 4}).status_code == 404


# ── UI standards (light only, no native <select>, no inline scripts, mobile) ─
def test_admin_ui_follows_the_project_standards():
    from pathlib import Path
    static = Path(__file__).resolve().parent.parent / "static"
    html, css, js = (static / "admin.html").read_text(encoding="utf-8"), (static / "admin.css").read_text(encoding="utf-8"), (static / "admin.js").read_text(encoding="utf-8")
    assert '<meta name="color-scheme" content="only light">' in html and "color-scheme: only light" in css
    assert "--bg: #f8fafc" in css and "--card: #ffffff" in css and "--line: #e2e8f0" in css
    assert "<select" not in html.lower() and "<select" not in js.lower() and "prefers-color-scheme" not in css
    assert "100dvh" in css and "viewport-fit=cover" in html and "overflow-x: hidden" in css
    assert not [m for m in __import__("re").findall(r"<script(?![^>]*\bsrc=)[^>]*>", html)]      # no inline scripts: strict CSP
    assert "onclick=" not in html and "onclick=" not in js
    assert "tpembars" not in html                                                              # no third-party partner script anywhere
    assert 'href="/"' in html and "На сайт" in html and "Копировать текст заявки" in js and "Открыть в WhatsApp" not in js


def test_admin_page_keeps_the_strict_csp(client):
    csp = client.get("/admin").headers["content-security-policy"]
    assert "script-src 'self'" in csp and "'unsafe-inline'" not in csp.split("script-src")[1].split(";")[0]
