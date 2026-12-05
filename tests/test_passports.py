"""Passport qualification (PR 1): parser, dialogue, lead grading, migration v3 and the no-emoji web UI rule."""

import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

from agents.rule_parser import parse_message
from db import MIGRATIONS, Database
from schemas import (
    PASSPORT_MIN_VALIDITY_DAYS,
    SUPPORTED_COUNTRIES,
    ExtractedTravelSlots,
    LeadCreateRequest,
    SessionState,
    TravelContext,
    compute_lead_grade,
    passport_min_valid_until,
)
from tests.conftest import future, search_message
from tests.test_leads import HOTEL, lead, row

ROOT = Path(__file__).resolve().parent.parent
ASK = ("has_valid_passports",)


def _chat(client, text, lang="ru"):
    r = client.post("/api/agent/chat", json={"message": text, "lang": lang})
    assert r.status_code == 200
    return r.json()


# ── schemas ──────────────────────────────────────────────────────────────────
def test_new_fields_are_optional_and_never_block_the_search():
    ctx = TravelContext()
    assert ctx.has_valid_passports is None and ctx.passport_notes is None
    assert "has_valid_passports" not in ctx.missing_fields() and "passport_notes" not in ctx.missing_fields()
    assert ExtractedTravelSlots().has_valid_passports is None
    with pytest.raises(ValueError):
        TravelContext(passport_notes="x" * 301)
    # an over-long LLM note is trimmed instead of failing the whole extraction
    assert len(ExtractedTravelSlots(passport_notes="x" * 500).passport_notes) == 300
    assert ExtractedTravelSlots(passport_notes="   ").passport_notes is None


def test_sessions_saved_before_the_feature_still_load():
    old = ('{"context": {"destination_country": "Turkey", "children": 0, "children_ages": [], "preferences": []},'
           ' "messages": [], "last_state": null, "last_missing": [], "last_hotels": []}')
    state = SessionState.model_validate_json(old)
    assert state.context.has_valid_passports is None
    assert state.passport_asked is False and state.passport_pending is False


def test_passport_validity_table_covers_every_country_and_adds_180_days():
    assert set(PASSPORT_MIN_VALIDITY_DAYS) == set(SUPPORTED_COUNTRIES)
    out = date(2027, 1, 27)
    assert passport_min_valid_until("UAE", out) == out + timedelta(days=180) == date(2027, 7, 26)
    assert passport_min_valid_until("Narnia", out) == date(2027, 7, 26)  # unknown country: the safe default


# ── rule parser ──────────────────────────────────────────────────────────────
@pytest.mark.parametrize("text,expected", [
    ("да, у всех есть", True),
    ("Да", True),
    ("у всех действующие, срок до 2031", True),
    ("yes, everyone has valid passports", True),
    ("yes", True),
    ("иә, барлығында бар", True),
    ("нет", False),
    ("у ребёнка нет, оформляем", False),
    ("паспорта до 2030, ребёнку оформляем", False),
    ("у мужа паспорт истекает в марте", False),
    ("no, my son's passport is expiring", False),
    ("not all of us have one", False),
    ("жоқ, балаға рәсімдеп жатырмыз", False),
    ("пока не знаю", None),
    ("not sure yet", None),
    ("а что с пляжем?", None),
])
def test_parser_reads_the_answer_to_the_passport_question(text, expected):
    slots = parse_message(text, today=date(2026, 12, 3), expecting=ASK).slots
    assert slots.has_valid_passports is expected


def test_negative_answer_keeps_the_detail_and_nothing_else():
    res = parse_message("паспорта до 2030, ребёнку оформляем", today=date(2026, 12, 3), expecting=ASK)
    assert res.slots.has_valid_passports is False
    assert res.slots.passport_notes == "паспорта до 2030, ребёнку оформляем"
    assert res.slots.budget_kzt is None and res.slots.check_in is None and res.slots.children is None


def test_plain_yes_does_not_store_a_note():
    assert parse_message("да, у всех есть", today=date(2026, 12, 3), expecting=ASK).slots.passport_notes is None


def test_bare_no_or_yes_is_ignored_unless_the_question_is_pending():
    for text in ("нет", "да", "no", "yes"):
        assert parse_message(text, today=date(2026, 12, 3)).slots.has_valid_passports is None
    # an explicit passport mention is enough even without a pending question
    assert parse_message("паспорта у всех есть", today=date(2026, 12, 3)).slots.has_valid_passports is True


def test_long_unrelated_message_while_pending_is_not_a_passport_answer():
    msg = "нет, лучше Египет на 10 ночей, двое взрослых, бюджет 2 млн тенге с вылетом из Алматы в феврале"
    slots = parse_message(msg, today=date(2026, 12, 3), expecting=ASK).slots
    assert slots.has_valid_passports is None and slots.destination_country == "Egypt"


# ── dialogue ─────────────────────────────────────────────────────────────────
def _expected_until(iso: str, nights: int = 7) -> str:
    return (date.fromisoformat(iso) + timedelta(days=nights + 180)).strftime("%d.%m.%Y")


HINT_RU = "Для вылета загранпаспорта должны действовать не менее 6 месяцев после возвращения (до {until}) — статус паспортов можно отметить в заявке."
INVITE_RU = "Выберите подходящий отель ниже и нажмите «Оставить заявку»"


def test_selection_ends_with_statements_and_an_invitation_never_with_an_open_question(client):
    iso = future().isoformat()
    first = _chat(client, search_message(iso, country="Dubai"), lang="ru")
    assert first["state"] == "COMPLETE" and first["results"]
    assert "has_valid_passports" not in first["missing_fields"]
    assert HINT_RU.format(until=_expected_until(iso)) in first["reply"]
    last = first["reply"].split("\n\n")[-1]
    assert last.startswith(INVITE_RU) and "?" not in last
    assert "Подскажите, у всех ли" not in first["reply"]           # the dangling question is gone
    assert client.app.state.db.count_sessions() == 1

    again = _chat(client, "покажи ещё 5 звёзд", lang="ru")
    assert "загранпаспорта должны" not in again["reply"]           # the rule is stated once per session
    assert again["reply"].split("\n\n")[-1].startswith(INVITE_RU)


def test_nothing_about_passports_before_the_search_is_complete(client):
    reply = _chat(client, "Дубай на 7 ночей", lang="ru")
    assert reply["state"] == "INCOMPLETE" and "загранпаспорта" not in reply["reply"]


def test_volunteered_answer_is_stored_acknowledged_and_the_invitation_stays_last(client):
    _chat(client, search_message(future().isoformat(), country="Dubai"), lang="ru")
    answer = _chat(client, "паспорта у всех есть", lang="ru")
    assert answer["slots"]["has_valid_passports"] is True and answer["slots"]["passport_notes"] is None
    assert answer["state"] == "COMPLETE" and "документы в порядке" in answer["reply"]
    assert answer["reply"].split("\n\n")[-1].startswith(INVITE_RU)
    assert client.get("/api/agent/session").json()["slots"]["has_valid_passports"] is True


def test_negative_answer_keeps_the_note_and_the_search_results(client):
    iso = future().isoformat()
    first = _chat(client, search_message(iso, country="Dubai"), lang="ru")
    answer = _chat(client, "ребёнку паспорт оформляем", lang="ru")
    assert answer["slots"]["has_valid_passports"] is False
    assert answer["slots"]["passport_notes"] == "ребёнку паспорт оформляем"
    assert [r["id"] for r in answer["results"]] == [r["id"] for r in first["results"]]
    assert "Менеджер подскажет по срокам оформления" in answer["reply"]
    assert "загранпаспорта: нужна подготовка (ребёнку паспорт оформляем)" in answer["meta"]["lead_comment"]


def test_english_hint_and_kazakh_acknowledgement(client_factory):
    en = client_factory()
    iso = future().isoformat()
    reply = _chat(en, search_message(iso, country="Dubai"), lang="en")["reply"]
    assert f"Passports must stay valid for at least 6 months after the return date (until {_expected_until(iso)})" in reply
    assert reply.rstrip().endswith("into the request.") and "?" not in reply.split("\n\n")[-1]
    kk = client_factory()
    _chat(kk, search_message(iso, country="Dubai"), lang="kk")
    assert "Тамаша" in _chat(kk, "паспорта у всех есть", lang="kk")["reply"]


def test_hint_is_skipped_when_the_answer_is_already_known(client):
    iso = future().isoformat()
    first = _chat(client, search_message(iso, country="Dubai") + ", паспорта у всех есть", lang="ru")
    assert first["slots"]["has_valid_passports"] is True
    assert "загранпаспорта должны" not in first["reply"]


# ── leads & grading ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("passports,grade", [(True, "hot"), (None, "warm"), (False, "cold")])
def test_lead_grade_is_computed_on_the_server(client, passports, grade):
    body = lead(phone=f"+7 701 555 66 {10 + (passports is True) + 2 * (passports is False)}",
                has_valid_passports=passports, passport_notes="паспорта до 2030, ребёнку оформляем")
    r = client.post("/api/leads", json=body)
    assert r.status_code == 200
    stored = row(client, r.json()["lead_id"])
    assert stored["lead_grade"] == grade
    assert stored["has_valid_passports"] == (None if passports is None else int(passports))
    assert stored["passport_notes"] == "паспорта до 2030, ребёнку оформляем"


def test_client_cannot_dictate_the_grade_and_old_clients_still_work(client):
    r = client.post("/api/leads", json=lead(lead_grade="hot", phone="+7 701 222 33 44"))
    assert r.status_code == 200
    stored = row(client, r.json()["lead_id"])
    assert stored["lead_grade"] == "warm" and stored["has_valid_passports"] is None and stored["passport_notes"] is None


def test_lead_validation_of_passport_fields(client):
    assert client.post("/api/leads", json=lead(passport_notes="x" * 301)).status_code == 422
    assert client.post("/api/leads", json=lead(has_valid_passports="maybe")).status_code == 422
    assert LeadCreateRequest.model_validate({**lead(), "passport_notes": "a\x00b"}).passport_notes == "ab"


def test_compute_lead_grade_rules():
    assert compute_lead_grade(True, slots_complete=True, phone_valid=True) == "hot"
    assert compute_lead_grade(True, slots_complete=False, phone_valid=True) == "warm"
    assert compute_lead_grade(True, slots_complete=True, phone_valid=False) == "warm"
    assert compute_lead_grade(None, slots_complete=True, phone_valid=True) == "warm"
    assert compute_lead_grade(False, slots_complete=True, phone_valid=True) == "cold"


def test_telegram_message_carries_grade_and_passports_without_whatsapp_block(client_factory):
    import json

    import httpx

    seen = []

    def handler(request):
        seen.append(json.loads(request.content)["text"])
        return httpx.Response(200, json={"ok": True})

    c = client_factory(telegram_bot_token="123:abc", telegram_chat_id="42", http_client=httpx.AsyncClient(
        transport=httpx.MockTransport(handler)))
    r = c.post("/api/leads", json=lead(has_valid_passports=False, passport_notes="ребёнку оформляем"))
    assert r.status_code == 200
    text = seen[0]
    assert "🧊 Требует подготовки документов" in text
    assert "🛂 <b>Загранпаспорта:</b> не у всех / нужно проверить — ребёнку оформляем" in text
    assert "<pre>" not in text and "WhatsApp" not in text and "Здравствуйте" not in text
    assert text.endswith("менеджером</i>")
    assert HOTEL.name in text


# ── migration v3 ─────────────────────────────────────────────────────────────
def test_migration_v3_upgrades_an_existing_v2_database_without_losing_leads(tmp_path):
    path = tmp_path / "old.db"
    conn = sqlite3.connect(path)
    for step in MIGRATIONS[:2]:
        conn.executescript(step)
    conn.execute("PRAGMA user_version = 2")
    conn.execute(
        "INSERT INTO leads (created_ts, client_name, phone, phone_digits, hotel_id, hotel_name, destination, "
        "departure_city, check_in, check_out, nights, adults, children, children_ages, meal_plan, room_id, room_name, "
        "flight_info, hotel_price_kzt, meal_price_kzt, flight_price_kzt, total_price_kzt, total_price_usd) "
        "VALUES (1, 'Old Lead', '+77010000000', '77010000000', 'h', 'H', 'D', 'Astana', '2027-01-01', '2027-01-08', "
        "7, 2, 0, '[]', 'BB', 'r', 'R', 'f', 1, 1, 1, 3, 1)"
    )
    conn.commit()
    conn.close()

    db = Database(path)
    assert db.migrate() == 6 and db.migrate() == 6
    lead_row = dict(db.get_lead(1))
    assert lead_row["client_name"] == "Old Lead"
    assert lead_row["has_valid_passports"] is None and lead_row["passport_notes"] is None and lead_row["lead_grade"] is None


# ── no emoji in the web UI ───────────────────────────────────────────────────
_PICTOGRAPHS = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿←-⇿⌀-⏿︎️‍]")


def _web_ui_files():
    files = [p for p in (ROOT / "static").iterdir() if p.suffix in {".html", ".js", ".css"}]
    files += [ROOT / "agents" / "messages.py", ROOT / "catalog.py", ROOT / "catalog_data.py"]
    return files


@pytest.mark.parametrize("path", _web_ui_files(), ids=lambda p: p.name)
def test_web_ui_and_assistant_copy_contain_no_emoji_or_pictographs(path):
    found = sorted(set(_PICTOGRAPHS.findall(path.read_text(encoding="utf-8"))))
    assert not found, f"{path.name} contains pictographic characters: {found}"


def test_only_the_telegram_template_uses_emoji():
    assert _PICTOGRAPHS.search((ROOT / "notifications.py").read_text(encoding="utf-8"))
    assert 'name="color-scheme" content="only light"' in (ROOT / "static" / "index.html").read_text(encoding="utf-8")


def test_booking_modal_offers_the_three_passport_choices_and_a_note():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    for value in ("yes", "no", "unknown"):
        assert f'name="passports" value="{value}"' in html
    assert 'id="passport-notes"' in html and 'maxlength="300"' in html
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "has_valid_passports" in js and "passport_notes" in js
