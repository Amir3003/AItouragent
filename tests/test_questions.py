"""Direct-question layer: answer first (from the catalog / pricing engine / knowledge), then a soft question.

The same checks run for every one of the 20 catalogue countries and in Russian, Kazakh and English: nothing here is
specific to one destination."""

from __future__ import annotations

import pytest

import agents.questions as q
from agents.messages import COUNTRY_NAMES
from schemas import SCHENGEN_COUNTRIES, SUPPORTED_COUNTRIES
from schemas import SessionState
from tests.conftest import future, run


def ask(c, text, lang="ru"):
    c.cookies.clear()
    r = c.post("/api/agent/chat", json={"message": text, "lang": lang})
    assert r.status_code == 200, r.text
    data = r.json()
    data["reply"] = data["reply"].replace("\xa0", " ")                 # amounts use a non-breaking space
    return data


def ask_pipeline(c, text, lang="ru"):
    """The same pipeline the chat endpoint runs, without the per-IP rate limit (the matrix below sends hundreds of questions)."""
    from datetime import date
    result, _state = run(c.app.state.pipeline.handle(SessionState(), text, lang=lang, today=date.today()))
    return result.model_dump(mode="json")


def paragraphs(data):
    return [p for p in data["reply"].replace("\xa0", " ").split("\n\n") if p.strip()]


# ── classification ───────────────────────────────────────────────────────────
@pytest.mark.parametrize("text,expected", [
    ("аргентина есть?", q.AVAILABILITY), ("вы делаете черногорию?", q.AVAILABILITY), ("летаете в тайланд?", q.AVAILABILITY),
    ("аргентина бар ма?", q.AVAILABILITY), ("do you have montenegro?", q.AVAILABILITY),
    ("нужна ли виза в турцию?", q.VISA), ("турция визасыз ба?", q.VISA), ("виза керек пе?", q.VISA),
    ("is a visa required for egypt?", q.VISA), ("а безвиз есть?", q.VISA),
    ("сколько стоит в дубай?", q.PRICE), ("почём тур в египет?", q.PRICE), ("дубайға қанша тұрады?", q.PRICE),
    ("how much is a trip to bali?", q.PRICE), ("от скольки тур в турцию?", q.PRICE),
    ("сколько лететь до дубая?", q.FLIGHT), ("есть ли прямой рейс в бали?", q.FLIGHT), ("how long is the flight to rome?", q.FLIGHT),
    ("тікелей рейс бар ма?", q.FLIGHT),
    ("как погода в египте в марте?", q.SEASON), ("когда лучше ехать в таиланд?", q.SEASON), ("best time to visit greece?", q.SEASON),
    ("қашан барған жақсы?", q.SEASON),
])
def test_question_type_from_the_wording(text, expected):
    assert q.classify(text, n_countries=1, n_tokens=len(text.split())) == expected


def test_comparison_needs_two_destinations():
    assert q.classify("что лучше турция или египет?", n_countries=2) == q.COMPARISON
    assert q.classify("which is better, thailand or vietnam?", n_countries=2) == q.COMPARISON
    assert q.classify("что лучше?", n_countries=1) is None or q.classify("что лучше?", n_countries=1) != q.COMPARISON


@pytest.mark.parametrize("text", ["Хочу в Турцию на 7 ночей", "Турция, 2 взрослых", "Привет", "1 июля"])
def test_plain_requests_are_not_questions(text):
    assert q.classify(text.lower(), n_countries=1, n_tokens=len(text.split())) is None


# ── the same checks for every catalogue country ──────────────────────────────
TEMPLATES = {
    "ru": {"avail": "{c} есть?", "visa": "{c} — нужна ли виза?", "price": "{c} сколько стоит?", "flight": "{c} сколько лететь?"},
    "kk": {"avail": "{c} бар ма?", "visa": "{c} виза керек пе?", "price": "{c} қанша тұрады?", "flight": "{c} қанша сағат ұшамыз?"},
    "en": {"avail": "Do you have {c}?", "visa": "Is a visa required for {c}?", "price": "How much does {c} cost?",
           "flight": "How long is the flight to {c}?"},
}
SOFT = {"ru": "Если хотите", "kk": "Қаласаңыз", "en": "If you like"}
VISA_WORDS = {
    "free": {"ru": "не нужна", "kk": "қажет емес", "en": "do not need a visa"},
    "arrival": {"ru": "по прилёту", "kk": "келген кезде", "en": "on arrival"},
    "schengen": {"ru": "шенген", "kk": "Шенген", "en": "Schengen"},
    "cyprus": {"ru": "Pro-Visa", "kk": "Pro-Visa", "en": "Pro-Visa"},
}
UNITS = {"ru": "ч ", "kk": "сағ", "en": " h "}


@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
def test_answer_first_then_a_soft_question_for_every_country(client_factory, lang):
    c = client_factory()
    for country in SUPPORTED_COUNTRIES:
        name = COUNTRY_NAMES[lang][country]
        for kind, template in TEMPLATES[lang].items():
            data = ask_pipeline(c, template.format(c=name), lang)
            where = f"{lang}/{country}/{kind}: {data['reply'][:300]}"
            assert data["state"] == "INCOMPLETE" and not data["results"], where
            parts = paragraphs(data)
            assert len(parts) >= 2, where
            first, last = parts[0], parts[-1]
            assert SOFT[lang] in last, where                         # a soft transition, not a form
            assert not first.startswith(("Принято", "Noted", "Қабылданды")), where
            if kind == "avail":
                assert "₸" in first, where                           # a real reference price
                assert any(ch.isdigit() for ch in first), where
            elif kind == "price":
                assert "₸" in first, where
            elif kind == "visa":
                visa_kind = q.visa_kind(country)
                assert VISA_WORDS[visa_kind][lang].lower() in first.lower(), where
            else:
                assert UNITS[lang] in first + " ", where


def test_the_reference_price_comes_from_the_pricing_engine(client_factory):
    c = client_factory()
    reply = ask(c, "Аргентина есть?")["reply"]
    assert "Да, Аргентина есть" in reply and "5 отелей" in reply and "Буэнос-Айрес" in reply
    assert "безвиз" in reply and "30 дней" in reply


def test_phu_quoc_and_montenegro_questions(client_factory):
    c = client_factory()
    reply = ask(c, "Фукуок есть?")["reply"]
    assert "Фукуок" in reply and "5 отелей" in reply and "₸" in reply
    flight = ask(c, "Сколько лететь на Фукуок?")["reply"]
    assert "пересадк" in flight
    visa = ask(c, "Нужна ли виза в Черногорию?")["reply"]
    assert "безвиз" in visa and "30 дней" in visa


def test_visa_rules_follow_the_catalogue_data():
    for country in SCHENGEN_COUNTRIES:
        assert q.visa_kind(country) == "schengen"
    assert q.visa_kind("Cyprus") == "cyprus" and q.visa_kind("Turkey") == "free"


def test_a_question_with_known_dates_keeps_them_in_the_understood_line(client_factory):
    reply = ask(c := client_factory(), "Сколько стоит в Турцию в июле?")["reply"]
    parts = reply.split("\n\n")
    assert parts[0].startswith("Турция: пакеты") and "июле" in reply
    assert parts[1].startswith("Принято") and parts[2].startswith("Если хотите")
    assert "даты" not in parts[2]                                   # the month is known: only the rest is asked
    assert c is not None


# ── unsupported countries: honest, with analogues ────────────────────────────
@pytest.mark.parametrize("lang,text,analog", [
    ("ru", "Япония есть?", "Таиланд"), ("ru", "Нужна ли виза в Китай?", "Вьетнам"), ("kk", "Жапония бар ма?", "Тайланд"),
    ("en", "Do you have Japan?", "Thailand"),
])
def test_unsupported_country_gets_an_honest_answer_with_analogues(client_factory, lang, text, analog):
    data = ask(client_factory(), text, lang)
    first = paragraphs(data)[0]
    assert data["state"] == "INCOMPLETE" and analog in first and "₸" in first
    assert not first.startswith(("Да,", "Yes", "Иә"))
    assert "20" in first                                             # how many destinations the catalogue really has
    assert any(w in first for w in ("менеджер", "manager"))


# ── comparison and season ────────────────────────────────────────────────────
def test_comparison_lists_both_destinations_with_prices(client_factory):
    data = ask(client_factory(), "Что лучше: Турция или Египет?")
    first = data["reply"].split("\n\n")[0]
    assert "• Турция" in first and "• Египет" in first and first.count("₸") >= 3
    assert "выгоднее" in first


def test_season_answer_for_a_country_without_a_beach_profile(client_factory):
    reply = ask(client_factory(), "Когда лучше ехать в Грецию?")["reply"]
    assert "июнь–сентябрь" in reply.split("\n\n")[0]


# ── budget corridor ──────────────────────────────────────────────────────────
@pytest.mark.parametrize("text,expected", [
    ("3-4млн", (3_000_000, 4_000_000)), ("3–4 млн", (3_000_000, 4_000_000)), ("3—4 млн", (3_000_000, 4_000_000)),
    ("3,5-4 млн", (3_500_000, 4_000_000)), ("от 3 до 4 млн", (3_000_000, 4_000_000)), ("$2000-3000", (1_000_000, 1_500_000)),
    ("3 000 000 - 4 000 000", (3_000_000, 4_000_000)),
])
def test_budget_corridor_parsing(text, expected):
    from agents.rule_parser import extract_budget_range
    assert extract_budget_range(text, 500) == expected


@pytest.mark.parametrize("text", ["с 10 по 17 июня", "7-10 ночей", "2-3 взрослых", "10-12 июля"])
def test_dates_and_nights_are_not_a_budget(text):
    from agents.rule_parser import extract_budget_range
    assert extract_budget_range(text, 500) is None


def test_corridor_is_shown_with_both_bounds(client_factory):
    reply = ask(client_factory(), "Хочу в Турцию, бюджет 3-4млн")["reply"]
    assert "Принято" in reply and "3 000 000 – 4 000 000 ₸" in reply


def test_budget_for_everyone_versus_per_person(client_factory):
    c = client_factory()
    day = future().isoformat()
    everyone = ask(c, f"Турция с {day} на 7 ночей, нас трое, бюджет 3-4млн на всех")["reply"]
    assert "3 000 000 – 4 000 000 ₸" in everyone and "3 взрослых" in everyone
    each = ask(c, f"Турция с {day} на 7 ночей, нас трое, бюджет 1-1,5 млн на человека")["reply"]
    assert "3 000 000 – 4 500 000" in each


def test_hotels_inside_the_corridor_come_first(client_factory):
    c = client_factory()
    data = ask(c, f"Турция с {future().isoformat()} на 7 ночей, 2 взрослых, бюджет 1,45-1,8 млн")
    totals = [o["total_price_kzt"] for o in data["results"]]
    assert data["state"] == "COMPLETE" and totals and max(totals) <= 1_800_000
    inside = [t >= 1_450_000 for t in totals]
    assert inside == sorted(inside, reverse=True)                   # no cheaper-than-corridor hotel before an in-range one
    assert any(inside)


def test_we_are_two_means_two_adults(client_factory):
    reply = ask(client_factory(), f"Турция с {future().isoformat()} на 7 ночей, нас двое")["reply"]
    assert "2 взрослых" in reply


# ── a new idea drops the old destination ─────────────────────────────────────
def test_asking_for_advice_forgets_the_previous_country(client_factory):
    c = client_factory()
    day = future().isoformat()
    first = c.post("/api/agent/chat", json={"message": f"Турция с {day} на 7 ночей, 2 взрослых", "lang": "ru"}).json()
    assert first["state"] == "COMPLETE" and first["results"]
    second = c.post("/api/agent/chat", json={"message": "нет, давай 3 человека и посоветуй страны для отдыха", "lang": "ru"}).json()
    assert second["state"] == "INCOMPLETE" and not second["results"]
    assert second["slots"]["destination_country"] is None and second["slots"]["adults"] == 3
    assert "Принято" in second["reply"] and "Турция" not in second["reply"].split("\n\n")[0]


def test_informational_questions_in_a_row_do_not_trigger_the_loop_guard(client_factory):
    """A visa question after an availability question is still a question: no assumed defaults, no full selection."""
    with client_factory() as c:
        first = c.post("/api/agent/chat", json={"message": "Аргентина есть?", "lang": "ru"})
        assert first.status_code == 200
        second = c.post("/api/agent/chat", json={"message": "Нужна ли виза в Черногорию?", "lang": "ru"})
        data = second.json()
        reply = data["reply"].replace("\xa0", " ")
        assert "Чтобы не ходить по кругу" not in reply
        assert "виза не нужна" in reply and not data["results"]
