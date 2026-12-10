"""The strip "Fill in contract details (optional)" belongs to the conversation that produced the request: it goes away with it."""
import re
from pathlib import Path

from tests.conftest import future, search_message

JS = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
INDEX = (Path(__file__).resolve().parent.parent / "static" / "index.html").read_text(encoding="utf-8")


def _function(name: str) -> str:
    start = JS.index(f"function {name}(")
    return JS[start:JS.index("\n}\n", start)]


def _lead(client, iso, card, **over):
    body = dict(client_name="Aliya Nurova", phone="+7 701 999 88 77", hotel_id=card["id"], nights=7, adults=2, check_in=iso,
                meal_plan=card["meal_plan"], room_id=card["room_id"], privacy_consent=True)
    body.update(over)
    return client.post("/api/leads", json=body)


# ── server: nothing about an earlier request travels into a new session ─────
def test_session_payload_never_carries_lead_data_and_reset_leaves_nothing(client):
    iso = future().isoformat()
    card = client.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"][0]
    lead = _lead(client, iso, card)
    assert lead.status_code == 200 and lead.json()["upload_token"] and lead.json()["lead_id"]
    before = client.get("/api/agent/session").json()
    assert not {"lead_id", "upload_token", "lead"} & set(before)                  # the token is handed out once, by POST /api/leads only
    assert client.post("/api/agent/reset", json={}).status_code == 200
    after = client.get("/api/agent/session").json()
    assert after == {"exists": False, "messages": [], "hotels": [], "slots": {}}


def test_a_repeated_request_from_a_reset_session_gets_no_token(client):
    iso = future().isoformat()
    card = client.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"][0]
    first = _lead(client, iso, card).json()
    assert first["upload_token"]
    client.post("/api/agent/reset", json={})                                       # a new session id: the old lead is no longer "ours"
    again = _lead(client, iso, card).json()
    assert again["duplicate"] is True and again["upload_token"] is None


# ── page: reset, expiry and reload all clear the stored request ──────────────
def test_new_route_clears_the_banner_and_the_stored_lead():
    clear = _function("clearConversationView")
    assert "clearLastLead()" in clear and "state.passportLead = null" in clear
    reset_handler = JS.split("$('reset-session-button').addEventListener")[1].split("\n});")[0]
    assert "clearConversationView()" in reset_handler                              # «Новый маршрут» goes through the shared wipe
    last = _function("clearLastLead")
    assert all(k in last for k in ("LAST_LEAD_ID", "LAST_LEAD_TOKEN", "LAST_LEAD_GUESTS")) and "renderPassportResume()" in last
    assert "classList.toggle('hidden', !lead)" in _function("renderPassportResume")      # no stored lead -> the strip carries `hidden`


def test_session_expiry_and_a_missing_session_on_load_clear_it_too():
    send = JS.split("async function sendMessage")[1].split("\n}\n")[0]
    assert re.search(r"session_expired\)?\s*\{[^}]*clearConversationView\(\)", send)       # expiry in a running tab
    init = JS.split("async function init")[1]
    assert re.search(r"\} else \{\s*clearLastLead\(\);", init)                      # F5 / next day: no server session -> no strip
    assert INDEX.count('id="passport-resume"') == 1 and 'class="passport-resume hidden"' in INDEX      # hidden until a stored lead exists
