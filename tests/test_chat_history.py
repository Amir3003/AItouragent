"""AI chat history: every message is stored, linked to the lead, and visible (and deletable) in the manager panel."""

from __future__ import annotations

import pytest

from security import ADMIN_COOKIE

from tests.test_admin import PASSWORD, make_lead

ADMIN_ENDPOINTS = [("get", "/api/admin/leads/1/chat"), ("get", "/api/admin/sessions"),
                   ("get", "/api/admin/sessions/abc/chat"), ("delete", "/api/admin/sessions/abc")]


def chat(c, text, lang="ru"):
    r = c.post("/api/agent/chat", json={"message": text, "lang": lang})
    assert r.status_code == 200, r.text
    return r.json()


@pytest.fixture
def admin(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
    return c


@pytest.mark.parametrize("method,path", ADMIN_ENDPOINTS)
def test_chat_admin_endpoints_need_the_admin_session(client_factory, method, path):
    c = client_factory(admin_password=PASSWORD)
    assert getattr(c, method)(path).status_code == 401


def test_every_message_and_reply_is_stored(admin):
    chat(admin, "Аргентина есть?")
    chat(admin, "Нужна ли виза в Черногорию?")
    sessions = admin.get("/api/admin/sessions").json()["sessions"]
    assert len(sessions) == 1 and sessions[0]["messages"] == 4 and sessions[0]["lead_id"] is None
    assert sessions[0]["preview"].startswith("Аргентина")
    rows = admin.get(f"/api/admin/sessions/{sessions[0]['session_id']}/chat").json()["messages"]
    assert [r["role"] for r in rows] == ["user", "assistant", "user", "assistant"]
    assert rows[0]["content"] == "Аргентина есть?" and "Аргентина есть" in rows[1]["content"]
    assert rows[1]["state"] == "INCOMPLETE"


def test_a_logging_failure_never_breaks_the_chat(admin, monkeypatch):
    def boom(*a, **k):
        raise RuntimeError("db is down")
    monkeypatch.setattr(admin.app.state.db, "add_chat_messages", boom)
    data = chat(admin, "Привет")
    assert data["reply"]


def test_the_lead_gets_the_whole_conversation(admin):
    chat(admin, "Турция на 7 ночей, 2 взрослых")
    chat(admin, "Спасибо")
    lead_id = make_lead(admin)
    chat(admin, "А что с визой?")                       # a message after the lead stays linked to it
    rows = admin.get(f"/api/admin/leads/{lead_id}/chat").json()
    assert rows["count"] == 6 and rows["messages"][0]["content"] == "Турция на 7 ночей, 2 взрослых"
    listing = admin.get("/api/admin/leads").json()["leads"]
    assert next(x for x in listing if x["id"] == lead_id)["chat_count"] == 6
    only_with = admin.get("/api/admin/sessions?filter=with_lead").json()["sessions"]
    assert len(only_with) == 1 and only_with[0]["lead_id"] == lead_id
    assert admin.get("/api/admin/sessions?filter=without_lead").json()["sessions"] == []


def test_filters_search_and_delete(client_factory):
    c = client_factory(admin_password=PASSWORD)
    c.post("/api/admin/login", json={"password": PASSWORD})
    chat(c, "Аргентина есть?")
    for name in [k for k in c.cookies.keys() if k != ADMIN_COOKIE]:       # a second guest: new browser session
        c.cookies.delete(name)
    chat(c, "Сколько стоит в Турцию?")
    both = c.get("/api/admin/sessions").json()["sessions"]
    assert len(both) == 2
    found = c.get("/api/admin/sessions", params={"q": "аргентин"}).json()["sessions"]
    assert len(found) == 1 and found[0]["preview"].startswith("Аргентина")
    assert c.get("/api/admin/sessions", params={"q": "ничего-подобного"}).json()["sessions"] == []
    sid = found[0]["session_id"]
    assert c.delete(f"/api/admin/sessions/{sid}").json()["deleted"] == 2
    assert c.get(f"/api/admin/sessions/{sid}/chat").status_code == 404
    assert c.delete(f"/api/admin/sessions/{sid}").status_code == 404
    assert len(c.get("/api/admin/sessions").json()["sessions"]) == 1


def test_deleting_a_lead_keeps_its_chat_as_an_unlinked_dialogue(admin):
    chat(admin, "Привет, нужна Турция")
    lead_id = make_lead(admin)
    assert admin.delete(f"/api/admin/leads/{lead_id}").status_code == 200
    sessions = admin.get("/api/admin/sessions").json()["sessions"]
    assert len(sessions) == 1 and sessions[0]["lead_id"] is None
