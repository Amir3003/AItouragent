"""The 15 clickable «vibe» example requests (5 per language) and the mandatory privacy consent in the booking form.

Every example goes through the real dialogue pipeline (HTTP /api/agent/chat, fresh session each): no dead ends."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

from agents.messages import EXAMPLE_PROMPTS

ROOT = Path(__file__).resolve().parent.parent
HTML = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
I18N = (ROOT / "static" / "i18n.js").read_text(encoding="utf-8")
JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐]")

EXPECTED = {
    "ru": [
        "Сбежать к тёплому морю в мае без визы, вдвоём из Алматы до 1,8 млн ₸",
        "Мальдивы или Бали для романтики вдвоём — что лучше выбрать?",
        "Италия на неделю в августе: море, красивая архитектура и вкусная еда",
        "Семейный отпуск в Турцию в июне с ребёнком 5 лет, All Inclusive",
        "Хочу на Фукуок в ноябре на 10 ночей из Астаны, спокойный пляж",
    ],
    "kk": [
        "Мамырда визасыз жылы теңізге екеуміз ұшқымыз келеді, бюджет 1,8 млн ₸",
        "Мальдив немесе Бали — бал айына қайсысы жақсы?",
        "Тамызда Италияға 7 түнге: теңіз бен әдемі қалаларды аралау",
        "Маусымда 5 жасар баламен Түркияға All Inclusive демалыс",
        "Қарашада Астанадан Фукуокқа 10 түнге тыныш жағажайға тур",
    ],
    "en": [
        "Warm visa-free beach escape in May for two from Almaty, under $3,500",
        "Maldives or Bali for a honeymoon — which resort fits better?",
        "A week in Italy in August: sunny coast, great food and history",
        "Family getaway to Turkey in June with a 5-year-old, All Inclusive",
        "10 nights in Phu Quoc in November from Astana, quiet beach vibe",
    ],
}
# index → what the example must do: 0 recommends destinations, 1 compares, 2-4 show hotels for a concrete trip
TRIPS = {2: ("Italy", 7), 3: ("Turkey", 7), 4: ("Vietnam", 10)}
VISA_FREE_SEA = {"Vietnam", "Indonesia", "Egypt", "Turkey", "UAE", "Thailand", "Maldives", "Georgia", "Montenegro"}


def chat(client, lang: str, text: str) -> dict:
    r = client.post("/api/agent/chat", json={"message": text, "lang": lang})
    assert r.status_code == 200, r.text
    return r.json()


def test_the_examples_are_exactly_the_agreed_texts():
    assert EXAMPLE_PROMPTS == EXPECTED
    assert sum(len(v) for v in EXAMPLE_PROMPTS.values()) == 15


def test_meta_serves_the_five_examples_per_language(client):
    prompts = client.get("/api/v1/meta").json()["prompts"]
    assert prompts == EXPECTED


@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
@pytest.mark.parametrize("index", [2, 3, 4])
def test_concrete_vibe_examples_show_relevant_hotels_at_once(client, lang, index):
    country, nights = TRIPS[index]
    res = chat(client, lang, EXPECTED[lang][index])
    assert res["state"] == "COMPLETE" and len(res["results"]) >= 3, res["reply"]
    slots = res["slots"]
    assert slots["destination_country"] == country and slots["nights"] == nights and slots["adults"] is not None
    assert all(o["country"] == country for o in res["results"])
    assert "?" not in res["reply"].splitlines()[0]                          # no counter-question before the options
    assert not EMOJI.search(res["reply"])


def test_family_example_keeps_the_child_and_all_inclusive(client):
    for lang in EXPECTED:
        slots = chat(client, lang, EXPECTED[lang][3])["slots"]
        assert slots["children"] == 1 and slots["children_ages"] == [5] and slots["meal_plan"] == "AI"
        assert slots["travel_month"] == 6


def test_phu_quoc_example_departs_from_astana_in_november(client):
    for lang in EXPECTED:
        res = chat(client, lang, EXPECTED[lang][4])
        assert res["slots"]["departure_city"] == "Astana" and res["slots"]["travel_month"] == 11
        assert {o["resort"] for o in res["results"]} == {"Phu Quoc"}


def test_italy_example_says_which_party_size_it_assumed(client):
    ru = chat(client, "ru", EXPECTED["ru"][2])
    assert ru["slots"]["nights"] == 7 and ru["slots"]["adults"] == 2
    assert "допущения: 2 взрослых" in ru["reply"] and "пересчитаю" in ru["reply"]


@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
def test_warm_sea_visa_free_example_recommends_destinations_with_prices(client, lang):
    res = chat(client, lang, EXPECTED[lang][0])
    slots = res["slots"]
    assert slots["travel_month"] == 5 and slots["adults"] == 2 and slots["budget_kzt"] in (1_750_000, 1_800_000)
    assert slots["departure_city"] == ("Almaty" if lang != "kk" else None)             # the Kazakh wording names no city
    assert "warm" in slots["wishes"]
    assert len(re.findall(r"^\d\. ", res["reply"], re.M)) >= 3                       # a numbered shortlist of destinations
    assert re.findall(r"\d[\d  ]{3,}", res["reply"])                                  # …with indicative package prices
    assert res["state"] == "INCOMPLETE" and "destination_country" in res["missing_fields"]


@pytest.mark.parametrize("lang,names", [("ru", ("Мальдивы", "Бали")), ("kk", ("Мальдив", "Бали")), ("en", ("Maldives", "Bali"))])
def test_comparison_example_gives_a_structured_maldives_vs_bali_comparison(client, lang, names):
    res = chat(client, lang, EXPECTED[lang][1])
    reply = res["reply"]
    bullets = [line for line in reply.splitlines() if line.startswith("•")]
    assert len(bullets) >= 2
    for name in names:
        assert any(name in b for b in bullets), (name, reply)
    for b in bullets:                                                                  # each side: format, visa, season and a price
        assert re.search(r"\d[\d  ]{3,}", b)
    assert not res["results"]                                                           # a comparison, not a hotel list
    assert reply.count("\n") >= 3


def test_the_chat_shows_five_chips_and_clicking_one_sends_it():
    assert "prompts.slice(0, 5)" in JS and "chip.dataset.prompt" in JS and "sendMessage(chip.dataset.prompt)" in JS


# ── consent line in the booking form ─────────────────────────────────────────
def test_booking_form_has_a_mandatory_privacy_consent_with_a_new_tab_link():
    modal = HTML[HTML.index('id="booking-modal"'):HTML.index('id="booking-success"')]
    assert 'id="booking-consent"' in modal and 'type="checkbox"' in modal and "required" in modal
    assert modal.index('id="booking-consent"') < modal.index('id="booking-submit"')          # right above the submit button
    assert modal.index('id="booking-error"') < modal.index('id="booking-consent"')           # the message stays clear of the sticky button
    assert 'href="/privacy"' in modal and 'target="_blank"' in modal and 'rel="noopener"' in modal and 'data-legal="privacy"' in modal


def test_consent_text_in_three_languages():
    assert "By submitting, I agree to the <a" in I18N and "Privacy Policy</a> and personal data processing" in I18N
    assert "Отправляя заявку, я соглашаюсь с <a" in I18N and "Политикой конфиденциальности</a> и обработкой персональных данных" in I18N
    assert "Өтінім жібере отырып, мен <a" in I18N and "Құпиялылық саясатымен</a> және дербес деректерді өңдеумен келісемін" in I18N
    assert I18N.count("booking_consent_required:") == 3 and I18N.count("booking_consent_html:") == 3


def test_submit_is_blocked_without_consent_and_the_error_is_shown():
    block = JS[JS.index("bookingForm.addEventListener('submit'"):JS.index("showBookingError('');\n  const label")]
    assert "$('booking-consent').checked" in block and "t('booking_consent_required')" in block and "return;" in block
    assert block.index("$('booking-consent').checked") > block.index("booking_invalid_phone")         # name/phone first, then consent
    assert "privacy_consent: $('booking-consent').checked" in block                                   # the server gets the fact too


def test_consent_row_is_light_and_has_no_emoji():
    rule = CSS[CSS.index(".booking-modal .consent {"):CSS.index("}", CSS.index(".booking-modal .consent {"))]
    assert "background: #f8fafc" in rule and not EMOJI.search(rule + I18N)
