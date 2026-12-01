"""Audit CRIT-04 / CRIT-07: validated leads, server-side price, Telegram, masked logs."""

import json
import logging

import httpx
import pytest

import pricing_engine as pe
from catalog import build_catalog
from tests.conftest import future

HOTEL = next(h for h in build_catalog() if h.id == "htl-011")  # Atlantis The Royal Dubai


def lead(**over):
    body = dict(client_name="Aliya Nurova", phone="+7 701 999 88 77", hotel_id=HOTEL.id, nights=7, adults=2,
                check_in=future().isoformat(), meal_plan="BB")
    body.update(over)
    return body


def expected_quote(**over):
    kw = dict(origin="Astana", check_in=future(), nights=7, adults=2, children_ages=[], meal_plan="BB",
              room_id=None, kzt_per_usd=500)
    kw.update(over)
    return pe.price_package(HOTEL, **kw)


def row(client, lead_id):
    return dict(client.app.state.db.get_lead(lead_id))


def test_valid_lead_is_stored_with_server_side_data(client):
    r = client.post("/api/leads", json=lead(comment="window seat"))
    assert r.status_code == 200
    data = r.json()
    q = expected_quote()
    assert data["status"] == "success" and data["lead_id"] > 0
    assert data["total_price_kzt"] == q.total_price_kzt and data["hotel_name"] == HOTEL.name
    stored = row(client, data["lead_id"])
    assert stored["hotel_name"] == HOTEL.name and stored["status"] == "new"
    assert stored["total_price_kzt"] == q.total_price_kzt and stored["flight_price_kzt"] == q.flight_price_kzt
    assert stored["hotel_price_kzt"] + stored["meal_price_kzt"] + stored["flight_price_kzt"] == stored["total_price_kzt"]
    assert stored["notification_status"] == "pending_notification"          # no Telegram configured: no crash, still 200


def test_client_supplied_price_name_and_status_are_ignored(client):
    r = client.post("/api/leads", json=lead(total_price_kzt=1, total_price_usd=1, hotel_name="HACKED HOTEL",
                                            status="paid", destination="Nowhere"))
    assert r.status_code == 200
    stored = row(client, r.json()["lead_id"])
    assert stored["total_price_kzt"] == expected_quote().total_price_kzt != 1
    assert stored["hotel_name"] == HOTEL.name and stored["status"] == "new" and stored["destination"] != "Nowhere"


def test_room_and_meal_change_the_server_price(client):
    base = client.post("/api/leads", json=lead(phone="+7 701 111 22 33")).json()["total_price_kzt"]
    upgraded = client.post("/api/leads", json=lead(phone="+7 701 111 22 34", meal_plan="UAI", room_id="room-3")).json()["total_price_kzt"]
    assert upgraded == expected_quote(meal_plan="UAI", room_id="room-3").total_price_kzt > base


@pytest.mark.parametrize("patch,field", [
    ({"phone": "abc"}, "phone"), ({"phone": "123"}, "phone"), ({"phone": "+7 (701) 99; DROP TABLE"}, "phone"),
    ({"client_name": "A"}, "client_name"), ({"client_name": "x" * 101}, "client_name"),
    ({"nights": 0}, "nights"), ({"nights": 31}, "nights"), ({"adults": 7}, "adults"), ({"adults": 0}, "adults"),
    ({"meal_plan": "XX"}, "meal_plan"), ({"check_in": "2020-01-01"}, ""), ({"check_in": "2026-02-31"}, "check_in"),
    ({"children": 1}, ""), ({"children": 2, "children_ages": [5]}, ""), ({"children": 1, "children_ages": [18]}, ""),
    ({"hotel_id": ""}, "hotel_id"), ({"departure_city": "Moscow"}, "departure_city"), ({"comment": "c" * 501}, "comment"),
])
def test_invalid_leads_are_rejected(client, patch, field):
    r = client.post("/api/leads", json=lead(**patch))
    assert r.status_code == 422, r.text
    body = r.json()
    assert body["status"] == "error" and body["errors"]
    if field:
        assert any(e["field"] == field for e in body["errors"])
    assert client.app.state.db.get_lead(1) is None


def test_party_over_capacity_and_unknown_ids(client):
    assert client.post("/api/leads", json=lead(adults=6, children=1, children_ages=[5])).status_code == 422
    assert client.post("/api/leads", json=lead(hotel_id="htl-999")).status_code == 404
    assert client.post("/api/leads", json=lead(room_id="room-99")).status_code == 422
    assert client.post("/api/leads", json=lead(phone="+7 701 000 00 00", children=1, children_ages=[5])).status_code == 200


def test_missing_body_and_garbage(client):
    assert client.post("/api/leads").status_code == 422
    assert client.post("/api/leads", content=b"not json", headers={"Content-Type": "application/json"}).status_code == 422


def test_duplicate_submission_is_idempotent(client):
    first = client.post("/api/leads", json=lead()).json()
    second = client.post("/api/leads", json=lead()).json()
    assert second["duplicate"] is True and second["lead_id"] == first["lead_id"]


def test_lead_rate_limit(tmp_path, client_factory):
    c = client_factory(lead_rate_limit=3)
    codes = [c.post("/api/leads", json=lead(phone=f"+7 701 000 00 0{i}")).status_code for i in range(5)]
    assert codes == [200, 200, 200, 429, 429]


def test_pii_is_masked_in_logs(client, caplog):
    with caplog.at_level(logging.INFO):
        client.post("/api/leads", json=lead())
    logs = caplog.text
    assert "lead_created" in logs
    assert "Aliya" not in logs and "Nurova" not in logs
    assert "701 999 88 77" not in logs and "7019998877" not in logs


# ── Telegram ─────────────────────────────────────────────────────────────────
def _tg_client(client_factory, handler):
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return client_factory(telegram_bot_token="123:SECRET-TOKEN", telegram_chat_id="-100500", http_client=http)


def test_telegram_notification_is_sent_and_escaped(client_factory, caplog):
    seen = []

    def handler(request):
        seen.append((str(request.url), json.loads(request.content)))
        return httpx.Response(200, json={"ok": True})

    c = _tg_client(client_factory, handler)
    with caplog.at_level(logging.DEBUG):
        r = c.post("/api/leads", json=lead(client_name="<b>Eve</b> & Co"))
    assert r.status_code == 200 and r.json()["notification"] == "queued"
    url, payload = seen[0]
    assert url == "https://api.telegram.org/bot123:SECRET-TOKEN/sendMessage"
    assert payload["chat_id"] == "-100500" and payload["parse_mode"] == "HTML"
    assert "&lt;b&gt;Eve&lt;/b&gt; &amp; Co" in payload["text"] and HOTEL.name in payload["text"]
    assert "SECRET-TOKEN" not in caplog.text                       # the token lives in the URL: it must never be logged
    assert row(c, r.json()["lead_id"])["notification_status"] == "sent"


def test_telegram_failure_never_fails_the_request(client_factory):
    c = _tg_client(client_factory, lambda request: httpx.Response(500))
    r = c.post("/api/leads", json=lead())
    assert r.status_code == 200
    assert row(c, r.json()["lead_id"])["notification_status"] == "failed"


def test_telegram_network_error_is_survived(client_factory):
    def handler(request):
        raise httpx.ConnectError("boom", request=request)

    c = _tg_client(client_factory, handler)
    r = c.post("/api/leads", json=lead())
    assert r.status_code == 200 and row(c, r.json()["lead_id"])["notification_status"] == "failed"
