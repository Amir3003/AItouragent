"""Kazakh (`lang="kk"`): the consultant answers entirely in Kazakh — no Russian paragraphs, no silent fallback —
and the booking / passport modals have a complete Kazakh dictionary."""

from __future__ import annotations

import asyncio
import re
from datetime import date, timedelta
from pathlib import Path

import pytest

from agents import knowledge as kb
from agents.critic import PydanticCriticAndValidatorAgent
from agents.extractor import IntentAndSlotExtractorAgent
from agents.knowledge_kk import KK_DESTS, KK_HUBS
from agents.messages import effective_lang
from agents.optimizer import RouteAndBudgetOptimizerAgent
from agents.orchestrator import AltolitePipeline
from catalog import build_catalog
from schemas import SessionState

TODAY = date(2026, 12, 4)
CATALOG = build_catalog()
KAZAKH_LETTERS = set("әғқңөұүһіӘҒҚҢӨҰҮҺІ")
# Words that only a Russian sentence contains (Kazakh copy never uses them); matched as whole lowercase words.
RUSSIAN_MARKERS = {
    "принято", "учётом", "сезона", "рассматривал", "какое", "направлений", "ближе", "чтобы", "посчитать", "подскажите",
    "ночей", "взрослых", "взрослый", "вылет", "пожеланий", "скажите", "назовите", "питание", "честно",
    "стыковка", "общее", "правило", "расписание", "подтверждает", "состав", "гостей", "если", "для", "что",
    "это", "или", "можно", "нужно", "ваши", "вам", "вас", "вы", "вашу", "компанию", "сомнения", "оправданны", "допущения",
    "ориентировочные", "даты", "заезд", "дешевле", "дороже", "стоимость", "главная", "рекомендация", "подборка", "готова",
}


def pipeline() -> AltolitePipeline:
    return AltolitePipeline(IntentAndSlotExtractorAgent(None), RouteAndBudgetOptimizerAgent(CATALOG), PydanticCriticAndValidatorAgent())


def converse(*messages: str, lang: str = "kk"):
    pl, state, out = pipeline(), SessionState(), []
    for text in messages:
        response, state = asyncio.run(pl.handle(state, text, lang=lang, today=TODAY))
        out.append(response)
    return out


def russian_words(reply: str) -> list[str]:
    words = re.findall(r"[а-яёәғқңөұүһі]+", reply.lower())
    return sorted({w for w in words if w in RUSSIAN_MARKERS})


def assert_kazakh(reply: str) -> None:
    assert russian_words(reply) == [], f"Russian words in a Kazakh reply: {russian_words(reply)}\n{reply}"
    for paragraph in re.split(r"\n\s*\n", reply):
        letters = [c for c in paragraph if c.isalpha()]
        cyrillic = [c for c in letters if "а" <= c.lower() <= "я" or c.lower() in "әғқңөұүһіё"]
        if len(cyrillic) >= 40:
            assert any(c in KAZAKH_LETTERS for c in paragraph), f"paragraph without a single Kazakh letter:\n{paragraph}"


def iso(days: int) -> str:
    return (TODAY + timedelta(days=days)).isoformat()


def test_recommendation_by_season_is_kazakh():
    first = converse("Қайырлы күн! Қаңтарда 2 ересек адамға теңізге ұшқымыз келеді, бірақ желсіз әрі жылы болсын, балалар жоқ")[0]
    assert first.lang == "kk" and first.state == "INCOMPLETE"
    assert_kazakh(first.reply)
    assert first.reply.startswith("Қабылданды:")
    assert "Пхукет (Тайланд)" in first.reply and "Фукуок (Вьетнам)" in first.reply
    assert "Осы бағыттардың қайсысы" in first.reply


def test_final_selection_summary_is_kazakh():
    replies = converse(
        "Қайырлы күн! Қаңтарда 2 ересек адамға теңізге ұшқымыз келеді, бірақ желсіз әрі жылы болсын, балалар жоқ",
        "Тамаша! Пхукетке Астанадан 7 түнге ұшайық, бюджетіміз 3 млн теңгеге дейін",
    )
    final = replies[-1]
    assert final.state == "COMPLETE" and final.results
    assert_kazakh(final.reply)
    for label in ("Таңдау дайын —", "Бағыт:", "Күндері мен ұзақтығы:", "Құрамы:", "Толық пакет құны:", "Басты ұсыныс:"):
        assert label in final.reply, label
    assert "ұшу қаласы: Астана" in final.reply and "7 түн" in final.reply
    assert "«Өтінім қалдыру»" in final.reply          # the closing invitation


@pytest.mark.parametrize("text", [
    "Мальдивке Астанадан Дубай арқылы ұшқым келеді",
    "Мальдивте ауысып ұшу қалай болады? Астанадан Дубай арқылы ма, Ыстамбұл арқылы ма?",
])
def test_transfer_advice_is_kazakh(text):
    reply = converse(text)[0].reply
    assert_kazakh(reply)
    assert "Дубай:" in reply and "виза керек емес" in reply and "Жалпы ереже" in reply


def test_meal_advice_is_kazakh():
    reply = converse("Азияда тамақ қандай, All Inclusive бар ма?")[0].reply
    assert_kazakh(reply)
    assert "Азияда тамақтану" in reply and "Пхукет (Тайланд):" in reply


def test_accommodation_advice_is_kazakh():
    reply = converse(f"Дубай, {iso(40)} бастап 7 түнге, 4 ересек және 2 бала, екі бөлме немесе вилла керек")[0].reply
    assert_kazakh(reply)
    assert "жалғас бөлме" in reply or "вилла" in reply.lower()


def test_exclusion_and_season_doubts_are_kazakh():
    reply = converse("Түркия мен Дубай суық, қаңтарда теңізге барғымыз келеді, 2 ересек")[0].reply
    assert_kazakh(reply)
    assert "қарастырылмайды: Түркия, БАӘ" in reply and "Бұл бағыттар бойынша күмәніңіз орынды" in reply


def test_flexibility_and_approximate_dates_are_kazakh():
    reply = converse(f"Дубай, Астанадан ұшамын, бірақ Алматыдан арзан болса соны қарастырыңыз, {iso(45)} бастап 7 түнге, 2 ересек, бюджет 5 млн теңге")[0]
    assert reply.state == "COMPLETE"
    assert_kazakh(reply.reply)
    assert "икемді нұсқаларды салыстырдым" in reply.reply
    month = converse("Желтоқсанда Дубайға Астанадан 7 түнге, 2 ересек, бюджет 5 млн теңге")[0].reply
    assert_kazakh(month)
    assert "Күндер шамамен алынған" in month


def test_new_year_and_loop_guard_are_kazakh():
    replies = converse("Жаңа жылға теңізге барғымыз келеді", "Не ұсынасыз?", "Білмеймін, өзіңіз таңдаңыз")
    for r in replies:
        assert_kazakh(r.reply)
    assert replies[0].reply.startswith("Қабылданды:") or "Жаңа жыл" in replies[0].reply


def test_budget_mismatch_and_errors_are_kazakh():
    reply = converse(f"Мальдивке {iso(40)} бастап 7 түнге, 2 ересек, бюджет 300 мың теңге")[0]
    assert reply.state == "BUDGET_MISMATCH"
    assert_kazakh(reply.reply)
    assert "Бюджетті арттырыңыз" in reply.reply


def test_kazakh_text_in_russian_interface_gets_kazakh_answer():
    assert effective_lang("ru", "Қаңтарда Пхукетке барғымыз келеді") == "kk"
    assert effective_lang("ru", "Хотим в январе на Пхукет") == "ru"
    assert effective_lang("en", "Қаңтарда Пхукетке") == "en"       # an explicit English UI stays English
    assert effective_lang("kk", "Hello") == "kk"
    response = converse("Қаңтарда Пхукетке Астанадан 7 түнге барғымыз келеді, 2 ересек", lang="ru")[0]
    assert response.lang == "kk"
    assert_kazakh(response.reply)


def test_russian_and_english_replies_are_unchanged():
    ru = converse(f"Дубай из Астаны на 7 ночей, 2 взрослых, заезд {iso(40)}, бюджет 5 млн тенге", lang="ru")[0].reply
    assert "Подборка готова" in ru and "Главная рекомендация" in ru
    en = converse(f"Dubai from Astana for 7 nights, 2 adults, check in {iso(40)}, budget 5 million tenge", lang="en")[0].reply
    assert "Your selection is ready" in en
    assert not any(c in KAZAKH_LETTERS for c in ru + en)


def test_every_destination_and_hub_has_kazakh_copy():
    assert set(KK_DESTS) == set(kb.DESTINATIONS)
    for key, dest in kb.DESTINATIONS.items():
        kk = KK_DESTS[key]
        assert len(kk["notes"]) == len(dest.notes), key               # same seasons, same order
        for field in ("name", "pitch", "meal"):
            assert kk[field].strip(), (key, field)
        for month in range(1, 13):
            assert kb.note_for(dest, month, "kk") != "" or kb.note_for(dest, month, "ru") == "", (key, month)
        assert any(c in KAZAKH_LETTERS for c in "".join(kk["notes"]) + kk["pitch"] + kk["meal"]), key
    assert set(KK_HUBS) == set(kb.HUBS)


# ── the dictionary of the web UI ────────────────────────────────────────────────────────────────────────────
I18N = (Path(__file__).resolve().parent.parent / "static" / "i18n.js").read_text(encoding="utf-8")


def _block(name: str) -> str:
    start = I18N.index(f"\n  {name}: {{")
    nxt = [I18N.find(f"\n  {n}: {{", start + 5) for n in ("en", "ru", "kk")]
    end = min([i for i in nxt if i > 0] + [I18N.index("\n};", start)])
    return I18N[start:end]


def _keys(name: str) -> set[str]:
    return set(re.findall(r"^\s{4}(\w+):", _block(name), re.M)) | set(re.findall(r",\s(\w+):\s", _block(name)))


def _value(name: str, key: str) -> str:
    match = re.search(rf"^\s{{4}}{key}:\s*(?:\([^)]*\)\s*=>\s*)?[`']([^`'\n]*)", _block(name), re.M)
    assert match, (name, key)
    return match.group(1)


def test_kazakh_dictionary_is_complete():
    missing = sorted(k for k in _keys("ru") if k not in _keys("kk"))
    assert missing == [], f"kk lacks keys that ru has: {missing}"


def test_booking_and_passport_modals_are_in_kazakh():
    expected = {
        "booking_eyebrow": "БРОНДАУҒА ӨТІНІМ",
        "booking_label_name": "Негізгі қонақтың аты-жөні",
        "booking_label_phone": "WhatsApp / телефон нөмірі (ел кодымен)",
        "pp_eyebrow": "МІНДЕТТІ ЕМЕС · ШАРТ ҮШІН",
        "pp_title": "Төлқұжат деректері",
        "pp_iin": "Тапсырыс берушінің ЖСН (12 сан)",
        "pp_city": "Қала",
        "pp_tourist": "Турист ${n}",
        "pp_last_name": "Тегі (латынша)",
        "pp_first_name": "Аты (латынша)",
        "pp_birth": "Туған күні",
        "pp_number": "Төлқұжат нөмірі",
        "pp_issue": "Берілген күні",
        "pp_expiry": "Жарамдылық мерзімі",
        "pp_citizenship": "Азаматтығы",
        "pp_cancel": "Бас тарту",
        "pp_submit": "Төлқұжат деректерін жіберу",
    }
    for key, text in expected.items():
        assert _value("kk", key) == text, key
    for key in ("booking_eyebrow", "booking_label_name", "booking_label_phone", "pp_title", "pp_iin", "pp_last_name"):
        assert not re.search(r"[ЁёЩщЪъЭэ]", _value("kk", key)), key       # no Russian-only letters in the Kazakh strings


def test_passport_form_hooks_are_localised():
    app = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    html = (Path(__file__).resolve().parent.parent / "static" / "index.html").read_text(encoding="utf-8")
    assert 'placeholder="DD.MM.YYYY"' not in app and "pp_date_ph" in app       # the date hint follows the language
    assert "Казахстан'" not in app.split("renderPassportForm")[1][:900]         # default citizenship follows the language too
    for key in ("pp_date_ph", "pp_citizenship_default", "close_label", "passport_notes_aria"):
        assert key in _keys("en") and key in _keys("ru") and key in _keys("kk"), key
    assert 'data-i18n-aria="passport_notes_aria"' in html and 'data-i18n-aria="close_label"' in html


def test_chat_greeting_follows_the_language_switch():
    app = (Path(__file__).resolve().parent.parent / "static" / "app.js").read_text(encoding="utf-8")
    set_lang = app.split("function setLanguage")[1].split("\n}\n")[0]
    assert "renderWelcome()" in set_lang                                         # switching to KK/EN/RU redraws the greeting
    assert "welcomeEl = addMessage('assistant', t('welcome_msg'))" in app       # the same bubble that init() created
    assert _value("kk", "welcome_msg").startswith("Сәлеметсіз бе")
