"""Free-form questions: sightseeing answers stay inside the asked country, hello / small talk is answered politely in the
language of the message, and the Kazakh hotel card has no Russian copy left."""

from __future__ import annotations

import asyncio
import re
from pathlib import Path

from agents.optimizer import catalog_text
from agents.sights import SIGHTS
from tests.test_kazakh_consultant import CATALOG, TODAY, converse, pipeline
from schemas import SessionState

ROOT = Path(__file__).resolve().parent.parent
# Places that belong to other countries: none of them may show up in the Vietnam answer.
FOREIGN_FOR_VIETNAM = ("Пхукет", "Бали", "Бангкок", "Таиланд", "Phuket", "Bangkok", "Thailand", "Пхукет", "Тайланд", "Мальдив", "Maldives")


def test_sightseeing_questions_answer_for_the_named_country_only():
    ru, = converse("Что посмотреть во Вьетнаме?", lang="ru")
    en, = converse("What are the best sights in Vietnam?", lang="en")
    kk, = converse("Вьетнамда не көруге болады?", lang="kk")
    for reply, golden, hand in ((ru, "Золотой мост", "Рука Бога"), (en, "Golden Bridge", "Hand of God"), (kk, "Алтын көпір", "Құдайдың қолы")):
        text = reply.reply
        assert golden in text and hand in text, text
        assert ("Дананг" in text or "Da Nang" in text) and ("Фукуок" in text or "Phu Quoc" in text) and ("Нячанг" in text or "Nha Trang" in text)
        assert not any(w in text for w in FOREIGN_FOR_VIETNAM), text
        assert reply.state == "INCOMPLETE"               # the answer is followed by what is still needed to price a package
    assert "Золотой мост" not in converse("Что посмотреть в Турции?", lang="ru")[0].reply     # another country, another answer
    assert "Саграда" in converse("Что посмотреть в Испании?", lang="ru")[0].reply
    for country, langs in SIGHTS.items():               # the three languages describe the same places, in the same order
        assert len(langs["ru"]) == len(langs["en"]) == len(langs["kk"]) >= 4, country


def test_greetings_and_small_talk_get_a_polite_hello_and_an_offer_in_the_users_language():
    cases = (("Привет, как дела?", "ru", "Здравствуйте", "куда хотите поехать"),
             ("Hi, how are you?", "en", "Hello", "Tell me where"),
             ("Сәлем, қалың қалай?", "kk", "Сәлеметсіз бе", "Қай бағытқа"))
    for text, lang, hello, offer in cases:
        reply, = converse(text, lang=lang)
        assert hello in reply.reply and offer in reply.reply, reply.reply
        assert reply.state == "INCOMPLETE" and not reply.slots.destination_country
        assert "Принято" not in reply.reply and "Noted" not in reply.reply            # nothing was invented from the small talk
    ru, = converse("Привет, хочу в Турцию на 7 ночей", lang="ru")                      # a hello that also carries a request is a request
    assert ru.slots.destination_country == "Turkey" and ru.slots.nights == 7


def test_kazakh_hotel_card_has_no_russian_copy():
    russian_only = re.compile(r"[ёщъ]|\b(?:зв|без|для|или|на|по|от|около|отзывам|рейтинг)\b", re.I)   # "м" / "км" are Kazakh too
    for hotel in CATALOG[:60]:
        texts = [*catalog_text.pros_kk(hotel), *catalog_text.cons_kk(hotel), catalog_text.summary_kk(hotel),
                 catalog_text.beach_text_kk(hotel), catalog_text.children_text_kk(hotel)]
        for text in texts:
            assert text
            assert not russian_only.search(text), (hotel.name, text)
    # every Russian catalogue string shown in the room list has a Kazakh twin in the client dictionary
    i18n = (ROOT / "static" / "i18n.js").read_text(encoding="utf-8")
    kk_part = i18n.split("const ROOM_DESC_KK")[1].split("function getRoomDescription")[0]
    from catalog_data import CLEAN_AMENITIES_BY_TIER, DESTINATION_ROOM_ARCHETYPES
    for rooms in DESTINATION_ROOM_ARCHETYPES.values():
        for name, desc, *_rest in rooms:
            assert desc in kk_part and f"'{name}'" in kk_part, (name, desc)
    amenities_kk = i18n.split("const AMENITY_KK = {")[1].split("};")[0]
    for included, excluded, _vip in CLEAN_AMENITIES_BY_TIER.values():
        for item in [*included, *excluded]:
            assert f"'{item}'" in amenities_kk, item
    app = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "getRoomName(room, lang)" in app and "localCountryCity(h, state.lang)" in app and "hotel[`${base}_kk`]" in app
    assert "Багаж" not in app.split("const fmtBaggage")[1].split("kk")[1][:60]
