"""Audit MAJ-05/06/07: geography, dates, slot lifecycle and explicit validation messages."""

from datetime import date

import pytest

from agents.context import apply_extraction
from agents.rule_parser import parse_message
from schemas import TravelContext
from tests.conftest import future

TODAY = date(2026, 12, 1)


def P(text, **kw):
    return parse_message(text, today=TODAY, **kw)


# ── geography ────────────────────────────────────────────────────────────────
def test_china_is_not_thailand():
    assert P("Китай").slots.destination_country == "China"
    assert P("Хочу в Китай на 7 ночей").slots.destination_country not in ("Thailand", None)
    assert P("Тайвань").slots.destination_country == "Taiwan"


@pytest.mark.parametrize("text", ["on the side of the road", "male traveler", "from city center", "a la carte dinner"])
def test_no_substring_hits(text):
    slots = P(text).slots
    assert slots.destination_country is None and slots.departure_city is None


def test_alanya_is_turkey_not_almaty():
    slots = P("from alanya").slots
    assert slots.destination_city == "Alanya" and slots.destination_country == "Turkey"
    assert slots.departure_city is None
    assert P("вылет из Алматы в Пхукет").slots.departure_city == "Almaty"


def test_inflected_russian_and_kazakh_forms():
    assert P("тур в Дубае").slots.destination_country == "UAE"
    assert P("в Анталью на 7 ночей").slots.destination_city == "Antalya"
    assert P("Дубайға барғым келеді").slots.destination_country == "UAE"


def test_unsupported_destination_is_reported_not_guessed():
    for text in ("Бразилия на неделю", "хочу в Японию", "Tokyo for a week"):
        merged = apply_extraction(TravelContext(), P(text).slots, today=TODAY)
        assert merged.context.destination_country is None, text
        assert [i.code for i in merged.issues] == ["unsupported_destination"], text


# ── dates ────────────────────────────────────────────────────────────────────
def test_decimal_million_is_budget_not_a_date():
    r = P("бюджет 2.5 млн, Дубай")
    assert r.slots.check_in is None and r.slots.budget_kzt == 2_500_000


def test_month_prefix_collisions():
    assert P("отдых в Мармарисе").slots.check_in is None       # not "мар" -> March
    assert P("may 7 nights Dubai").slots.check_in is None       # not May 7
    assert P("in jungle trek").slots.check_in is None
    assert P("trip in maybe october").slots.check_in is None


def test_calendar_validity():
    r = P("2026-02-31")
    assert r.slots.check_in is None and [i.code for i in r.issues] == ["invalid_date"]
    assert [i.code for i in P("31 февраля").issues] == ["invalid_date"]
    assert P("30 апреля").slots.check_in == date(2027, 4, 30)
    assert [i.code for i in P("31 апреля").issues] == ["invalid_date"]


def test_day_month_without_year_rolls_to_next_year():
    assert P("20 октября").slots.check_in == date(2027, 10, 20)
    assert P("20 декабря").slots.check_in == date(2026, 12, 20)
    assert P("в октябре").slots.check_in == date(2027, 10, 15)
    assert P("Phuket departing Nov 10").slots.check_in == date(2027, 11, 10)


def test_past_explicit_date_is_rejected_with_message():
    parsed = P("Дубай 7 ночей, вылет 2020-01-01")
    assert parsed.slots.check_in == date(2020, 1, 1)
    merged = apply_extraction(TravelContext(), parsed.slots, today=TODAY)
    assert merged.context.check_in is None
    assert [i.code for i in merged.issues] == ["date_past"]


def test_relative_and_range_dates():
    assert P("завтра").slots.check_in == date(2026, 12, 2)
    assert P("через неделю").slots.check_in == date(2026, 12, 8)
    assert P("любая дата").slots.check_in == date(2026, 12, 22)
    r = P("с 5 по 12 января")
    assert r.slots.check_in == date(2027, 1, 5) and r.slots.nights == 7


def test_api_rejects_past_date_with_clear_message(client):
    r = client.post("/api/agent/chat", json={"message": "Dubai 7 nights, 2 adults, 2020-01-01, budget 3 million tenge", "lang": "en"}).json()
    assert r["state"] == "INCOMPLETE" and "check_in" in r["missing_fields"]
    assert any(i["code"] == "date_past" for i in r["issues"]) and "in the past" in r["reply"]


# ── money / numbers ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("text,expected", [
    ("бюджет $2 500", 1_250_000), ("budget $2,200", 1_100_000), ("3 000 000 tenge", 3_000_000), ("1 800 000 ₸", 1_800_000),
    ("2 млн", 2_000_000), ("500к", 500_000), ("до 1 500 000", 1_500_000), ("1500000", 1_500_000),
])
def test_budget_formats(text, expected):
    assert P(text, kzt_per_usd=500).slots.budget_kzt == expected


def test_usd_rate_comes_from_settings():
    assert P("$1000", kzt_per_usd=450).slots.budget_kzt == 450_000


def test_nights_weeks_and_numbers_do_not_collide():
    assert P("на 10 ночей").slots.nights == 10
    assert P("на неделю").slots.nights == 7 and P("две недели").slots.nights == 14
    r = P("2 взрослых, 7 ночей, бюджет 2 000 000 ₸")
    assert (r.slots.adults, r.slots.nights, r.slots.budget_kzt) == (2, 7, 2_000_000)


# ── dialogue lifecycle ───────────────────────────────────────────────────────
def test_no_children_resets_children_and_ages():
    ctx = TravelContext(destination_country="Turkey", adults=2, children=2, children_ages=[5, 8])
    merged = apply_extraction(ctx, P("без детей").slots, today=TODAY).context
    assert merged.children == 0 and merged.children_ages == [] and merged.adults == 2
    assert merged.destination_country == "Turkey"


def test_children_without_ages_are_never_invented(client):
    iso = future().isoformat()
    r = client.post("/api/agent/chat", json={"message": f"Turkey for 7 nights, 2 adults and 2 kids, check in {iso}, budget 6 million tenge", "lang": "en"}).json()
    assert r["state"] == "INCOMPLETE" and r["missing_fields"] == ["children_ages"]
    assert r["slots"]["children"] == 2 and r["slots"]["children_ages"] == []
    assert "age" in r["reply"].lower()
    done = client.post("/api/agent/chat", json={"message": "6 and 9", "lang": "en"}).json()
    assert done["state"] == "COMPLETE" and done["slots"]["children_ages"] == [6, 9]


def test_validation_error_is_explained_and_slots_are_kept(client):
    iso = future().isoformat()
    client.post("/api/agent/chat", json={"message": f"Dubai for 7 nights, 2 adults, check in {iso}, budget 3 million tenge", "lang": "en"})
    r = client.post("/api/agent/chat", json={"message": "actually 9 adults and 45 nights", "lang": "en"}).json()
    codes = {i["code"] for i in r["issues"]}
    assert {"invalid_adults", "invalid_nights"} <= codes
    assert "1 to 6 adults" in r["reply"] and "1 to 30 nights" in r["reply"]
    assert r["slots"]["adults"] == 2 and r["slots"]["nights"] == 7 and r["slots"]["destination_country"] == "UAE"
    assert r["state"] == "COMPLETE"  # earlier parameters still produce a search


def test_party_larger_than_capacity_keeps_previous_party():
    ctx = TravelContext(destination_country="Turkey", adults=4, children=1, children_ages=[5])
    ext = P("3 children aged 3, 4 and 5").slots
    merged = apply_extraction(ctx, ext, today=TODAY)
    assert merged.context.adults == 4 and merged.context.children == 1
    assert "too_many_guests" in [i.code for i in merged.issues]


def test_numeric_reply_answers_pending_question():
    assert P("9", expecting=["nights"]).slots.nights == 9
    assert P("6 и 8", expecting=["children_ages"]).slots.children_ages == [6, 8]
    assert P("9").slots.nights is None  # without context a bare number means nothing


def test_garbage_input_never_raises():
    for text in ["", "   ", "\x00\x01", "💥" * 300, "SELECT * FROM leads;--", "{{7*7}}", "<script>alert(1)</script>"]:
        assert P(text).slots is not None


# ── children's ages that coincide with the number of children ────────────────
@pytest.mark.parametrize("text, children, ages", [
    ("2 взр 3 ребенка 3 5 и 7 лет", 3, [3, 5, 7]),
    ("2 взр 3 ребёнка 3, 5 и 7 лет", 3, [3, 5, 7]),
    ("2 взрослых 3 детей 3 5 и 7 лет на 7 ночей", 3, [3, 5, 7]),
    ("2 детей 2 и 6 лет", 2, [2, 6]),
    ("2 взр 2 ребенка 5 и 7 лет", 2, [5, 7]),
    ("2 adults 3 kids 3 5 and 7 years", 3, [3, 5, 7]),
    ("2 ересек 3 бала 3 5 және 7 жас", 3, [3, 5, 7]),
    ("2 взр 1 ребенок 3 года", 1, [3]),
])
def test_ages_after_the_child_noun_are_all_kept(text, children, ages):
    from agents import advisor

    slots = P(text).slots
    assert (slots.children, slots.children_ages) == (children, ages)
    sig = advisor.parse_signals(text, TODAY)
    assert sig.child_ages in (None, ages)                 # the advisor's own scan must never contradict the parser


def test_ages_run_does_not_swallow_nights_or_budget():
    slots = P("2 взр 2 ребенка 4 и 9 лет на 7 ночей, бюджет 3 млн").slots
    assert (slots.adults, slots.children, slots.children_ages, slots.nights, slots.budget_kzt) == (2, 2, [4, 9], 7, 3_000_000)
    # a bare list without an age unit is not guessed: the consultant asks for the ages instead
    assert not P("3 ребенка 3 5 7").slots.children_ages
