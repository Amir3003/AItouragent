"""The whole synthetic corpus (1000 dialogues, tests/data/synthetic_1000_dialogs.jsonl) through the real pipeline.

Every dialogue is replayed turn by turn with the context kept between the turns, and every reply is checked by
scripts/train_eval_1000.py: no invented month, answer-first for direct questions, all 20 countries on catalogue questions,
correct site / BETA / payment / contract / insurance / baggage statements, budget corridors, context resets, hotel cards
once the slots are complete. The run takes about a second, so it stays in the normal `pytest -v`.

Regenerate the dataset (the seed is fixed, the output is reproducible):  python scripts/gen_dialogs_1000.py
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


@pytest.fixture(scope="module")
def corpus():
    return ev.load()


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


def test_all_1000_dialogues_pass(client, corpus):
    failures = ev.run_corpus(corpus, client.app.state.pipeline, today=ev.TODAY)
    by_category = Counter(f["category"] for f in failures)
    shown = "\n".join(f"{f['id']} [{f['lang']}] t{f['turn']} {f['text']!r}: {f['problems']}" for f in failures[:15])
    assert not failures, f"{len({f['id'] for f in failures})} dialogues failed {dict(by_category)}\n{shown}"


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
