"""Live-test bugs: a session that ran out of TTL must leave nothing behind, the polite wording, and the page-side wipe."""

from pathlib import Path

from schemas import SessionState
from security import SESSION_COOKIE
from tests.conftest import future, search_message

STATIC = Path(__file__).resolve().parent.parent / "static"


def _chat(client, text, *, had_session=False, history=None, lang="ru", cookie=None):
    body = {"message": text, "lang": lang, "had_session": had_session}
    if history:
        body["history"] = history
    return client.post("/api/agent/chat", json=body, headers={"Cookie": cookie} if cookie else None)


def _sid(response) -> str:
    return response.headers["set-cookie"].split(";")[0].split("=", 1)[1].split(".")[0]


def _expire(client, sid, **changes):
    db = client.app.state.db
    state = db.get_session(sid)
    if changes:
        state = state.model_copy(update=changes)
    db.save_session(sid, state, ttl_s=1, now=1_000)                  # long expired, but the row is still in the table


# ── 1. the TTL ran out ───────────────────────────────────────────────────────
def test_expired_session_is_wiped_before_the_new_message_is_parsed(client):
    first = _chat(client, f"Дубай на 7 ночей из Алматы, 2 взрослых, вылет {future().isoformat()}, бюджет 3 млн")
    old_sid = _sid(first)
    assert first.json()["slots"]["destination_country"] == "UAE"
    _expire(client, old_sid, last_suggested_countries=["Turkey", "Egypt"])

    r = _chat(client, "нужен отель", had_session=True)
    data = r.json()
    assert data["meta"]["session_expired"] is True
    slots = data["slots"]
    assert slots["destination_country"] is None and slots["check_in"] is None and slots["budget_kzt"] is None
    assert slots["departure_city"] is None and slots["nights"] is None and slots["adults"] is None
    new_sid = _sid(r)
    assert new_sid != old_sid                                         # a new session: the old transcript is not continued
    db = client.app.state.db
    assert db.get_session(old_sid) is None and db.count_sessions() == 1
    stored = db.get_session(new_sid)
    assert stored.last_suggested_countries == [] and [m.role for m in stored.messages] == ["user", "assistant"]


def test_expired_session_ignores_client_supplied_history(client, monkeypatch):
    seen = {}
    pipeline = client.app.state.pipeline
    real = pipeline.handle

    async def spy(state, message, **kw):
        seen["history"], seen["context"] = kw["client_history"], state.context
        return await real(state, message, **kw)

    monkeypatch.setattr(pipeline, "handle", spy)
    first = _chat(client, "Турция на 7 ночей")
    _expire(client, _sid(first))
    old_turns = [{"role": "user", "content": "Мальдивы на 10 ночей, бюджет 9 млн"}]
    assert _chat(client, "добрый день", had_session=True, history=old_turns).json()["meta"]["session_expired"] is True
    assert list(seen["history"]) == [] and seen["context"].destination_country is None
    # without the expiry flag the client's history is still passed through unchanged
    _chat(client, "добрый день", had_session=False, history=old_turns)
    assert len(seen["history"]) == 1


def test_expiry_is_flagged_only_when_the_page_remembered_a_conversation(client):
    first = _chat(client, "Турция на 7 ночей")
    assert first.json()["meta"]["session_expired"] is False           # first message ever
    sid = _sid(first)
    assert _chat(client, "из Алматы", had_session=True).json()["meta"]["session_expired"] is False   # live session
    _expire(client, sid)
    quiet = _chat(client, "Египет", had_session=False)                # no hint on the page: nothing to announce
    assert quiet.json()["meta"]["session_expired"] is False and quiet.json()["slots"]["destination_country"] == "Egypt"


def test_expired_and_purged_session_without_cookie_is_flagged_too(client_factory):
    c = client_factory()
    c.cookies.clear()                                                  # cookie and row are both gone
    r = _chat(c, "Тайланд на 5 ночей", had_session=True)
    assert r.json()["meta"]["session_expired"] is True and r.json()["slots"]["destination_country"] == "Thailand"
    assert _chat(c, "Бали", had_session=False).json()["meta"]["session_expired"] is False


def test_reset_then_first_message_is_not_reported_as_expiry(client):
    _chat(client, "Турция на 7 ночей")
    client.post("/api/agent/reset", json={})
    assert _chat(client, "Египет на 5 ночей", had_session=False).json()["meta"]["session_expired"] is False


def test_session_survives_normally_between_messages(client):
    _chat(client, "Турция на 7 ночей из Алматы")
    r = _chat(client, "2 взрослых", had_session=True).json()
    assert r["meta"]["session_expired"] is False
    assert r["slots"]["destination_country"] == "Turkey" and r["slots"]["adults"] == 2


def test_page_wipes_its_own_state_on_the_expiry_flag():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "had_session: Boolean(store.get(SESSION_HINT_KEY))" in js
    send = js.split("async function sendMessage")[1].split("$('search-form')")[0]
    assert "data.meta.session_expired" in send and "clearConversationView();" in send and "t('session_expired')" in send
    wipe = js.split("function clearConversationView()")[1].split("$('reset-session-button')")[0]
    for part in ("store.remove(SESSION_HINT_KEY)", "messagesEl.replaceChildren()", "state.results = []", "state.slots = null",
                 "state.leadComment = null", "renderEmpty('awaiting')"):
        assert part in wipe
    assert "clearConversationView();" in js.split("$('reset-session-button')")[1]       # «Новый маршрут» uses the same wipe


# ── 3. polite wording of the missing-parameters hint ─────────────────────────
def test_missing_parameters_hint_is_polite():
    r = None
    from fastapi.testclient import TestClient
    from main import create_app
    import tempfile
    from tests.conftest import make_settings

    with TestClient(create_app(make_settings(Path(tempfile.mkdtemp())))) as c:
        r = _chat(c, "Турция").json()
    assert "Чтобы посчитать пакет, подскажите ещё:" in r["reply"]
    assert "подскажи ещё" not in r["reply"]


def test_no_informal_hint_left_in_sources():
    for name in ("agents/advisor.py", "agents/messages.py", "agents/critic.py", "static/i18n.js", "static/app.js"):
        text = (Path(__file__).resolve().parent.parent / name).read_text(encoding="utf-8")
        assert "подскажи ещё" not in text and "подскажи еще" not in text, name


# ── 2. ages equal to the number of children ──────────────────────────────────
def test_three_children_aged_3_5_and_7_end_to_end(client):
    r = _chat(client, f"Турция на 7 ночей из Алматы, вылет {future().isoformat()}, 2 взр 3 ребенка 3 5 и 7 лет, бюджет 6 млн").json()
    assert r["slots"]["adults"] == 2 and r["slots"]["children"] == 3 and r["slots"]["children_ages"] == [3, 5, 7]
