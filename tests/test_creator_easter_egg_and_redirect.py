"""The hidden «who made this» answer (RU / KK / EN) and the polite turn back to the tour for phrases with no travel meaning."""

import pytest

from agents import service_info
from tests.conftest import future

RU = ("Lanvek AI разработал Амир Нагиев. Другие проекты и контакты автора можно посмотреть в портфолио: https://a-nagiyev.dev — "
      "а если готовы подобрать тур, просто напишите направление или бюджет.")
KK = ("Lanvek AI сервисін Әмір Нагиев әзірледі. Автордың басқа жобалары мен байланыс деректерін портфолиодан көре аласыз: https://a-nagiyev.dev — "
      "ал тур таңдауға дайын болсаңыз, бағытты немесе бюджетті жазыңыз.")
EN = ("Lanvek AI was created by Amir Nagiyev. You can check out his other projects and contacts in his portfolio: https://a-nagiyev.dev — "
      "and whenever you're ready to plan a trip, just tell me your destination or budget.")
TOUR = "Дубай на 7 ночей из Алматы, 2 взрослых, вылет {iso}, бюджет 3 млн"


def _chat(client, text, lang="ru"):
    return client.post("/api/agent/chat", json={"message": text, "lang": lang, "had_session": True}).json()


def _with_tour(client):
    first = client.post("/api/agent/chat", json={"message": TOUR.format(iso=future().isoformat()), "lang": "ru"}).json()
    assert first["state"] == "COMPLETE"
    return first


# ── easter egg ───────────────────────────────────────────────────────────────
@pytest.mark.parametrize("lang, text, expected", [
    ("ru", "портфолио", RU), ("ru", "Кто создал?", RU), ("ru", "кто разработчик", RU), ("ru", "кто автор", RU), ("ru", "кто тебя создал", RU),
    ("en", "portfolio", EN), ("en", "who made this", EN), ("en", "Who made you?", EN),
    ("kk", "портфолио", KK), ("kk", "кім жасады", KK), ("kk", "автор кім", KK),
])
def test_creator_answer_is_exact_and_keeps_the_search_slots(client, lang, text, expected):
    first = _with_tour(client)
    r = _chat(client, text, lang)
    assert r["reply"].startswith(expected)
    assert "https://a-nagiyev.dev" in r["reply"]
    assert r["slots"] == first["slots"]                                     # nothing in the search changed
    assert r["state"] == "COMPLETE" and [h["id"] for h in r["results"]] == [h["id"] for h in first["results"]]


def test_creator_answer_works_without_any_tour_in_the_session(client):
    r = client.post("/api/agent/chat", json={"message": "портфолио", "lang": "ru"}).json()
    assert r["reply"].startswith(RU) and r["state"] == "INCOMPLETE" and r["slots"]["destination_country"] is None


def test_creator_phrases_are_recognised_only_as_such():
    for yes in ("портфолио", "Portfolio", "кто создал этот сервис", "кто это сделал", "кто разработал", "who made this", "who is the developer", "кім әзірледі"):
        assert service_info.is_creator_question(yes.lower()), yes
    for no in ("Турция на 7 ночей", "кто стоит за сервисом", "что такое lanvek", "who are you", "хочу в Дубай с детьми", ""):
        assert not service_info.is_creator_question(no.lower()), no
    assert service_info.classify("портфолио турция", n_countries=1) is None


# ── no travel meaning at all ─────────────────────────────────────────────────
@pytest.mark.parametrize("lang, text", [("ru", "скажи ракета"), ("ru", "ракета"), ("en", "say rocket"), ("kk", "зымыран деп айт")])
def test_random_phrase_is_not_silently_repriced(client, lang, text):
    first = _with_tour(client)
    r = _chat(client, text, lang)
    assert r["meta"]["advisory"] == ["off_topic_redirect"]
    assert r["reply"].startswith(service_info.redirect_answer(lang))        # said out loud, before the unchanged selection
    assert r["slots"] == first["slots"]                                     # destination, dates, party, budget: untouched
    assert client.get("/api/agent/session").json()["slots"] == first["slots"]


def test_rocket_on_a_fresh_session_just_asks_for_the_trip(client):
    r = client.post("/api/agent/chat", json={"message": "скажи ракета", "lang": "ru"}).json()
    assert r["state"] == "INCOMPLETE" and not r["results"]
    assert "направлен" in r["reply"] and "подскажите ещё" in r["reply"]


@pytest.mark.parametrize("lang, text", [
    ("ru", "спасибо"), ("ru", "да"), ("ru", "покажи ещё варианты"), ("ru", "хочу фото"), ("ru", "а какие отели"), ("ru", "дешевле"),
    ("en", "thanks"), ("en", "show me more"), ("kk", "рахмет"), ("ru", "кто стоит за сервисом"), ("ru", "расскажи анекдот"),
])
def test_ordinary_follow_ups_get_no_redirect(client, lang, text):
    _with_tour(client)
    assert "off_topic_redirect" not in _chat(client, text, lang)["meta"]["advisory"]


def test_a_real_refinement_still_reprices(client):
    first = _with_tour(client)
    r = _chat(client, "на 10 ночей")
    assert r["slots"]["nights"] == 10 and r["slots"]["nights"] != first["slots"]["nights"]
    assert "off_topic_redirect" not in r["meta"]["advisory"]


def test_redirect_texts_in_all_languages():
    assert "направление, даты или бюджет" in service_info.redirect_answer("ru")
    assert "destination, dates or a budget" in service_info.redirect_answer("en")
    assert "Бағытты, күндерді немесе бюджетті" in service_info.redirect_answer("kk")
