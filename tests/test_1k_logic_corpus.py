"""ROUND 4: the Conversational State Tracker — comparison intent, conversational focus, logical pivot.

  tests/data/synthetic_1k_logic.jsonl   1000 multi-turn dialogues (400 comparisons / 400 focus retention / 200 sharp jumps), RU / KK / EN
  scripts/gen_dialogs_1k_logic.py       deterministic generator (seed 4000)
  scripts/eval_1k_logic.py              the evaluator with the hard assertions (see its docstring)

    python scripts/eval_1k_logic.py                       # 1000/1000
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import eval_1k_logic as ev  # noqa: E402
import gen_dialogs_1k_logic as gen  # noqa: E402
from agents import advisor, questions  # noqa: E402
from schemas import SessionState  # noqa: E402
from tests.conftest import run  # noqa: E402

TODAY = date(2026, 12, 5)


@pytest.fixture(scope="module")
def corpus():
    return ev.load()


# ── the corpus ───────────────────────────────────────────────────────────────
def test_corpus_has_the_required_shape(corpus):
    assert len(corpus) == 1000
    assert Counter(d["category"] for d in corpus) == {"01_comparison": 400, "02_focus_retention": 400, "03_sharp_jump": 200}
    assert Counter(d["lang"] for d in corpus) == {"ru": 600, "kk": 250, "en": 150}
    assert len({(d["lang"], tuple(d["turns"])) for d in corpus}) == 1000, "dialogues must be unique"
    for d in corpus:
        assert len(d["assertions"]) == len(d["turns"]) >= 2, d["id"]


def test_corpus_covers_every_logic_case(corpus):
    kinds = Counter(a["kind"] for d in corpus for a in d["assertions"])
    assert kinds["compare"] >= 400 and kinds["focus"] >= 500 and kinds["jump"] == 200 and kinds["book"] >= 800, kinds
    topics = {a["topic"] for d in corpus for a in d["assertions"] if a["kind"] == "focus"}
    assert topics == {"visa", "meal", "flight", "season", "price"}
    assert any(a.get("region") == "asia" for d in corpus for a in d["assertions"]), "«suggest Asia» openers"
    assert any("{r1.n}" in t for d in corpus for t in d["turns"]), "a comparison of two SUGGESTED countries"


def test_generator_reproduces_the_committed_corpus(corpus):
    again = gen.build(seed=gen.SEED, total=1000)
    assert [d["turns"] for d in again] == [d["turns"] for d in corpus]


# ── all 1000 dialogues through the pipeline ──────────────────────────────────
def test_all_1000_logic_dialogues_pass(corpus):
    fails, turns = ev.evaluate(corpus)
    assert turns > 3500
    shown = "\n".join(f"{f['id']} [{f['lang']}] t{f['turn']} {f['text']!r}: {f['problems'][:2]}" for f in fails[:10])
    assert not fails, f"{len({f['id'] for f in fails})} dialogues failed {dict(Counter(f['cause'] for f in fails).most_common(6))}\n{shown}"


def test_fresh_seed_generalises():
    fresh = gen.build(seed=5002, total=500)
    fails, _ = ev.evaluate(fresh)
    assert len({f["id"] for f in fails}) <= 3, [(f["id"], f["text"], f["problems"][:1]) for f in fails[:5]]


# ── the evaluator must catch what it exists for ──────────────────────────────
def test_evaluator_flags_a_saved_destination_during_a_comparison():
    class Slots:
        destination_country = "Maldives"

    class Ctx:
        destination_country = "Maldives"

    class State:
        context = Ctx()
        last_suggested_countries: list = []

    class Resp:
        slots = Slots()

    probs = ev.check_logic({"kind": "compare", "places": ["Maldives", "Indonesia"], "dest_null": True}, "en",
                           "Noted: Maldives. To price a package, please also tell me: departure dates", Resp(), State(), [])
    assert any("dest saved" in p for p in probs) and any("accepted" in p for p in probs)


def test_evaluator_flags_a_global_reference_after_a_recommendation():
    class Slots:
        destination_country = None

    class Ctx:
        destination_country = None

    class State:
        context = Ctx()
        last_suggested_countries = ["Indonesia", "Egypt"]

    class Resp:
        slots = Slots()

    reply = "Визовые правила: Турция — безвиз; ОАЭ — безвиз; Индонезия — безвиз; Египет — виза по прилёту."
    probs = ev.check_logic({"kind": "focus", "topic": "visa", "from": "suggested", "dest_null": True}, "ru", reply, Resp(), State(), ["Indonesia", "Egypt"])
    assert any("other country" in p for p in probs)


# ── the three production holes, one regression each ──────────────────────────
@pytest.fixture()
def talk(client):
    def go(turns, lang="ru"):
        state = SessionState()
        out = []
        for t in turns:
            resp, state = run(client.app.state.pipeline.handle(state, t, lang=lang, today=TODAY))
            out.append(resp)
        return out, state
    return go


def test_comparison_is_compared_and_saves_no_country(talk):
    """«Maldives or Bali, which is better?» — the bot used to grab Maldives and ask for dates."""
    (resp,), state = talk(["Maldives or Bali, which resort is better for a honeymoon?"], lang="en")
    assert state.context.destination_country is None and resp.slots.destination_country is None
    assert "Maldives" in resp.reply and "Indonesia (Bali)" in resp.reply and "visa" in resp.reply and "best season" in resp.reply
    assert "departure dates" not in resp.reply.split("\n\n")[0] and not resp.results
    assert state.last_suggested_countries == ["Maldives", "Indonesia"]


def test_comparison_keeps_the_other_slots_but_not_the_country(talk):
    (resp,), state = talk(["Мальдивы или Бали, что лучше, в мае на 7 ночей, нас двое"])
    ctx = state.context
    assert ctx.destination_country is None and ctx.travel_month == 5 and ctx.nights == 7 and ctx.adults == 2
    assert not resp.results


def test_the_guest_chooses_after_a_comparison_and_gets_tours(talk):
    resps, state = talk(["Мальдивы или Бали что лучше", "давай Бали", "в мае, 7 ночей, нас двое"])
    assert state.context.destination_country == "Indonesia"
    assert "другой формат" not in resps[1].reply, "Bali was one of the compared places: no pivot remark"
    assert resps[2].results and {c.country for c in resps[2].results} == {"Indonesia"}


def test_follow_up_after_recommendations_is_about_the_suggested_countries_only(talk):
    resps, state = talk(["ищем тур на море", "а кормят как"])
    suggested = state.last_suggested_countries
    assert len(suggested) == 3
    meal = resps[1].reply
    assert "Турция" not in meal and "ОАЭ" not in meal and "Таиланд" not in meal
    assert meal.count("•") == 3 and "в тех вариантах, что я предложил" in meal


def test_visa_follow_up_is_about_the_suggested_countries_only(talk):
    resps, state = talk(["we are looking for a tour by the sea", "do I need a visa?"], lang="en")
    reply = resps[1].reply
    assert reply.count("•") == len(state.last_suggested_countries) == 3
    assert "Turkey" not in reply and "UAE" not in reply


def test_asia_request_suggests_only_asia(talk):
    resps, state = talk(["хочу куда-нибудь в Азию"])
    assert set(state.last_suggested_countries) <= ev.ASIA and len(state.last_suggested_countries) == 3


def test_a_country_outside_the_suggestions_gets_a_pivot_remark(talk):
    resps, state = talk(["хочу куда-нибудь в Азию", "ну давай в Грецию"])
    assert state.context.destination_country == "Greece"
    assert "другой формат" in resps[1].reply and "Греция" in resps[1].reply
    assert state.last_suggested_countries == [], "the focus is dropped once the guest has chosen"


def test_a_suggested_country_gets_no_pivot_remark(talk):
    resps, state = talk(["хочу куда-нибудь в Азию"])
    first = state.last_suggested_countries[0]
    names = {"Indonesia": "Индонезия", "Vietnam": "Вьетнам", "Thailand": "Таиланд", "Maldives": "Мальдивы", "Sri Lanka": "Шри-Ланка"}
    resps2, state2 = talk(["хочу куда-нибудь в Азию", f"ну давай {names[first]}"])
    assert state2.context.destination_country == first and "другой формат" not in resps2[1].reply


def test_the_loop_guard_does_not_pick_a_country_while_the_guest_weighs_the_suggestions(talk):
    resps, state = talk(["ищем тур на море", "а цены какие", "а кормят там нормально", "а перелёт сколько"])
    assert state.context.destination_country is None and not any(r.results for r in resps)


# ── classification rules ─────────────────────────────────────────────────────
@pytest.mark.parametrize("text,n", [
    ("maldives or bali, which is better?", 2), ("мальдивы или бали", 2), ("мальдив немесе бали қайсысы жақсы", 2),
    ("тайланд мен мальдив салыстырып беріңізші", 2), ("turkey vs egypt", 2), ("compare turkey and egypt", 2),
    ("anything you can say about turkey or egypt in july for a family with two kids", 2),
])
def test_comparison_is_detected(text, n):
    assert questions.classify(text, n_countries=n, n_tokens=len(text.split())) == questions.COMPARISON


@pytest.mark.parametrize("text,n", [("давайте в турцию", 1), ("хочу в египет, не хочу в дубай", 2), ("нас двое и мы хотим в грецию", 1)])
def test_a_plain_choice_is_not_a_comparison(text, n):
    assert questions.classify(text, n_countries=n, n_tokens=len(text.split())) != questions.COMPARISON


def test_signals_do_not_exclude_a_compared_country():
    sig = advisor.parse_signals("давай Тайланд мен Мальдив салыстырып беріңізші, тамызда барамыз", TODAY)
    assert sig.question == questions.COMPARISON and not sig.excluded and set(sig.countries) == {"Thailand", "Maldives"}


def test_one_week_stay_after_a_solo_traveller():
    from agents.rule_parser import parse_message
    assert parse_message("Я один, недели на две").slots.nights == 14
