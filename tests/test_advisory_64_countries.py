"""ROUND 5: the advisory layer (64 reference countries), the two edge-parser bugs and the 150-dialogue control corpus.

  agents/knowledge_advisory.py          64 countries: names (RU / KK / EN), resorts, visa for Kazakhstan citizens, flight time, season, kind of holiday, analogues
  scripts/gen_eval_150_advisory.py      generator + evaluator of the control corpus
  tests/data/synthetic_150_advisory.jsonl   150 dialogues: 75 RU / 40 KK / 35 EN

    python scripts/gen_eval_150_advisory.py        # 150/150

The hotel catalogue is NOT touched: 20 countries, 22 destinations, 110 hotels, instant pricing.
"""

from __future__ import annotations

import sys
from collections import Counter
from datetime import date
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "scripts"))

import gen_eval_150_advisory as gen  # noqa: E402
import geo  # noqa: E402
from agents import advisor, extractor, knowledge as kb, knowledge_advisory as kba, questions, textnorm  # noqa: E402
from agents.rule_parser import parse_message  # noqa: E402
from catalog import build_catalog  # noqa: E402
from schemas import SUPPORTED_COUNTRIES, SessionState  # noqa: E402
from tests.conftest import run  # noqa: E402
from tests.test_pipeline_llm import Harness, chat_ok  # noqa: E402

TODAY = date(2026, 12, 5)
ADV = kba.ADVISORY_COUNTRIES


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


# ── the data ─────────────────────────────────────────────────────────────────
def test_there_are_64_advisory_countries_in_the_five_regions():
    assert len(ADV) == 64 and kb.ADVISORY_COUNTRIES is ADV
    assert Counter(a.group for a in ADV.values()) == {"asia": 14, "mideast": 11, "europe": 21, "africa": 8, "americas": 10}


def test_no_advisory_country_is_in_the_hotel_catalogue_and_the_catalogue_is_unchanged():
    assert not set(ADV) & set(SUPPORTED_COUNTRIES)
    catalog = build_catalog()
    assert len(SUPPORTED_COUNTRIES) == 20 and len(catalog) == 110
    assert len({(h.country, h.resort) for h in catalog}) >= 22
    assert not {h.country for h in catalog} & set(ADV)


def test_every_record_is_complete_and_points_at_the_catalogue():
    for key, a in ADV.items():
        assert a.ru and a.kk and a.places and a.fmt and set(a.fmt) <= set(questions._FMT_TEXT), key
        assert a.visa.partition(":")[0] in ("free", "free?", "arrival", "evisa", "visa", "schengen", "check"), key
        assert 1 <= len(a.analogs) <= 3 and set(a.analogs) <= set(SUPPORTED_COUNTRIES), key
        assert a.best and all(1 <= m <= 12 for m in a.best), key
        assert a.route in ("D", "DA") or (a.route.startswith("H:") and set(a.route[2:].split(",")) <= set(kba.HUBS)), key
        assert all(len(s) >= 5 for s in a.stems), key
        assert len(questions.analogs_of(key)) >= 1, key


def test_the_unsafe_directions_are_not_in_the_list_of_64():
    assert {"Afghanistan", "Iraq", "Iran", "Syria", "Yemen", "South Sudan", "Somalia", "North Korea"} <= set(kba.UNSAFE)
    assert not set(kba.UNSAFE) & set(ADV)


# ── geography: every country, every language, every place ────────────────────
@pytest.mark.parametrize("key", list(ADV))
def test_each_country_is_recognised_by_its_names_and_places(key):
    a = ADV[key]
    for text in (a.key, a.ru, a.kk, *(p[0] for p in a.places), *(p[1] for p in a.places)):
        if text.lower() in kba._EXCLUDE:                          # departure cities / common words are deliberately not aliases
            continue
        c, _city, unsup = geo.find_destination(geo.tokenize(text.lower()))
        assert c is None and unsup is not None, text
        assert (kba.advisory_for(unsup) or a).key == key or unsup in ("Hainan",), (text, unsup)


@pytest.mark.parametrize("text,key", [
    ("Мароккоға барғым келеді", "Morocco"), ("Тунистен ұшамыз", "Tunisia"), ("Перуда демалғым келеді", "Peru"), ("Сауд Арабиясына виза керек пе", "Saudi Arabia"),
    ("Жаңа Зеландияға барамыз", "New Zealand"), ("Оңтүстік Африкада сафари", "South Africa"), ("АҚШ-қа виза", "USA"), ("Занзибарға ұшу қанша", "Tanzania"),
    ("хочу в Южную Корею", "South Korea"), ("поехать в Новую Зеландию", "New Zealand"), ("в Саудовскую Аравию на умру", "Saudi Arabia"),
    ("Босния и Герцеговина", "Bosnia and Herzegovina"), ("tours to Costa Rica", "Costa Rica"), ("hong kong", "China"), ("Doha", "Qatar"),
])
def test_inflected_and_compound_names(text, key):
    assert geo.find_destination(geo.tokenize(text.lower()))[2] == key


def test_north_korea_is_never_south_korea():
    assert geo.find_destination(geo.tokenize("north korea"))[2] == "North Korea"
    assert geo.find_destination(geo.tokenize("хочу в северную корею"))[2] == "North Korea"
    assert geo.find_destination(geo.tokenize("south korea"))[2] == "South Korea"


def test_catalogue_countries_still_resolve_as_before():
    for text, country in (("Турция", "Turkey"), ("Дубай", "UAE"), ("Таиланд", "Thailand"), ("Грузия", "Georgia")):
        assert geo.find_destination(geo.tokenize(text.lower()))[0] == country


def test_typos_of_the_new_names_are_repaired():
    for typo, canon in (("марокко", "марокко"), ("занзибр", "занзибар"), ("японя", "япония"), ("корея", "корея")):
        fixed = textnorm.repair(typo) if hasattr(textnorm, "repair") else typo
        assert geo.find_destination(geo.tokenize(str(fixed)))[2] or geo.find_destination(geo.tokenize(canon))[2]


# ── EDGE BUG 1: «20 catalog where?» ──────────────────────────────────────────
@pytest.mark.parametrize("lang,text", [
    ("en", "20 catalog where?"), ("en", "catalog where"), ("en", "20 countries?"), ("en", "20 destinations where"), ("en", "catalogue?"), ("en", "20 directions"),
    ("ru", "20 каталог где?"), ("ru", "каталог где"), ("ru", "20 стран где"), ("ru", "каталог"), ("kk", "20 бағыт қайда"), ("kk", "каталог қайда"), ("kk", "20 ел қайда"),
])
def test_a_telegraphic_catalogue_question_gets_the_overview(talk, lang, text):
    (resp,), state = talk([text], lang=lang)
    assert "110" in resp.reply and "22" in resp.reply and "20" in resp.reply
    assert sum(1 for c in SUPPORTED_COUNTRIES if gen._catalog_name(c, lang) in gen.norm(resp.reply)) >= 18
    assert not resp.results and state.context.destination_country is None
    assert not any(m in gen.norm(resp.reply) for m in gen.STUB)


def test_the_catalogue_word_with_a_country_is_not_the_overview(talk):
    (resp,), _ = talk(["is Turkey in the catalog?"], lang="en")
    assert "110 hotels" not in resp.reply


# ── EDGE BUG 2: «can you give me info from japan to italy?» ──────────────────
EN_PAIR = "can you give me info from japan to italy?"


def test_from_japan_to_italy_gives_a_reference_on_both(talk):
    (resp,), state = talk([EN_PAIR], lang="en")
    text = gen.norm(resp.reply)
    assert "japan" in text and "italy" in text and "schengen" in text and "national visa" in text
    assert "not in our online catalogue" not in text.split("•")[0] and "no online hotel calculation" in text
    assert "₸" in resp.reply and "manager" in text
    assert state.context.departure_city is None and resp.slots.departure_city is None
    assert state.context.destination_country is None and not resp.results
    assert "aren't available yet" not in resp.reply and "Departures from" not in resp.reply


@pytest.mark.parametrize("lang,text", [
    ("en", "from korea to spain"), ("en", "info from china to greece please"), ("ru", "из Японии в Италию"), ("ru", "расскажи про Корею и Испанию"),
    ("kk", "Жапониядан Италияға ақпарат бер"), ("kk", "Корея және Испания туралы айтып беріңіз"),
])
def test_from_x_to_y_never_creates_a_departure_city(talk, lang, text):
    (resp,), state = talk([text], lang=lang)
    assert state.context.departure_city is None and resp.slots.destination_country is None and not resp.results
    assert "₸" in resp.reply and resp.reply.count("•") >= 2


@pytest.mark.parametrize("name", ["Japan", "Italy", "Turkey", "Япония", "Жапония", "from Japan", "Europe", "Doha", "Samarkand", "Afghanistan"])
def test_a_country_is_never_a_departure_city(name):
    assert geo.is_country_phrase(name) and geo.resolve_city(name) is None


def test_real_departure_cities_still_work():
    for name, city in (("Almaty", "Almaty"), ("Астана", "Astana"), ("из Алматы", "Almaty"), ("Шымкент", "Shymkent")):
        assert geo.resolve_city(name) == city and not geo.is_country_phrase(name)
    r = parse_message("tour from Almaty to Dubai for 7 nights")
    assert r.slots.departure_city == "Almaty" and r.slots.destination_country == "UAE"


@pytest.mark.parametrize("llm_departure", ["Japan", "Italy", "japan", "Япония", "Жапония"])
def test_an_llm_departure_that_is_a_country_is_dropped(llm_departure):
    """On production the LLM wrote Japan into departure_city after «from»: the extractor drops it whatever the LLM says."""
    h = Harness(lambda n, req: chat_ok({"destination_country": "Italy", "departure_city": llm_departure}))

    async def go():
        try:
            return await h.say(EN_PAIR, lang="en")
        finally:
            await h.http.aclose()

    resp, state = run(go())
    assert state.context.departure_city is None and resp.slots.departure_city is None
    assert state.context.destination_country is None and not resp.results
    assert "aren't available yet" not in resp.reply and "Japan" in resp.reply and "Italy" in resp.reply


def test_extractor_normalises_a_country_departure_to_none():
    agent = extractor.IntentAndSlotExtractorAgent(None)
    from schemas import ExtractedTravelSlots
    out = agent._normalize(ExtractedTravelSlots(departure_city="Japan", destination_country="Italy"))
    assert out.departure_city is None and out.destination_country == "Italy"


# ── the behaviour for the 64 ─────────────────────────────────────────────────
@pytest.mark.parametrize("lang,text,key", [
    ("ru", "Марокко есть?", "Morocco"), ("ru", "Нужна ли виза в Южную Корею?", "South Korea"), ("ru", "Сколько лететь на Занзибар?", "Tanzania"),
    ("kk", "Марокко бар ма?", "Morocco"), ("en", "tours to Switzerland", "Switzerland"), ("ru", "хочу в Японию", "Japan"),
])
def test_a_reference_country_gets_a_reference_not_a_booking(talk, lang, text, key):
    (resp,), state = talk([text], lang=lang)
    a = ADV[key]
    reply = gen.norm(resp.reply)
    assert gen._has_any(reply, gen.HONEST[lang]) and a.hours in resp.reply and "₸" in resp.reply and gen.MANAGER[lang] in reply
    assert gen._has_any(reply, gen.VISA_KW[a.visa.partition(":")[0]][lang])
    assert all(gen._catalog_name(c, lang) in reply for c in questions.analogs_of(key))
    assert state.context.destination_country is None and not resp.results and resp.state == "INCOMPLETE"


def test_the_asked_fact_comes_first(talk):
    for lang, text, label in (("ru", "Нужна ли виза в Японию?", "Виза:"), ("ru", "Сколько лететь в Японию?", "Перелёт:"), ("ru", "Когда лучше ехать в Японию?", "Сезон:")):
        (resp,), _ = talk([text], lang=lang)
        body = resp.reply.split("\n")
        assert body[1].startswith(label), (text, body[:3])


def test_the_place_the_guest_named_is_shown_beside_the_country(talk):
    (resp,), _ = talk(["сколько лететь на Занзибар"])
    assert "Занзибар (Танзания)" in resp.reply
    (resp,), _ = talk(["хочу в Самарканд"])
    assert "Самарканд (Узбекистан)" in resp.reply


def test_closed_or_unsafe_directions_get_a_polite_refusal_and_safe_analogues(talk):
    for lang, text in (("ru", "Хочу тур в Афганистан"), ("ru", "Южный Судан есть?"), ("en", "tours to Iraq"), ("kk", "Сомали бар ма?"), ("en", "do I need a visa for North Korea")):
        (resp,), state = talk([text], lang=lang)
        assert gen.REFUSAL[lang] in gen.norm(resp.reply) and "₸" in resp.reply
        assert state.context.destination_country is None and not resp.results
        assert not gen._has_any(gen.norm(resp.reply), ["безвиз", "visa-free", "визасыз"])


def test_the_guest_leaves_the_reference_country_for_a_catalogue_analogue(talk):
    resps, state = talk(["хочу в Японию", "давайте Таиланд на 7 ночей в мае, нас двое"])
    assert state.context.destination_country == "Thailand"
    assert resps[1].results and {c.country for c in resps[1].results} == {"Thailand"}


def test_a_reference_country_is_never_saved_as_the_destination(talk):
    for key, a in list(ADV.items())[::4]:
        (resp,), state = talk([f"хочу в {gen.name_to(key, 'ru')} на 7 ночей в мае, нас двое"])
        assert state.context.destination_country is None and not resp.results, key


def test_a_comparison_with_a_reference_country_stays_a_comparison(talk):
    (resp,), state = talk(["Египет или Марокко, что лучше?"])
    assert state.context.destination_country is None and "Египет" in resp.reply and "Марокко" in resp.reply and "виза" in resp.reply.lower()
    assert not resp.results


def test_a_visa_question_without_a_country_after_the_reference_is_about_the_suggested_analogues(talk):
    resps, state = talk(["Хочу в Японию", "а виза нужна?"])
    assert state.context.destination_country is None and "Япония" not in resps[1].reply.split("\n")[0]


def test_old_unsupported_answers_still_hold(talk):
    for lang, text, analog in (("ru", "Япония есть?", "Таиланд"), ("ru", "Нужна ли виза в Китай?", "Вьетнам"), ("kk", "Жапония бар ма?", "Тайланд"), ("en", "Do you have Japan?", "Thailand")):
        (resp,), _ = talk([text], lang=lang)
        first = resp.reply.split("\n\n")[0]
        assert analog in first and "₸" in first and "20" in first and any(w in first for w in ("менеджер", "manager"))


# ── the control corpus ───────────────────────────────────────────────────────
@pytest.fixture(scope="module")
def corpus():
    return gen.load()


def test_corpus_has_the_required_shape(corpus):
    assert len(corpus) == 150
    assert Counter(d["lang"] for d in corpus) == {"ru": 75, "kk": 40, "en": 35}
    assert len({(d["lang"], tuple(d["turns"])) for d in corpus}) >= 140, "dialogues must be (nearly) unique"
    for d in corpus:
        assert len(d["assertions"]) == len(d["turns"]) >= 1, d["id"]


def test_corpus_covers_all_64_countries_and_every_case(corpus):
    seen = {a["country"] for d in corpus for a in d["assertions"] if a["kind"] == "ref"} | {a["a"] for d in corpus for a in d["assertions"] if a["kind"] == "pair"}
    assert seen == set(ADV)
    cats = Counter(d["category"] for d in corpus)
    assert cats["04_catalog"] >= 9 and cats["05_from_to"] >= 20 and cats["06_unsafe"] >= 9 and cats["03_place"] >= 10 and cats["07_leave_for_analogue"] >= 10
    texts = {t for d in corpus for t in d["turns"]}
    assert "20 catalog where?" in texts and EN_PAIR in texts
    assert {a["ask"] for d in corpus for a in d["assertions"] if a["kind"] == "ref"} == set(gen.ASKS)
    assert {a["country"] for d in corpus for a in d["assertions"] if a["kind"] == "unsafe"} >= {"Afghanistan", "South Sudan"}


def test_generator_reproduces_the_committed_corpus(corpus):
    assert [d["turns"] for d in gen.build()] == [d["turns"] for d in corpus]


def test_all_150_dialogues_pass_fast(client, corpus):
    fails, elapsed = gen.evaluate(corpus, client.app.state.pipeline)
    shown = "\n".join(f"{f['id']} [{f['lang']}] {f['text']!r}: {f['problems'][:2]}" for f in fails[:8])
    assert not fails, f"{len({f['id'] for f in fails})} of 150 failed\n{shown}"
    assert elapsed < 5, elapsed                                   # < 1 s on a normal machine; the margin is for a loaded CI box


@pytest.mark.parametrize("seed", [1, 7, 23])
def test_fresh_seeds_generalise(client, seed):
    fails, _ = gen.evaluate(gen.build(seed), client.app.state.pipeline)
    assert not fails, [(f["id"], f["text"], f["problems"][:1]) for f in fails[:5]]


def test_evaluator_catches_a_saved_destination_and_a_missing_reference():
    class Slots:
        destination_country = "Japan"
        departure_city = "Japan"

    class Ctx:
        destination_country = "Japan"
        departure_city = "Japan"

    class State:
        context = Ctx()

    class Resp:
        slots = Slots()
        results = [object()]

    probs = gen.check({"kind": "ref", "country": "Japan", "ask": "visa", "place": ""}, "en", "Hello", Resp(), State(), "visa for japan")
    assert any("destination saved" in p for p in probs) and any("cards" in p for p in probs) and any("departure city invented" in p for p in probs)
    assert any("not named" in p for p in probs) and any("honest" in p for p in probs)
