"""ROUND 6: «нет, покажи Испанию» is a CHOICE of a country, never an exclusion.

A leading «нет / не / жоқ / no» plus a verb of choosing or showing («покажи», «давай», «лучше», «хочу», «также», «let's», «көрсет»…) switches
the destination (the old country is cleared, the new one is priced at once). A country lands in `excluded_countries` only after an explicit
ban: «без», «кроме», «не в Испанию», «Испанию не надо / не предлагай», «исключи», «without», «except», «Испаниясыз».
"""

from __future__ import annotations

from datetime import date

import pytest

from agents import advisor
from schemas import SessionState
from tests.conftest import run
from tests.test_pipeline_llm import Harness, chat_ok

TODAY = date(2026, 12, 5)
GERMANY = {"ru": "хочу в Германию в мае на 7 ночей, нас двое", "kk": "Германияға мамырда 7 түн, екеуміз", "en": "Germany in May for 7 nights, two of us"}


@pytest.fixture()
def talk(client):
    def go(turns, lang="ru"):
        state = SessionState()
        resp = None
        for t in turns:
            resp, state = run(client.app.state.pipeline.handle(state, t, lang=lang, today=TODAY))
        return resp, state
    return go


PICKS = [
    ("ru", "нет покажи испанию также", "Spain"),
    ("ru", "нет, давай лучше в испанию", "Spain"),
    ("ru", "нет лучше испанию", "Spain"),
    ("ru", "нет, хочу в испанию", "Spain"),
    ("ru", "нет, давай лучше в италию", "Italy"),
    ("ru", "а италию покажи тоже", "Italy"),
    ("ru", "покажи испанию также", "Spain"),
    ("ru", "а испанию покажи", "Spain"),
    ("kk", "жоқ, Испанияны көрсетші", "Spain"),
    ("kk", "жоқ, Испанияға барайық", "Spain"),
    ("en", "no show me Spain too", "Spain"),
    ("en", "no, let's do Spain", "Spain"),
    ("en", "no I'd rather Spain", "Spain"),
]


@pytest.mark.parametrize("lang,text,country", PICKS)
def test_a_reply_that_picks_a_country_switches_the_destination(talk, lang, text, country):
    resp, state = talk([GERMANY[lang], text], lang)
    assert resp.slots.destination_country == country and resp.slots.excluded_countries == []
    assert resp.results and {c.country for c in resp.results} == {country}
    assert "без: " not in resp.reply and "not Spain" not in resp.reply


def test_after_the_switch_the_old_country_is_gone_and_spain_is_priced(talk):
    resp, state = talk([GERMANY["ru"], "нет покажи испанию также"])
    assert resp.slots.destination_country == "Spain" and len(resp.results) == 5
    assert all(c.country == "Spain" for c in resp.results)
    assert "Germany" not in resp.slots.excluded_countries and resp.slots.nights == 7 and resp.slots.adults == 2


def test_the_switch_does_not_become_an_exclusion_on_the_next_turn(talk):
    resp, state = talk([GERMANY["ru"], "нет покажи испанию также", "а в мае какая погода"])
    assert state.context.excluded_countries == []


BANS = [
    ("ru", "куда угодно, но без Испании"),
    ("ru", "только не в Испанию"),
    ("ru", "Испанию не надо"),
    ("ru", "не предлагай Испанию"),
    ("ru", "кроме Испании"),
    ("ru", "исключи Испанию"),
    ("ru", "нет, без Испании"),
    ("en", "anywhere in May 7 nights two of us, without Spain"),
    ("en", "anywhere in May 7 nights two of us, except Spain"),
    ("kk", "мамырда 7 түн екеуміз, Испаниясыз"),
]


@pytest.mark.parametrize("lang,text", BANS)
def test_an_explicit_ban_excludes_the_country(talk, lang, text):
    sig = advisor.parse_signals(text, TODAY)
    assert sig.excluded == ["Spain"] and sig.picked == []
    resp, _ = talk([text], lang)
    assert resp.slots.excluded_countries == ["Spain"] and resp.slots.destination_country is None
    assert not any(c.country == "Spain" for c in resp.results)


def test_the_parser_flags_the_pick_not_the_ban():
    for text in ("нет покажи испанию также", "нет, давай лучше в германию", "а италию покажи тоже"):
        sig = advisor.parse_signals(text, TODAY)
        assert sig.excluded == [], text
    assert advisor.parse_signals("нет покажи испанию также", TODAY).picked == ["Spain"]


def test_a_llm_that_puts_the_picked_country_into_excluded_is_overruled():
    h = Harness(lambda n, req: chat_ok({"excluded_countries": ["Spain"], "destination_country": None}))

    async def go():
        try:
            state = SessionState()
            _, state = await h.say("Germany in May for 7 nights, two of us", state, lang="ru")
            return await h.say("нет покажи испанию также", state, lang="ru")
        finally:
            await h.http.aclose()

    resp, state = run(go())
    assert "Spain" not in resp.slots.excluded_countries and resp.slots.destination_country == "Spain"
