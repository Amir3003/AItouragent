"""Audit CRIT-04 / CRIT-07: validated leads, server-side price, Telegram, masked logs."""

import calendar
import json
import logging
import time

import httpx
import pytest

import pricing_engine as pe
from catalog import build_catalog
from tests.conftest import future

HOTEL = next(h for h in build_catalog() if h.id == "htl-011")  # Atlantis The Royal Dubai


def lead(**over):
    body = dict(client_name="Aliya Nurova", phone="+7 701 999 88 77", hotel_id=HOTEL.id, nights=7, adults=2,
                check_in=future().isoformat(), meal_plan="BB", privacy_consent=True)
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


def test_lead_without_privacy_consent_is_rejected_and_nothing_is_stored(client):
    missing = {k: v for k, v in lead().items() if k != "privacy_consent"}
    for body in (missing, lead(privacy_consent=False), lead(privacy_consent="yes"), lead(privacy_consent=None)):
        r = client.post("/api/leads", json=body)
        assert r.status_code == 422, body.get("privacy_consent", "missing")
        errors = r.json()["errors"]
        assert errors[0]["field"] == "privacy_consent" and "Политикой конфиденциальности" in errors[0]["message"]    # a clear message
    assert client.app.state.db.list_leads() == []                                                              # no row, no notification


def test_lead_with_privacy_consent_is_accepted_and_the_consent_time_is_saved(client):
    before = time.time()
    r = client.post("/api/leads", json=lead(privacy_consent=True))
    assert r.status_code == 200
    stored = row(client, r.json()["lead_id"])
    accepted = calendar.timegm(time.strptime(stored["consent_accepted_at"], "%Y-%m-%d %H:%M:%S"))   # UTC "YYYY-MM-DD HH:MM:SS"
    assert before - 2 <= accepted <= time.time() + 2 and accepted == stored["created_ts"]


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


# ── Russian Telegram template ────────────────────────────────────────────────
def _full_lead(**over):
    data = dict(id=7, client_name="Алия Нурова", phone="+7 701 999 88 77", hotel_name="Atlantis The Royal Dubai",
                country="UAE", resort="Dubai", room_name="Superior City View", meal_plan="AI", check_in="2027-01-20",
                check_out="2027-01-27", nights=7, adults=2, children=2, children_ages=[6, 9], airline="Flydubai",
                flight_number="FZ-312", dep_iata="NQZ", arr_iata="DXB", dep_time="08:35", ret_time="15:20",
                total_price_kzt=3786000, total_price_usd=7572, hotel_price_kzt=3000000, meal_price_kzt=300000,
                flight_price_kzt=486000, comment=None)
    data.update(over)
    return data


def test_telegram_template_is_fully_russian_and_matches_spec():
    from notifications import format_lead_message

    text = format_lead_message(_full_lead(has_valid_passports=1, lead_grade="hot"))
    nb = "\u00a0"
    lines = text.split("\n")
    assert lines[:12] == [
        "🆕 <b>Новая заявка Lanvek AI #7</b> · 🔥 Горячий лид",
        "",
        "👤 <b>Клиент:</b> Алия Нурова",
        "📞 <b>Телефон:</b> +7 701 999 88 77",
        "",
        "🏨 <b>Отель:</b> Atlantis The Royal Dubai — ОАЭ, Дубай",
        "🛏 <b>Номер и питание:</b> Superior City View · 🍽 Всё включено (AI)",
        "📅 <b>Даты:</b> 20.01.2027 → 27.01.2027 (7 ноч.)",
        "👥 <b>Гости:</b> Взрослых: 2, детей: 2 (возраст: 6, 9)",
        "✈️ <b>Перелёт:</b> Flydubai FZ-312 (NQZ — DXB), вылет 08:35, обратно 15:20",
        "🛂 <b>Загранпаспорта:</b> есть у всех (срок ≥ 6 мес.)",
        f"💰 <b>Итого: 3{nb}786{nb}000 ₸</b> (~$7{nb}572)",
    ]
    # the card ends with the indicative-total disclaimer: no WhatsApp template, no <pre> block
    assert lines[12:] == ["<i>Расчёт индикативный — требуется подтверждение тарифа менеджером</i>"]
    assert "WhatsApp" not in text and "<pre>" not in text and "Здравствуйте" not in text
    for english in ("New", "lead", "Adults", "nights", "Total", "Hotel:", "indicative"):
        assert english not in text


def test_telegram_passport_status_and_grade_badges():
    from notifications import format_lead_message

    cold = format_lead_message(_full_lead(has_valid_passports=0, passport_notes="ребёнку <оформляем>", lead_grade="cold"))
    assert "🧊 Требует подготовки документов" in cold
    assert "🛂 <b>Загранпаспорта:</b> не у всех / нужно проверить — ребёнку &lt;оформляем&gt;" in cold
    warm = format_lead_message(_full_lead(has_valid_passports=None, lead_grade="warm"))
    assert "🟡 Тёплый лид" in warm and "Загранпаспорта:</b> не уточнено" in warm
    assert "🟡 Тёплый лид" in format_lead_message(_full_lead())  # legacy rows without a grade read as warm


def test_telegram_message_always_fits_the_limit():
    from notifications import TELEGRAM_LIMIT, format_lead_message

    text = format_lead_message(_full_lead(client_name="<" * 100, comment="<" * 500, passport_notes="<" * 300,
                                          has_valid_passports=0, lead_grade="cold"))
    assert len(text) <= TELEGRAM_LIMIT
    assert "<pre>" not in text and text.endswith("менеджером</i>")


def test_telegram_template_escapes_html_and_handles_edge_cases():
    from notifications import format_lead_message

    evil = format_lead_message(_full_lead(client_name="<script>x</script> & \"q\"", room_name="<b>Suite</b>",
                                          comment="<a href='x'>click</a>", children=0, children_ages=[]))
    assert "<script>" not in evil and "&lt;script&gt;x&lt;/script&gt; &amp; &quot;q&quot;" in evil
    assert "&lt;b&gt;Suite&lt;/b&gt;" in evil and "&lt;a href=&#x27;x&#x27;&gt;" in evil
    assert "Взрослых: 2, детей: 0\n" in evil and "возраст" not in evil
    assert "💬 <b>Комментарий:</b>" in evil
    assert "Всё включено" in format_lead_message(_full_lead(meal_plan="AI")) and "Завтраки (BB)" in format_lead_message(_full_lead(meal_plan="BB"))


def test_telegram_receives_russian_message_for_a_real_lead(client_factory):
    seen = []

    def handler(request):
        seen.append(json.loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True})

    c = _tg_client(client_factory, handler)
    r = c.post("/api/leads", json=lead(comment="окно у прохода"))
    assert r.status_code == 200
    text = seen[0]
    q = expected_quote()
    assert f"Новая заявка Lanvek AI #{r.json()['lead_id']}" in text
    assert "<b>Отель:</b> Atlantis The Royal Dubai — ОАЭ, Дубай" in text
    assert "Взрослых: 2, детей: 0" in text and "Завтраки (BB)" in text and "(7 ноч.)" in text
    assert "(NQZ — DXB)" in text and "окно у прохода" in text
    assert "🟡 Тёплый лид" in text and "<pre>" not in text and "WhatsApp" not in text
    assert f"{q.total_price_kzt:,}".replace(",", " ") in text


def test_lead_with_unresolvable_room_is_a_clean_422_not_a_500(client, monkeypatch):
    """Audit: next(...) without a default raised StopIteration (HTTP 500) if the priced room was not among the hotel's rooms."""
    real = pe.price_package

    def ghost_room(*args, **kwargs):
        return real(*args, **kwargs).model_copy(update={"room_id": "room-does-not-exist"})

    monkeypatch.setattr(pe, "price_package", ghost_room)
    r = client.post("/api/leads", json=lead(phone="+7 701 222 33 44"))
    assert r.status_code == 422 and r.json() == {"status": "error", "message": "Unknown room_id for this hotel."}
    assert client.app.state.db.find_recent_duplicate_lead("77012223344", HOTEL.id, future().isoformat(), 0) is None   # nothing was stored
