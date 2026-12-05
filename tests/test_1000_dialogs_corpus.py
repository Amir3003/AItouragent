"""BOTH synthetic corpora (2 x 1000 dialogues) through the real pipeline:
  v1  tests/data/synthetic_1000_dialogs.jsonl       — clean «dictionary» phrasing, 14 clusters
  v2  tests/data/synthetic_1000_natural_v2.jsonl    — live phrasing: case forms, typos, questions without «?», indirect questions, multi-turn

Every dialogue is replayed turn by turn with the context kept between the turns, and every reply is checked by
scripts/train_eval_1000.py: no invented month, answer-first for direct questions, all 20 countries on catalogue questions,
correct site / BETA / payment / contract / insurance / baggage statements, budget corridors, context resets, hotel cards
once the slots are complete. The run takes about a second, so it stays in the normal `pytest -v`.

Regenerate the datasets (the seeds are fixed, the output is reproducible):  python scripts/gen_dialogs_1000.py ; python scripts/gen_dialogs_v2_natural.py
Per-category table and the failing turns:                                python scripts/train_eval_1000.py --show 20
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import train_eval_1000 as ev  # noqa: E402
from schemas import SessionState  # noqa: E402
from tests.conftest import run  # noqa: E402

EXPECTED_CLUSTERS = {
    "01_catalog_overview": 80, "02_site_and_service": 100, "03_availability": 100, "04_visa": 90, "05_price_and_budget": 100,
    "06_flights": 70, "07_season_with_month": 80, "08_open_without_month": 80, "09_family": 70, "10_combined_and_themed": 60,
    "11_comparison": 50, "12_multi_turn_context": 60, "13_slang_typos_mixed": 40, "14_offtopic_and_provocations": 20,
}


EXPECTED_V2 = {"A_case_forms_and_typos": 250, "B_no_question_mark_colloquial": 250, "C_indirect_tour_conditions": 200, "D_multi_turn_live": 300}
STUB = ("Месяц вы пока не называли", "popular options", "алдымен танымал бағыттарды")


@pytest.fixture(scope="module")
def corpus():
    return ev.load()


@pytest.fixture(scope="module")
def corpus_v2():
    return ev.load(ev.DATA_V2)


def test_corpus_has_the_required_shape(corpus):
    assert len(corpus) == 1000
    assert Counter(d["lang"] for d in corpus) == {"ru": 600, "kk": 250, "en": 150}
    assert dict(Counter(d["category"] for d in corpus)) == EXPECTED_CLUSTERS
    keys = {(d["lang"], tuple(d["turns"])) for d in corpus}
    assert len(keys) == 1000, "dialogues must be unique"
    assert len({d["id"] for d in corpus}) == 1000
    turns = Counter(len(d["turns"]) for d in corpus)
    assert turns[1] > 0 and all(1 <= n <= 4 for n in turns), turns          # single-turn and 2-4 turn dialogues
    for d in corpus:
        assert len(d["assertions"]) == len(d["turns"]), d["id"]


def test_v2_corpus_has_the_required_shape(corpus_v2):
    assert len(corpus_v2) == 1000
    assert Counter(d["lang"] for d in corpus_v2) == {"ru": 600, "kk": 250, "en": 150}
    assert dict(Counter(d["category"] for d in corpus_v2)) == EXPECTED_V2
    assert len({(d["lang"], tuple(d["turns"])) for d in corpus_v2}) == 1000, "dialogues must be unique"
    assert len({d["id"] for d in corpus_v2}) == 1000
    assert not ({d["id"] for d in corpus_v2} & {d["id"] for d in ev.load()}), "ids of v1 and v2 must not collide"
    for d in corpus_v2:
        assert len(d["assertions"]) == len(d["turns"]), d["id"]
    section_d = [d for d in corpus_v2 if d["category"].startswith("D_")]
    assert sum(len(d["turns"]) > 1 for d in section_d) > 250, "section D is multi-turn"
    assert any("2+2" in t for d in section_d for t in d["turns"]), "the arithmetic case must be in the corpus"
    no_qmark = [t for d in corpus_v2 if d["category"].startswith("B_") for t in d["turns"]]
    assert no_qmark and not any("?" in t for t in no_qmark), "section B is questions WITHOUT a question mark"


def test_all_1000_dialogues_pass(client, corpus):
    failures = ev.run_corpus(corpus, client.app.state.pipeline, today=ev.TODAY)
    by_category = Counter(f["category"] for f in failures)
    shown = "\n".join(f"{f['id']} [{f['lang']}] t{f['turn']} {f['text']!r}: {f['problems']}" for f in failures[:15])
    assert not failures, f"{len({f['id'] for f in failures})} dialogues failed {dict(by_category)}\n{shown}"


def test_all_1000_natural_v2_dialogues_pass(client, corpus_v2):
    failures = ev.run_corpus(corpus_v2, client.app.state.pipeline, today=ev.TODAY)
    by_category = Counter(f["category"] for f in failures)
    shown = "\n".join(f"{f['id']} [{f['lang']}] t{f['turn']} {f['text']!r}: {f['problems']}" for f in failures[:15])
    assert not failures, f"{len({f['id'] for f in failures})} dialogues failed {dict(by_category)}\n{shown}"


def test_both_corpora_through_the_loader(corpus, corpus_v2):
    assert len(ev.load_corpus("all")) == len(corpus) + len(corpus_v2) == 2000
    assert len(ev.load_corpus("v1")) == len(ev.load_corpus("v2")) == 1000


# ── the evaluator itself must catch the defect it exists for ─────────────────
def _problems(user_turns, reply, lang="ru", assertions=None):
    return ev.check_turn(lang, user_turns, reply, None, 0, assertions or {}, ev.country_names())


@pytest.mark.parametrize("reply, lang", [
    ("Принято: Таиланд.\n\nС учётом сезона (в феврале) я бы рассматривал: Пхукет, Фукуок, Шри-Ланка.", "ru"),
    ("Noted.\n\nGiven the season (in February) I would consider: Phuket.", "en"),
    ("Қабылданды: Таиланд (ақпанда).", "kk"),
])
def test_evaluator_flags_an_invented_month(reply, lang):
    assert any("invented month" in p for p in _problems(["какие страны есть"], reply, lang)), reply


def test_evaluator_allows_a_month_the_guest_named():
    reply = "С учётом сезона (в феврале) я бы рассматривал: Пхукет."
    assert not any("invented month" in p for p in _problems(["куда в феврале"], reply))


def test_evaluator_allows_seasonal_facts_without_a_named_month():
    reply = "Германия: лучшее время — май–сентябрь; в декабре — рождественские ярмарки (холодно)."
    assert not any("invented month" in p for p in _problems(["когда лучше ехать в Германию"], reply))


def test_evaluator_demands_all_twenty_countries():
    assert _problems(["какие страны есть"], "Турция, Египет, ОАЭ.", assertions={"countries": "all"})


# ── the reported case, spelled out ───────────────────────────────────────────
def _chat(client, text, lang="ru"):
    resp, _state = run(client.app.state.pipeline.handle(SessionState(), text, lang=lang, today=date(2026, 12, 5)))
    return resp.reply.replace("\xa0", " ")


def test_reported_case_lists_all_countries_and_invents_no_month(client):
    reply = _chat(client, "какие страны есть, что за 20 направлений")
    low = reply.lower()
    assert "в феврале" not in low and "с учётом сезона" not in low
    for name in ev.country_names()["ru"]:
        assert name.lower() in low, name
    assert "20" in reply


def test_reported_case_in_kazakh_and_english(client):
    kk = _chat(client, "қандай елдер бар, 20 бағыт деген не", "kk")
    en = _chat(client, "what countries do you have, what are the 20 destinations", "en")
    for name in ev.country_names()["kk"]:
        assert name.lower() in kk.lower(), name
    for name in ev.country_names()["en"]:
        assert name.lower() in en.lower(), name
    assert "ақпанда" not in kk.lower() and "in february" not in en.lower()


# ── Round 2: the live defect and its neighbours ──────────────────────────────
def _chat_state(client, turns, lang="ru"):
    state = SessionState()
    out = []
    for t in turns:
        resp, state = run(client.app.state.pipeline.handle(state, t, lang=lang, today=date(2026, 12, 5)))
        out.append((resp.reply.replace("\xa0", " "), resp))
    return out


@pytest.mark.parametrize("query", [
    "от чего зависит килограмы багажа и ручной клади",       # the reported production message: no «?», a typo, genitive
    "килограмы багажа и ручной клади",
    "сколько кг багажа можно взять",
    "какие нормы ручной клади",
    "расскажи про перевес чемодана",
    "а коляску можно провезти бесплатно",
])
def test_baggage_question_is_answered_not_answered_with_popular_destinations(client, query):
    reply = _chat(client, query)
    low = reply.lower()
    assert "месяц вы пока не называли" not in low and "популярные направления" not in low
    assert "авиакомпани" in low and "тариф" in low, reply                  # what the weight depends on
    assert "20–23 кг" in reply and "5–8 кг" in reply, reply               # the usual economy package
    assert "менеджер" in low, reply                                       # exact norm is confirmed before booking


@pytest.mark.parametrize("query, lang, needle", [
    ("от чего зависит вес багажа", "ru", "авиакомпани"),
    ("багаж салмағы неден байланысты", "kk", "әуе компаниясы"),
    ("what does the baggage allowance depend on", "en", "airline"),
])
def test_baggage_answer_in_three_languages(client, query, lang, needle):
    reply = _chat(client, query, lang)
    assert needle in reply.lower(), reply
    assert "23" in reply


@pytest.mark.parametrize("query, needle", [
    ("скока стоит турцыя", "турция"),
    ("нужна ли виза в шенгенскую зону", "шенген"),
    ("оформление договора и страховки", "страхов"),
    ("в рассрочку через каспи", "рассрочк"),
    ("можно отменить тур", "возврат"),
    ("посадят ли нас рядом", "мест"),
    ("что значит all inclusive", "all inclusive"),
    ("чем отличается чартер от регулярного", "чартер"),
])
def test_colloquial_questions_are_answered_on_the_point(client, query, needle):
    reply = _chat(client, query)
    assert needle in reply.lower(), reply
    assert "месяц вы пока не называли" not in reply.lower()


@pytest.mark.parametrize("query", ["почему так дорого", "как это вообще понять", "расскажи про что-то непонятное", "не понимаю как у вас всё"])
def test_unrecognised_question_gets_a_clarification_never_the_default_country_list(client, query):
    reply = _chat(client, query)
    assert "месяц вы пока не называли" not in reply.lower() and "популярные направления" not in reply.lower(), reply
    assert reply.strip()


@pytest.mark.parametrize("query", ["куда поехать в мае", "посоветуй страну", "хочу на море", "хочу культурную программу и немного пляжа"])
def test_a_request_to_choose_a_destination_still_gets_recommendations(client, query):
    reply = _chat(client, query)
    assert any(w in reply.lower() for w in ("рассматривал", "популярные направления", "бали", "турция", "египет", "таиланд")), reply


@pytest.mark.parametrize("math", ["сколько будет 2+2", "2+2=?", "чему равно 5+5", "посчитай 12+7", "а сколько будет 3+4"])
def test_arithmetic_after_choosing_a_country_does_not_change_the_party(client, math):
    steps = _chat_state(client, ["хочу в Турцию, нас 2 взрослых", math])
    first, second = steps[0][1].slots, steps[1][1].slots
    assert second.destination_country == first.destination_country == "Turkey"
    assert second.adults == first.adults == 2
    assert second.children in (None, 0) and second.children == first.children
    assert "тур" in steps[1][0].lower()                                     # a polite turn back to the tours
    assert not steps[1][1].results                                           # no hotel cards for a joke


def test_bare_arithmetic_creates_no_party():
    from agents import rule_parser
    for text in ("сколько будет 2+2", "2+2=?", "what is 3+4", "3+4 қанша болады"):
        assert not rule_parser._plus_is_party(text.lower()), text
    for text in ("летим 2+1 в египет", "нас 2+2 едем в турцию", "2+1 взрослых и ребёнок"):
        assert rule_parser._plus_is_party(text.lower()), text


def test_schengen_zone_question_is_about_the_zone_even_after_a_country_was_chosen(client):
    steps = _chat_state(client, ["хочу в Турцию", "нужна ли виза в шенгенскую зону"])
    reply = steps[1][0]
    assert reply.lower().index("шенген") < 120, reply                       # the Schengen rule comes first, not the Turkish visa-free rule
    assert steps[1][1].slots.destination_country == "Turkey"                 # the chosen country is not lost


def test_party_shorthand_with_a_trip_context_still_works(client):
    steps = _chat_state(client, ["летим 2+1 в Египет"])
    slots = steps[0][1].slots
    assert slots.destination_country == "Egypt" and slots.adults == 2 and slots.children == 1


def test_thanks_gets_a_short_acknowledgement(client):
    for text in ("спасибо", "ок", "понятно"):
        reply = _chat(client, text)
        assert "месяц вы пока не называли" not in reply.lower() and "пожалуйста" in reply.lower(), reply
