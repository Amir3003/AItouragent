"""ROUND 3 corpus: 10 000 «crooked» multi-turn dialogues (4-8 guest turns) through the REAL pipeline with the session state kept.

  tests/data/synthetic_10k_multiturn.jsonl   — 6000 RU / 2500 KK / 1500 EN, 8 behaviour scenarios
  scripts/gen_dialogs_10k_multiturn.py       — deterministic generator (seed 3000); `--seed N --total M --out F` makes a fresh set
  scripts/eval_10k_multiturn.py              — the evaluator (summary per scenario / per root cause, 2 examples each)

Every turn is checked: no invented month, a counter-question is answered FIRST (never the questionnaire / the popular-destinations stub),
the accumulated slots are exactly what the guest said (no sticking of an old country / party / children / budget / nights), and on the
turn that completes the request the hotel cards match the final country, nights and party.

Full run takes ~25 s on all cores:   python scripts/eval_10k_multiturn.py
A fresh independent seed:            python scripts/gen_dialogs_10k_multiturn.py --seed 777 --total 2000 --out /tmp/fresh.jsonl \
                                         --disjoint-from tests/data/synthetic_10k_multiturn.jsonl && python scripts/eval_10k_multiturn.py --data /tmp/fresh.jsonl
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import eval_10k_multiturn as ev  # noqa: E402
import gen_dialogs_10k_multiturn as gen  # noqa: E402
from agents import textnorm  # noqa: E402
from schemas import SessionState  # noqa: E402
from tests.conftest import run  # noqa: E402

EXPECTED_SCENARIOS = {
    "01_evasive_asker": 1800, "02_country_switch": 1500, "03_floating_party": 1400, "04_budget_haggling": 1400,
    "05_advisor_to_tour": 1300, "06_exotic_to_analog": 900, "07_offtopic_mid": 900, "08_dirty_colloquial": 800,
}
TODAY = date(2026, 12, 5)


@pytest.fixture(scope="module")
def corpus():
    return ev.load()


# ── the corpus itself ────────────────────────────────────────────────────────
def test_corpus_has_the_required_shape(corpus):
    assert len(corpus) == 10_000
    assert Counter(d["lang"] for d in corpus) == {"ru": 6000, "kk": 2500, "en": 1500}
    assert dict(Counter(d["category"] for d in corpus)) == EXPECTED_SCENARIOS
    assert len({(d["lang"], tuple(d["turns"])) for d in corpus}) == 10_000, "dialogues must be unique"
    assert len({d["id"] for d in corpus}) == 10_000
    for d in corpus:
        assert 4 <= len(d["turns"]) <= 8, d["id"]
        assert len(d["assertions"]) == len(d["turns"]), d["id"]
        assert all(t.strip() for t in d["turns"]), d["id"]


def test_corpus_is_crooked_enough(corpus):
    """Counter-questions, country switches, off-topic interjections and typos are really in the data (not a sequence of clean slot fillers)."""
    kinds = Counter(a.get("kind", "?").split(":")[0] for d in corpus for a in d["assertions"])
    assert kinds["q"] > 7000 and kinds["off"] > 800 and kinds["exotic"] > 800, kinds
    topics = {a["kind"] for d in corpus for a in d["assertions"] if a.get("kind", "").startswith("q:")}
    assert {"q:baggage", "q:visa", "q:flight", "q:meal", "q:insurance", "q:installment", "q:season", "q:prices", "q:beta"} <= topics
    assert any(len(d["turns"]) == 8 for d in corpus) and any(len(d["turns"]) == 4 for d in corpus)
    assert any("2+2" in t or "10+5" in t for d in corpus for t in d["turns"]), "arithmetic in the middle of a booking"
    assert any(a.get("match") for d in corpus for a in d["assertions"]), "final turns assert the cards"
    switches = sum(1 for d in corpus if d["category"].startswith("02_"))
    assert switches == 1500


def test_generator_reproduces_the_committed_corpus(corpus):
    """The seed is fixed: regenerating a slice gives byte-identical dialogues (a fresh seed would not)."""
    small = gen.build(seed=gen.SEED, total=500)
    assert len(small) == 500
    again = gen.build(seed=gen.SEED, total=500)
    assert [d["turns"] for d in small] == [d["turns"] for d in again]
    fresh = gen.build(seed=777, total=500)
    assert [d["turns"] for d in fresh] != [d["turns"] for d in small]


def test_fresh_seed_is_independent_of_the_corpus(corpus):
    seen = {(d["lang"], tuple(d["turns"])) for d in corpus}
    fresh = gen.build(seed=777, total=500, exclude=seen)
    assert len(fresh) == 500
    assert not ({(d["lang"], tuple(d["turns"])) for d in fresh} & seen)


# ── all 10 000 dialogues through the pipeline ────────────────────────────────
def test_all_10000_multiturn_dialogues_pass(corpus):
    fails, turns = ev.evaluate(corpus)
    assert turns > 50_000
    by_cause = Counter(f["cause"] for f in fails)
    shown = "\n".join(f"{f['id']} [{f['lang']}] t{f['turn']} {f['text']!r}: {f['problems'][:2]}" for f in fails[:12])
    assert not fails, f"{len({f['id'] for f in fails})} dialogues failed {dict(by_cause.most_common(8))}\n{shown}"


def test_fresh_seed_generalises():
    """An independent seed (never used while tuning) must pass as well."""
    fresh = gen.build(seed=777, total=600)
    fails, _ = ev.evaluate(fresh)
    assert not fails, f"{len({f['id'] for f in fails})} of 600 fresh dialogues failed: {[(f['id'], f['text'], f['problems'][:1]) for f in fails[:6]]}"


# ── the evaluator itself must catch what it exists for ───────────────────────
def test_evaluator_flags_cards_for_the_wrong_country():
    class Card:
        country, nights, adults, children, children_ages, total_price_kzt = "Greece", 7, 2, 0, [], 1

    class Meta:
        relaxed = False

    class Slots:
        budget_kzt = None

    class Resp:
        results = [Card()]
        slots = Slots()
        meta = Meta()

    a = {"match": {"country": "Turkey", "nights": 7, "adults": 2, "children": 0, "not_in_reply": ["Греция"]}}
    probs = ev.check_cards(a, Resp(), "подборка: греция, отель")
    assert any("card country" in p for p in probs) and any("leaks" in p for p in probs)


# ── regressions found by this corpus (each is one real multi-turn bug) ───────
@pytest.fixture()
def talk(client):
    def go(turns, lang="ru"):
        state = SessionState()
        resp = None
        for t in turns:
            resp, state = run(client.app.state.pipeline.handle(state, t, lang=lang, today=TODAY))
        return resp, state
    return go


def test_typo_repair_is_conservative():
    assert textnorm.fix_typos("пааспорта и октяябре") == "паспорта и октябре"
    assert textnorm.fix_typos("Груию") .lower() == "грузию"
    assert textnorm.fix_typos("думаем в субботу") == "думаем в субботу"          # a real word never becomes «Дубай»
    assert textnorm.fix_typos("Мысығра") .lower() == "мысырға"
    assert textnorm.fix_typos("Хорошо, Вьетнам") == "Хорошо, Вьетнам"


def test_a_counter_question_keeps_the_slots_and_is_answered_first(talk):
    resp, state = talk(["давайте в Турцию", "в августе, 7 ночей", "багаж входит"])
    assert "23" in resp.reply.split("\n\n")[0]
    assert state.context.destination_country == "Turkey" and state.context.nights == 7 and state.context.travel_month == 8


def test_country_switch_leaves_no_old_country_in_the_cards(talk):
    resp, state = talk(["давайте в Грецию", "а виза нужна", "не, давай лучше в Турцию", "в августе, ночей 8, нас двое"])
    assert resp.results and {c.country for c in resp.results} == {"Turkey"}
    assert {c.nights for c in resp.results} == {8} and {c.adults for c in resp.results} == {2}


def test_nights_after_a_collective_numeral_is_not_the_party(talk):
    resp, state = talk(["хотим в Индонезию, в апреле", "нас четверо, ночей 9"])
    assert state.context.nights == 9 and state.context.adults == 4


def test_flight_verb_is_not_a_child_age(talk):
    _resp, state = talk(["ночей 9 летим из Астаны", "двое взрослых"])
    assert state.context.nights == 9 and state.context.adults == 2 and not state.context.children


def test_per_person_budget_in_dollars_is_multiplied_by_the_party(talk):
    _resp, state = talk(["Indonesia, May, 7 nights", "just the two of us", "6000 dollars each"], lang="en")
    assert state.context.adults == 2 and state.context.budget_kzt and state.context.budget_kzt > 4_500_000


def test_april_typo_does_not_break_the_month(talk):
    _resp, state = talk(["поедем в Испанию", "ночей 12", "нас двое взрослых", "полетим в апрле"])
    assert state.context.travel_month == 4 and _resp.results


def test_advice_only_place_is_not_accepted_as_a_booking(talk):
    resp, state = talk(["хочу на Хайнань"])
    assert "нет в нашем" in resp.reply and state.context.destination_country is None


def test_kk_child_without_age_is_one_child(talk):
    _resp, state = talk(["екеуміз барамыз баламен"], lang="kk")
    assert state.context.adults == 2 and state.context.children == 1


def test_greeting_with_a_typo_mid_booking_keeps_the_slots(talk):
    resp, state = talk(["Турция, в августе", "ночей 7", "првиет"])
    assert state.context.destination_country == "Turkey" and state.context.nights == 7 and not resp.results


def test_llm_departure_today_that_the_guest_never_said_is_dropped():
    """Production regression: on a bare «багаж кіре ме» the LLM extractor returned check_in = today, and the summary said «5 желтоқсан»."""
    from agents import advisor
    from schemas import ExtractedTravelSlots
    sig = advisor.parse_signals("багаж кіре ме", TODAY)
    out = advisor.sanitize(ExtractedTravelSlots(check_in=TODAY), sig, TODAY)
    assert out.check_in is None
    sig = advisor.parse_signals("в июне", TODAY)
    kept = advisor.sanitize(ExtractedTravelSlots(check_in=date(2027, 6, 15)), sig, TODAY)
    assert kept.check_in == date(2027, 6, 15)
