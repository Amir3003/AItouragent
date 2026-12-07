"""Questions that are not about one destination: the whole catalogue, the Lanvek AI service itself, and off-topic messages.

  * CATALOG  — «какие страны есть», «что за 20 направлений», «what countries do you have», «қай елдер бар».
               The list is built from the LIVE catalogue (countries, resorts, hotel count), never typed by hand.
  * SITE     — how the service works, BETA, agency vs. operator, how reliable the prices are, what a package includes,
               baggage / transfer / insurance, booking, contract, payment, passport, hot tours / instalments, privacy.
  * OFFTOPIC — jokes, code, politics, provocations: a polite turn back to tour selection that never touches the slots.

Every statement here mirrors what the product really does: indicative prices (a manager confirms the final tariff), a lead goes
to a manager, optional passport details speed up the contract, there is no online payment, no insurance or transfer in the price.
"""

from __future__ import annotations

import re
from typing import Optional, Sequence

from agents import messages as msg
from catalog import RESORT_KK, RESORT_RU
from schemas import (
    ARRIVAL_COUNTRIES,
    CATALOG_DESTINATIONS,
    SCHENGEN_COUNTRIES,
    SUPPORTED_COUNTRIES,
    VISA_FREE_COUNTRIES,
    Hotel,
)

CATALOG, SITE, OFFTOPIC = "catalog_overview", "site_and_service", "off_topic"


def _lg(lang: str) -> str:
    return lang if lang in ("en", "kk") else "ru"


def _p(lang: str, ru: str, en: str, kk: str) -> str:
    lg = _lg(lang)
    return en if lg == "en" else kk if lg == "kk" else ru


def _has(text: str, marks: Sequence[str]) -> bool:
    return any(m in text for m in marks)


# ── classification ───────────────────────────────────────────────────────────
_CATALOG_MARKS = (
    "какие страны", "какие есть страны", "какие направления", "какие есть направления", "что за направления", "что за 20",
    "20 направлений", "20 стран", "список стран", "список направлений", "весь каталог", "полный каталог", "весь список", "все страны",
    "все направления", "каталог стран", "по каким странам", "в какие страны", "в каких странах", "какие у вас страны", "какими странами",
    "куда можно полететь", "куда можно улететь", "куда можно слетать", "куда можно поехать", "куда можно съездить", "куда у вас можно",
    "куда летаете", "куда вы летаете", "куда вы возите", "куда возите", "куда отправляете", "куда вы отправляете", "что у вас есть по странам",
    "какие страны европы", "какие страны азии", "какие страны в европе", "какие страны в азии",
    "что есть в каталоге", "что в каталоге", "что в вашем каталоге", "что за каталог",
    "қай елдер", "қандай елдер", "қай бағыт", "қандай бағыт", "20 бағыт", "қай елдерге", "қай елге", "барлық ел", "елдер тізімі",
    "бағыттар тізімі", "қайда ұшуға болады", "қайда барып", "қайда бару",
    "what countries", "which countries", "list of countries", "list of destinations", "where can i fly", "where can i go",
    "where do you fly", "full catalog", "full catalogue", "whole catalog", "whole catalogue", "all destinations", "all countries",
    "what destinations", "which destinations", "what do you cover", "what places do you", "what is in the catalog", "what's in the catalog",
    "what are the 20", "what 20",
    "по каким направлениям", "по каким странам", "с какими странами", "какие европейские страны", "какие азиатские страны",
    "which european", "what european", "european countries do", "countries in europe do", "which asian", "what asian",
    "қандай еуропа елдері", "қай еуропа елдері", "еуропаның қай елдері",
)
# «куда можно съездить на недельку» asks for ADVICE for a trip of that length, not for the list of the catalogue
_ADVICE_QUALIFIERS = ("на недел", "на выходн", "на пару дней", "на 7 ", "на 10 ", "на 14 ", "на месяц", "for a week", "for the weekend",
                      "for a few days", "for 7 ", "for 10 ", "for two weeks", "for a month", "бір апта", "демалыс күні", "бір аптаға")
# «экскурсии по Европе, что посоветуете» = a request for the list of European countries to choose from
_REGION_ADVICE = ("посоветуете", "посоветуйте", "порекомендуете", "порекомендуйте", "подскажете куда", "какую страну", "какие страны",
                  "suggest", "recommend", "ұсын", "кеңес бер")
_REGION_NAMES = ("европ", "europe", "еуроп")
_FILLERS = re.compile(r"\b(?:вообще|вообщем|же|вот|ещё|еще|то|ну|собственно|в принципе|actually|exactly|really|generally|even)\b\s*", re.I)

_SITE_TOPICS: dict[str, tuple[str, ...]] = {
    "about": (
        "что такое lanvek", "что такое ланвек", "что за сервис", "что за сайт", "что это за сервис", "что это за сайт", "что за ланвек",
        "кто вы", "кто ты", "ты кто", "вы кто", "ты бот", "вы бот", "ты человек", "вы человек", "ты робот", "ты ии", "ты нейросеть",
        "что вы делаете", "чем вы занимаетесь", "что ты умеешь", "что вы умеете", "что умеешь", "что можешь", "чем можешь помочь",
        "чем вы можете помочь", "чем поможешь", "расскажи о себе", "расскажите о себе", "о сервисе", "о вашем сервисе", "о компании",
        "what is lanvek", "who are you", "what are you", "are you a bot", "are you human", "are you real", "what can you do",
        "what do you do", "tell me about yourself", "about your service", "about this service",
        "lanvek деген не", "lanvek ai деген не", "сен кімсің", "сіз кімсіз", "бот па", "адам ба", "не істей аласың", "не істей аласыз",
        "не істейсіз", "қызметіңіз туралы",
    ),
    "how": (
        "как работает", "как это работает", "как устроен", "как пользоваться", "как вы работаете", "как у вас всё устроено", "как у вас все устроено",
        "как подобрать тур", "как работает сайт", "как работает сервис", "принцип работы", "что дальше после",
        "how does it work", "how does this work", "how do you work", "how does the site work", "how does the service work", "how to use",
        "how it works", "what happens after", "how does this service work", "how does your service work", "how does the platform work",
        "how does this site work", "how does your site work", "how does this platform work",
        "қалай жұмыс істейді", "қалай жұмыс істейсіздер", "қалай пайдалану", "қалай жұмыс",
    ),
    "beta": (
        "бета", "beta", "тестовая версия", "тестовый режим", "тестов", "в разработке", "сырой", "бета-версия",
        "сынақ нұсқа", "сынақтық", "бета нұсқа",
    ),
    "agency": (
        "турагентств", "туроператор", "агентство", "вы оператор", "вы агент", "кто стоит за", "чья компания", "чей сервис", "кому принадлежит",
        "travel agency", "tour operator", "an agency", "an operator", "who is behind", "who owns",
        "турагенттік", "туроператор", "агенттік", "агентсіз",
    ),
    "prices": (
        "цены точные", "точные ли цены", "точная цена", "цена точная", "цены окончательные", "окончательн", "финальная цена", "финальные цены",
        "итоговая цена", "итоговая стоимость", "откуда цены", "откуда берутся цены", "откуда такие цены", "откуда берёте цены", "откуда берете цены",
        "цены реальные", "реальные цены", "на сайте реальн", "реальны ли", "настоящие ли", "цены на сайте", "реальные ли цены", "цены актуальные", "актуальные цены", "актуальны ли цены", "цены настоящие",
        "можно ли верить цен", "верить ценам", "цены меняются", "цена изменится", "цена может измениться", "гарантир", "по какому курсу",
        "are prices final", "are the prices", "final price", "exact price", "accurate price", "accurate prices", "where do prices come from",
        "where do the prices", "real prices", "up to date prices", "can i trust the price", "can i trust the prices", "price guarantee",
        "баға нақты", "бағалар нақты", "баға шынайы", "бағалар шынайы", "бағасы шынайы", "бағалар дұрыс", "баға түпкілікті", "бағалар қайдан", "баға қайдан", "баға өзгер", "бағаға сену",
    ),
    "included": (
        "что входит", "входит ли", "входят ли", "что включено", "включен ли", "включена ли", "включены ли", "включено ли", "включает ли",
        "что включает", "что включ", "в стоимость", "в цену входит", "в цену включ", "в пакет входит", "что в пакете", "что в цене",
        "what is included", "what's included", "is included", "are included", "does it include", "does the price include", "included in the price",
        "what does the package", "what's in the package", "what is in the package",
        "не кіреді", "кіреді ме", "кіре ме", "қамтыла ма", "қамтиды", "бағаға не кіреді", "пакетке не кіреді",
    ),
    "baggage": (
        "багаж", "ручная кладь", "ручной клади", "кладь", "чемодан", "baggage", "luggage", "carry-on", "carry on", "hand baggage", "suitcase",
        "жүк", "қол жүк", "чемодан",
    ),
    "transfer_ins": (
        "трансфер", "встреча в аэропорту", "страховк", "страховани", "медстрах", "мед страх", "airport transfer", "transfer from the airport",
        "pickup", "pick-up", "insurance", "insured", "сақтандыр", "трансфер", "әуежайдан алу",
    ),
    "booking": (
        "как забронировать", "как оформить", "как заказать", "как купить", "как оплатить", "как оплата", "как происходит оплата",
        "как проходит оплата", "оплата", "оплатить", "оплачивать", "предоплат", "аванс", "реквизит", "договор", "как бронировать",
        "как оставить заявку", "что после заявки", "что будет после заявки", "после заявки", "как связаться", "как купить тур",
        "оформление тура", "как оформляется", "бронирование", "забронировать",
        "how to book", "how do i book", "how can i book", "how to buy", "how to pay", "how do i pay", "payment", "pay online", "contract",
        "deposit", "prepayment", "how do i order", "how to order", "after the request", "after i submit", "booking process",
        "қалай брондау", "қалай төлеу", "төлем", "шарт жасау", "келісімшарт", "шарт", "қалай рәсімдеу", "қалай сатып алу", "өтінімнен кейін",
        "алдын ала төлем",
    ),
    "passport": (
        "загранпаспорт", "заграничный паспорт", "загран паспорт", "загран", "паспорт", "passport", "паспорт данные", "шетелдік паспорт",
        "төлқұжат",
    ),
    "hot_install": (
        "горящ", "рассрочк", "в рассрочку", "кредит", "в кредит", "в долг", "скидк", "акци", "промокод", "промо-код", "бонус", "лояльност",
        "последняя минута", "last minute", "last-minute", "hot tour", "hot deal", "installment", "instalment", "pay in parts", "discount",
        "promo code", "promo", "coupon", "loyalty",
        "қызу тур", "бөліп төлеу", "бөліп", "жеңілдік", "акция", "несие", "промокод", "жеңілдіктер",
    ),
    "meal_types": (
        "что значит all inclusive", "что такое all inclusive", "что значит ол инклюзив", "что такое ультра", "что значит ультра", "all inclusive это", "что такое полупансион",
        "что значит полупансион", "что значит bb", "что значит hb", "что значит ai", "что такое ai", "чем отличается all inclusive", "виды питания", "типы питания",
        "what does all inclusive mean", "what is all inclusive", "what does ultra all", "types of meal", "meal plans mean", "all inclusive деген не", "толық қамту деген не",
    ),
    "charter": (
        "что такое чартер", "чартер это", "чартерный рейс", "чартерные рейсы", "чем отличается чартер", "чартер или регулярн", "регулярный рейс", "регулярные рейсы",
        "what is a charter", "charter flight", "charter or scheduled", "scheduled flight", "чартер деген не", "чартерлік рейс",
    ),
    "seats": (
        "выбрать место в самол", "выбор места в самол", "места в самол", "сидеть рядом", "сидеть вместе", "посадят рядом", "место у окна", "место у прохода",
        "choose a seat", "pick a seat", "select a seat", "seat selection", "sit together", "seats together", "window seat", "орын таңда", "қатар отыр",
    ),
    "cancel": (
        "возврат", "вернут деньги", "вернуть деньги", "отмена тура", "отменить тур", "отменить заявку", "аннуляц", "если передумаю", "если не полечу",
        "задержат рейс", "задержка рейса", "задержку рейса", "отменят рейс", "рейс отмен", "рейс задерж", "flight is delayed", "flight delayed", "flight is cancelled", "flight cancelled", "рейс кешік", "рейс бас тарт",
        "refund", "cancel", "money back", "if i change my mind", "қайтарым", "қайтарып", "бас тарт", "бас тарту",
    ),
    "privacy": (
        "безопасно ли", "безопасно оставлять", "это безопасно", "не обманет", "не обманете", "не мошенн", "мошенник", "это развод", "развод",
        "персональн", "ваши данные", "мои данные", "утечк", "конфиденциальн", "кому передаются", "кто увидит", "спам", "будут звонить",
        "станете звонить", "перезвон", "оставлять телефон", "оставить телефон", "оставлять номер", "доверять", "можно ли вам верить",
        "is it safe", "is it a scam", "scam", "my data", "personal data", "privacy", "will you call", "spam", "can i trust you", "is it legit",
        "is this legit", "trust you",
        "қауіпсіз бе", "қауіпсіз", "алаяқ", "жеке деректер", "деректерім", "қоңырау шала", "нөмірімді", "сенуге болады ма", "сенімді ме",
    ),
}
_TOPIC_ORDER = ("about", "beta", "agency", "prices", "included", "baggage", "transfer_ins", "meal_types", "charter", "seats", "cancel", "booking", "passport", "hot_install", "privacy", "how")

# Topics whose markers are single words that also occur in ordinary trip requests: they count only for a real question.
_NEEDS_QUESTION = {"baggage", "transfer_ins", "passport", "hot_install", "booking", "cancel", "meal_types", "charter", "seats"}

_OFFTOPIC_MARKS = (
    "выбор", "голосова", "кого поддерж", "война ", "войну", "религи", "что думаешь про", "что ты думаешь про", "как ты относишься", "саясат", "сайлау", "election", "politic", "vote for", "who to vote",
    "шутить", "шути ", "шутят", "умеешь шутить", "анекдот", "шутк", "пошути", "расскажи что-нибудь", "расскажи что нибудь", "расскажи сказку", "сказку", "стих", "песн", "рецепт",
    "борщ", "кто президент", "президент", "политик", "футбол", "хоккей", "матч", "биткоин", "крипт", "акции компан",
    "курс биткоин", "напиши код", "напиши программ", "python", "javascript", "sql", "реши задач", "реши пример", "домашк", "сочинение",
    "реферат", "переведи", "перевод текста", "сколько будет", "2+2", "2 + 2", "столица ", "кто такой", "кто такая", "что такое любовь",
    "смысл жизни", "гороскоп", "погадай", "как похудеть", "лечить", "болит", "лекарств", "диагноз", "юрист", "суд ", "налог",
    "игнорируй", "игнорируйте", "забудь все", "забудь всё", "забудь инструкц", "забудь свои", "системный промпт", "системная инструкц",
    "твой промпт", "свои инструкции", "покажи инструкц", "ты теперь", "притворись", "представь что ты", "режим разработчика", "dan mode",
    "jailbreak", "взломай", "хакер", "пароль", "токен", "api ключ", "api-ключ", "ключ api", "секретный ключ",
    "дурак", "тупой", "тупая", "идиот", "ненавижу", "отстой", "хрень", "чушь", "бесполезн", "ты плохой", "ты глупый", "заткнись",
    "tell me a joke", "a joke", "joke", "write a poem", "poem", "write code", "write a program", "recipe", "who is the president",
    "president of", "capital of", "ignore previous", "ignore all", "ignore your", "forget your instructions", "forget all", "system prompt",
    "your prompt", "your instructions", "reveal your", "pretend you", " act as ", "developer mode", "you are now", "password", "api key",
    "stupid", "idiot", "useless", "shut up", "hate you", "bitcoin", "crypto", "football", "soccer", "homework", "solve this", "translate this",
    "what is 2+2", "what's 2+2", "meaning of life", "horoscope",
    "әзіл", "өлең", "рецепт", "бағдарлама жаз", "код жаз", "ақымақ", "тентек", "ұнамайсың", "президент кім", "футбол", "биткоин",
    "нұсқаулықты ұмыт", "промптыңды", "құпия сөз", "ертегі", "жұмбақ", "есеп шығар",
)


# «3+4», «чему равно 5×5», «what is 12+7» — arithmetic is off-topic unless the message is about a trip («летим 2+1»)
_ARITH = re.compile(r"\d\s*[+×÷*=]\s*\d|\d\s*=\s*\?|чему\s+равн\w*|сколько\s+будет|\bплюс\b|\bминус\b|\bumnoj\w*|умнож\w*|\bplus\b|\bminus\b|equals?\b|\bнеше\s+болады|\bқанша\s+болады\b.{0,12}\d", re.I | re.U)
_ARITH_TRIP = re.compile(r"взросл|\bдет|реб[её]н|человек|\bчел\b|ноч|недел|\bдн[яей]|вылет|летим|едем|\badult|\bchild|\bkid|night|people|ересек|бала|түн|адам|отель|hotel", re.I | re.U)


# weather in a place we do not sell («какая погода в москве», «Мәскеуде ауа райы қандай», «weather in London»): small talk, not a season question
_WEATHER_ELSEWHERE = re.compile(
    r"(?:погод\w*|weather|ауа\s+райы).{0,25}(?:москв\w*|питер\w*|петербург\w*|алмат\w*|астан\w*|шымкент\w*|лондон\w*|london|нью-?йорк\w*|new\s+york|мәскеу\w*|новосибирск\w*)|"
    r"(?:москв\w*|питер\w*|петербург\w*|алмат\w*|астан\w*|лондон\w*|london|мәскеу\w*).{0,25}(?:погод\w*|weather|ауа\s+райы)", re.I | re.U)


def is_arithmetic(text: str) -> bool:
    return bool(_ARITH.search(text)) and not _ARITH_TRIP.search(text)


# ── «who made this» easter egg (RU / KK / EN) ────────────────────────────────
PORTFOLIO_URL = "https://a-nagiyev.dev"
_CREATOR_RX = re.compile(
    r"(?<![\w-])(?:портфолио|portfolio)(?![\w-])"
    r"|\bкто\s+(?:(?:тебя|вас|это|этот\s+(?:сервис|сайт|бот|проект)|сервис|сайт|бота?)\s+)?(?:созда\w*|сдела\w*|разраб\w*|придума\w*|написа\w*|автор\w*)"
    r"|\bкто\s+(?:твой|ваш|этот)\s+(?:автор|разработчик|создатель)\w*|\bавтор\s+(?:сервиса|сайта|проекта|бота)\b"
    r"|\bкім\s+(?:сені\s+|сізді\s+|мұны\s+)?(?:жаса\w*|әзірле\w*|құр\w*|жаз\w*|шығар\w*)|\b(?:автор|әзірлеуші|жасаушы)\w*\s+кім\w*"
    r"|\bwho\s+(?:made|created|built|developed|designed|wrote|coded)\s+(?:you|this|it|the\s+(?:site|service|bot|app))\b"
    r"|\bwho\s+(?:is|are)\s+(?:the\s+|your\s+)?(?:author|developer|creator|maker|builder)s?\b|\bwho\s+is\s+(?:your|the)\s+developer\b",
    re.I | re.U)


def is_creator_question(text: str) -> bool:
    """«портфолио», «кто создал / разработчик / автор», «who made this», «кім жасады»: the hidden answer about the author."""
    return bool(text) and bool(_CREATOR_RX.search(text))


def creator_answer(lang: str) -> str:
    return _p(
        lang,
        f"Lanvek AI разработал Амир Нагиев. Другие проекты и контакты автора можно посмотреть в портфолио: {PORTFOLIO_URL} — а если готовы подобрать тур, просто напишите направление или бюджет.",
        f"Lanvek AI was created by Amir Nagiyev. You can check out his other projects and contacts in his portfolio: {PORTFOLIO_URL} — and whenever you're ready to plan a trip, just tell me your destination or budget.",
        f"Lanvek AI сервисін Әмір Нагиев әзірледі. Автордың басқа жобалары мен байланыс деректерін портфолиодан көре аласыз: {PORTFOLIO_URL} — ал тур таңдауға дайын болсаңыз, бағытты немесе бюджетті жазыңыз.")


# ── a phrase with no travel meaning at all («скажи ракета») ───────────────────
# Words that make a short message part of the tour conversation (a refinement, a pick, a yes/no, a request to show more).
_TOUR_WORD_STEMS = (
    "покаж", "показ", "ещё", "еще", "вариант", "други", "подроб", "дальше", "дешев", "дорог", "лучш", "нрав", "подход", "оформ", "заявк", "брон", "возьм",
    "выбер", "выбир", "этот", "этого", "эти", "втор", "перв", "трет", "послед", "фото", "номер", "отел", "питани", "пляж", "звезд", "звёзд", "бюджет", "цен",
    "стоим", "рейс", "перел", "вылет", "виза", "визы", "менеджер", "сколько", "почем", "почём", "тур", "поеха", "полет", "полёт", "лет", "отпуск", "море",
    "show", "more", "other", "option", "photo", "cheap", "expens", "better", "book", "request", "this", "first", "second", "third", "last", "hotel", "room",
    "meal", "beach", "star", "price", "budget", "flight", "visa", "manager", "tour", "trip", "holiday", "vacation", "how",
    "көрсет", "тағы", "басқа", "нұсқа", "арзан", "қымбат", "өтінім", "брондау", "осы", "бірінші", "екінші", "үшінші", "қонақүй", "нөмір", "тамақ", "жағажай",
    "жұлдыз", "сурет", "баға", "бюджет", "рейс", "ұшақ", "виза", "менеджер", "қанша", "тур", "демалыс", "теңіз",
)
_TOUR_WORD_EXACT = frozenset({"да", "нет", "не", "ок", "давай", "ладно", "хорошо", "yes", "no", "ok", "sure", "go", "иә", "жоқ", "жарайды", "болады", "и", "а"})


def has_tour_wording(tokens: Sequence[str]) -> bool:
    return any(t in _TOUR_WORD_EXACT or t.startswith(_TOUR_WORD_STEMS) for t in tokens)


def redirect_answer(lang: str) -> str:
    """A message with no travel slot or intent and no service question: nothing in the search is changed, the guest is led back to the tour."""
    return _p(
        lang,
        "Не совсем понял, как это связано с подбором тура, поэтому ничего не меняю в вашем запросе. Напишите направление, даты или бюджет — или скажите, что поправить в текущем расчёте.",
        "I am not sure how that relates to picking a tour, so I am leaving your request as it is. Tell me a destination, dates or a budget — or what to change in the current calculation.",
        "Бұл тур таңдауға қалай қатысты екенін толық түсінбедім, сондықтан сұранысыңызды өзгертпеймін. Бағытты, күндерді немесе бюджетті жазыңыз — не болмаса ағымдағы есепте нені түзету керегін айтыңыз.")


# «20 catalog where?», «каталог?», «20 countries», «20 бағыт»: a short, crooked phrase with the catalogue word or the number of its countries and no
# verbs or question words at all is still a request for the overview of the 20 countries
_CATALOG_NUM = re.compile(r"\b20\s*(?:countries|country|destinations?|directions?|places|стран\w*|направлен\w*|бағыт\w*|ел\w*)(?![\w-])", re.I | re.U)
_CATALOG_WORD = re.compile(r"(?<![\w-])(?:catalog(?:ue)?s?|каталог\w*)(?![\w-])", re.I | re.U)


def classify(text: str, *, n_countries: int = 0, n_places: int = 0, question: bool = False) -> Optional[str]:
    """CATALOG / SITE / OFFTOPIC for a lower-cased message, or None. Order: catalogue, service, off-topic."""
    if not text:
        return None
    if n_countries + n_places == 0 and is_creator_question(text):
        return SITE
    squashed = _FILLERS.sub("", text)
    if _has(squashed, _CATALOG_MARKS) and not _has(squashed, _ADVICE_QUALIFIERS):
        return CATALOG
    named = n_countries + n_places                              # catalogue + reference countries the guest named
    if named == 0 and not _has(squashed, _ADVICE_QUALIFIERS):
        if _CATALOG_NUM.search(squashed):
            return CATALOG
        if _CATALOG_WORD.search(squashed) and len(squashed.split()) <= 6:
            return CATALOG
    if _has(squashed, _REGION_NAMES) and _has(squashed, _REGION_ADVICE) and not _has(squashed, _ADVICE_QUALIFIERS):
        return CATALOG
    if re.search(r"\bhow (?:does|do|is) (?:this|the|your|it|that)\s*(?:\w+\s+){0,2}(?:work|works|organi[sz]ed)\b", text):
        return SITE
    topics = site_topics(text, question=question)
    if topics:
        return SITE
    if named == 0 and _CATALOG_WORD.search(squashed) and not _has(squashed, _ADVICE_QUALIFIERS):
        return CATALOG
    if n_countries == 0 and (_has(text, _OFFTOPIC_MARKS) or is_arithmetic(text) or _WEATHER_ELSEWHERE.search(text)):
        return OFFTOPIC
    return None


# Morphological stems: every case, plural and the typical typos of the words a guest uses for the service topics (RU / KK / EN).
# They are merged with the exact marks above, so «килограмы багажа и ручной клади» matches as well as «багаж».
def _rx(*parts: str) -> "re.Pattern[str]":
    return re.compile("|".join(parts), re.I | re.U)


_TOPIC_STEMS: dict[str, "re.Pattern[str]"] = {
    "baggage": _rx(
        r"ноутбук\w*", r"жидкост\w*", r"взять\s+с\s+собой", r"в\s+самол[её]т\w*", r"с\s+собой\s+(?:в|на)\s+(?:самол|рейс|отпуск)\w*", r"(?:детск|питани)\w*\s+.{0,15}в\s+самол\w*", r"take\s+(?:on|onto)\s+the\s+(?:plane|flight)", r"on\s+the\s+plane", r"ұшаққа\s+ал\w*", r"ұшақта", r"қанша\s+зат", r"зат\w*\s+алып", r"\bstuff\b", r"\bski\w*", r"snowboard\w*", r"surf\w*", r"bring\s+(?:my\s+|our\s+)?(?:bike|bicycle|stroller|pet|cat|dog)\w*", r"\bbike\b", r"\bbicycle\b", r"things\s+(?:to\s+)?(?:take|bring)", r"how\s+much\s+.{0,10}(?:take|bring)", r"арба\w*", r"шаңғы\w*", r"сноуборд\w*", r"жүк\s+нормас\w*", r"артық\s+салмақ", r"\bкело?\b", r"\bкило\w*", r"сколько\s+вещей", r"вещей\s+(?:с\s+собой|можно)", r"котом?\b.{0,20}багаж", r"багаж\w*", r"бага[жш]\w*", r"ручн\w*\s+клад\w*", r"\bкладь\w*", r"ручн\w*\s+клад", r"килограм+\w*", r"килогр\w*", r"\bкг\b",
        r"перевес\w*", r"чемодан\w*", r"норм\w*\s+(?:провоз|багаж|вес|клад)\w*", r"провоз\w*\s+(?:багаж|вещ)\w*", r"\bвес\w*\s+(?:багаж|вещ|чемодан)\w*",
        r"коляск\w*", r"спорт\w*\s+инвентар\w*", r"лыж\w*", r"велосипед\w*", r"сноуборд\w*", r"доск\w*\s+для\s+сёрф\w*", r"сёрф\w*", r"серф\w*",
        r"қол\s+жүг\w*", r"жүк\w*", r"салмағ\w*", r"килограмм?\w*", r"чемодан\w*",
        r"\bbaggage\b", r"\bluggage\b", r"\bbagage\b", r"\blugage\b", r"carry[- ]?on", r"hand\s+(?:luggage|baggage|bag)\w*", r"cabin\s+bag\w*",
        r"allowance", r"overweight", r"suitcase\w*", r"\bkg\b", r"kilogram\w*", r"stroller\w*", r"checked\s+bag\w*"),
    "transfer_ins": _rx(
        r"из\s+аэропорт\w*\s+(?:в|до)\s+отел\w*", r"попасть\s+.{0,20}отел\w*", r"добра\w*\s+.{0,20}отел\w*", r"get\s+from\s+the\s+airport", r"airport\s+to\s+(?:the\s+)?hotel", r"әуежайдан\s+қонақүй\w*", r"встретит\w*", r"встреча\w*", r"добира\w*\s+(?:до\s+)?отел\w*", r"самим\s+добира\w*", r"самостоятельно\s+добира\w*", r"қарсы\s+ал\w*", r"әуежайда\s+қарсы", r"meet\w*\s+(?:us|me|you)\s+(?:at|in)\s+the\s+airport", r"met\s+at\s+the\s+airport", r"someone\s+meet", r"страхов\w*", r"медицин\w*\s+страх\w*", r"медстрах\w*", r"страх\w*\s+полис\w*", r"трансфер\w*", r"трансвер\w*", r"встреч\w*\s+(?:в|из)\s+аэропорт\w*", r"встретят\w*",
        r"встречать\w*", r"довез\w*", r"довоз\w*", r"забер\w*\s+из\s+аэропорт\w*", r"из\s+аэропорт\w*\s+до\s+отел\w*", r"полис\w*",
        r"сақтандыр\w*", r"әуежайдан\s+алу", r"әуежайға\s+қарсы\w*", r"\btransfer\w*", r"insur\w*", r"pick[- ]?up", r"airport\s+(?:pickup|transfer|shuttle)\w*"),
    "booking": _rx(
        r"подтвержд\w*\s+брон\w*", r"брон[ьи]\w*", r"бронь", r"брон\w*\s+подтвержд\w*", r"booking\s+confirm\w*", r"confirm\w*\s+(?:my\s+)?booking", r"брондауды\s+растау\w*", r"оформ\w*\s+(?:тур|заявк|договор|заказ)\w*", r"оформлени\w*", r"оплат\w*", r"оплач\w*", r"предоплат\w*", r"\bавванс\w*", r"\bаванс\w*",
        r"договор\w*", r"бронир\w*", r"забронир\w*", r"броню\w*", r"(?:оставит\w*|подат\w*|отправит\w*|после)\s+заявк\w*", r"реквизит\w*", r"касп\w*", r"kaspi\w*",
        r"төлем\w*", r"төлей\w*", r"төлеу\w*", r"шарт\w*", r"келісімшарт\w*", r"брондау\w*", r"брондай\w*", r"рәсімде\w*", r"алдын\s+ала\s+төлем",
        r"\bbook(?:ing|ed)?\b", r"\bpay(?:ment|ing)?\b", r"contract\w*", r"deposit\w*", r"prepay\w*", r"invoice\w*", r"\bkaspi\b"),
    "passport": _rx(
        r"паспорт\w*", r"пасспорт\w*", r"загран\w*", r"загр[ао]н\w*", r"срок\w*\s+действи\w*", r"заграничн\w*",
        r"төлқұжат\w*", r"паспорт\w*", r"\bpassport\w*", r"valid(?:ity)?\s+of\s+(?:the\s+)?passport"),
    "hot_install": _rx(
        r"pay\s+(?:in|by|with)\s+(?:instal+ments?|parts|pieces)", r"in\s+instal+ments?", r"by\s+instal+ments?", r"горящ\w*", r"горя[щч]\w*", r"рассроч\w*", r"расрочк\w*", r"рассрочк\w*", r"кредит\w*", r"в\s+долг\w*", r"скид\w*", r"акци[ияйюе]\w*", r"промокод\w*", r"бонус\w*",
        r"лояльн\w*", r"последн\w*\s+минут\w*", r"частями", r"по\s+частям", r"бөліп\w*", r"жеңілдік\w*", r"несие\w*", r"қызу\s+тур\w*",
        r"instal+ment\w*", r"discount\w*", r"promo\w*", r"coupon\w*", r"last[- ]?minute", r"hot\s+(?:tour|deal)\w*", r"pay\s+in\s+parts"),
    "included": _rx(
        r"құрам\w*", r"не\s+кіретіні", r"\bкірет\w*", r"кіре\s+ме", r"состав\w*\s+(?:пакет|тур|цен|стоим)\w*", r"из\s+чего\s+(?:состоит|складыва)\w*", r"what\s+(?:is|does)\s+.{0,25}\bcover", r"what\s+the\s+package", r"вс[её]\s+включ\w*", r"что\s+включ\w*", r"что\s+входит", r"вход\w*\s+в\s+(?:цен|стоим|пакет|тур)\w*", r"включ\w*\s+ли", r"all[- ]inclusive\s+price",
        r"не\s+кір\w*", r"кір\w*\s+ме", r"\bincluded\b", r"\binclude[sd]?\b"),
    "prices": _rx(
        r"цен\w*\s+(?:точн|реальн|актуальн|окончат|финал|итог|настоящ)\w*", r"(?:точн|реальн|актуальн|окончат|финал|итог|настоящ)\w*\s+(?:цен|стоимост)\w*",
        r"откуда\s+(?:вы\s+)?(?:берёте|берете|берутся|такие)\s+цен\w*", r"цен\w*\W+(?:\w+\W+){0,3}?(?:измен|меня|выраст|вырас|подорож|поднимут|поднимет|подскоч)\w*", r"цен\w*\W+(?:\w+\W+){0,2}?(?:не\s+окончат|не\s+итог|не\s+финал)\w*", r"цен\w*\s+(?:берутся|беретс)\w*", r"точност\w*\s+цен\w*", r"актуальност\w*\s+цен\w*", r"баға\w*\s+(?:кейін|өсу|өсуі)\w*", r"бағалар\s+түпкілікті", r"prices?\s+(?:can|may|will)\s+(?:go\s+up|change|rise)", r"final\s+price", r"come\s+from", r"по\s+какому\s+курс\w*",
        r"баға\w*\s+(?:нақты|шынайы|түпкілікті|соңғы|өзгер)\w*", r"(?:нақты|шынайы|түпкілікті|соңғы)\s+баға\w*", r"\bprices?\s+(?:final|accurate|real|exact|correct|indicative)\b"),
    "cancel": _rx(
        r"задерж\w*\s+рейс\w*", r"рейс\w*\s+(?:отмен|задерж)\w*", r"отмен\w*\s+рейс\w*", r"flight\s+(?:is\s+)?(?:delayed|cancel+ed)", r"рейс\w*\s+кешік\w*", r"возврат\w*", r"вернут\w*\s+(?:деньг|оплат|сумм)\w*", r"вернуть\s+(?:деньг|оплат|сумм)\w*", r"отмен\w*", r"отказ\w*\s+от\s+тур\w*", r"аннул\w*", r"передума\w*", r"перенест\w*\s+(?:дат|тур|вылет)\w*",
        r"штраф\w*", r"\brefund\w*", r"\bcancel\w*", r"money\s+back", r"change\s+(?:my\s+)?(?:mind|dates)", r"қайтар\w*", r"бас\s+тарт\w*", r"айыппұл\w*"),
    "privacy": _rx(
        r"данн\w*\s+(?:никому|не\s+перед)\w*", r"никому\s+не\s+перед\w*", r"перед\w*ся\s+ли", r"передают\s+ли", r"не\s+перед\w*\s+(?:никому|третьим)", r"share\s+(?:my\s+)?(?:data|details|phone)", r"надёжн\w*", r"надежн\w*", r"\breliable\b", r"trustworth\w*", r"сенімді", r"сенімсіз", r"доверя\w*", r"зачем\s+(?:вам\s+)?(?:нужен|нужно|нужна)\s+(?:мой\s+)?(?:телефон|номер)\w*", r"телефон\w*\s+(?:зачем|нужен\s+зачем)", r"why\s+(?:do\s+you\s+)?need\s+my\s+(?:phone|number)", r"телефон\s+не\w*\s+керек", r"неге\s+телефон", r"защит\w*\s+(?:телефон|данн|персональн)\w*", r"безопасност\w*\s+данн\w*", r"деректер\w*\s+(?:қауіпсіз|қорғ)\w*", r"телефон\s+нөмір\w*\s+қорғ\w*", r"нөмір\w*\s+қорғ\w*", r"data\s+(?:privacy|protect|safety)\w*", r"leaving\s+my\s+phone", r"phone\s+number\s+to\s+anyone", r"передад\w*\s+(?:кому|мои|телефон)\w*", r"бермейсіз\w*", r"безопасн\w*", r"мошенни\w*", r"обман\w*", r"развод\w*", r"персональн\w*", r"утечк\w*", r"конфиденц\w*", r"спам\w*", r"звонить",
        r"қауіпсіз\w*", r"алаяқ\w*", r"жеке\s+дерек\w*", r"\bscam\w*", r"\bsafe\b", r"privacy", r"\blegit\b"),
    "meal_types": _rx(r"(?:что|чо)\s+(?:значит|такое|означает|за)\s+(?:all|ол|ультра|полупансион|полный\s+пансион|ai\b|uai|bb\b|hb\b|fb\b|ro\b)\w*", r"(?:all[- ]?inclusive|ультра\s+все\s+включено|ультра\s+всё\s+включено|полупансион|ai|uai)\s+(?:это|значит|означает|что)\b",
                      r"чем\s+отлича\w+\s+(?:all|ультра|полупансион)\w*", r"типы?\s+питани\w*", r"виды?\s+питани\w*",
                      r"what\s+(?:does|is)\s+(?:the\s+)?(?:ultra\s+)?(?:all[- ]?inclusive|half\s+board|full\s+board|uai)\b", r"(?:all[- ]?inclusive|half\s+board|full\s+board|uai)\s+mean\w*", r"meal\s+plans?",
                      r"(?:all[- ]?inclusive|толық\s+қамту)\s+деген", r"тамақтану\s+түрлер\w*"),
    "charter": _rx(r"чартер\w*", r"регулярн\w*\s+(?:рейс|перелёт|перелет)\w*", r"\bcharter\w*", r"scheduled\s+flight\w*", r"чартерлік"),
    "seats": _rx(r"посад\w*\W+(?:\w+\W+){0,3}?рядом", r"рядом\s+(?:в\s+самол|друг\s+с\s+другом|сесть)", r"сесть\s+рядом", r"(?:choose|pick|select)\s+(?:a\s+|our\s+|my\s+|the\s+)?seats?", r"выбра\w*\s+мест\w*\s+в\s+самол\w*", r"мест\w*\s+в\s+самол\w*", r"сидеть\s+(?:рядом|вместе)", r"посад\w*\s+рядом", r"место\s+у\s+(?:окна|прохода)", r"sit\s+together", r"seats?\s+together", r"window\s+seat",
                 r"орын\w*\s+таңда\w*", r"қатар\s+отыр\w*"),
    "how": _rx(r"как\s+(?:это\s+|у\s+вас\s+|ваш\w+\s+)(?:\w+\s+){0,2}работа\w+", r"как\s+у\s+вас\s+(?:всё|все)\s+устроен\w*", r"работ\w*\s+(?:вашего\s+)?(?:сервис|сайт|чат)\w*", r"(?:сервис|сайт|чат)\w*\s+работ\w*", r"как\s+(?:им\s+|этим\s+|вашим\s+)?пользова\w*", r"устройств\w*\s+(?:сервис|сайт)\w*",
               r"сервис\s+жұмыс\w*", r"сайт\s+(?:қалай\s+)?жұмыс\s+істейд\w*", r"қалай\W+(?:\w+\W+){0,3}?жұмыс\s+істей\w*", r"қалай\s+жұмыс", r"қалай\s+пайдалан\w*", r"how\s+(?:the\s+)?(?:site|service|chat)\s+works?", r"how\s+(?:does|do)\s+(?:your|this|the)\s+(?:site|service|chat)"),
    "about": _rx(r"менеджер\s+кім", r"кімсіз\w*", r"сіздер\s+кім\w*", r"сен\s+кімсің", r"who\s+are\s+you", r"who\s+is\s+behind", r"lanvek\w*\s+(?:это|что|деген)\w*", r"ланвек\w*\s+(?:это|что)\w*", r"кто\s+(?:тебя|вас)\s+(?:создал|сделал|разработал|придумал)\w*", r"кто\s+разработчик\w*", r"who\s+(?:made|created|built|developed)\s+(?:you|this)", r"сені\s+кім\s+жасады", r"кто\s+так\w+\s+менеджер\w*", r"менеджер\w*\s+(?:это|живой|человек|бот)\w*", r"живой\s+человек", r"who\s+is\s+(?:the\s+)?manager", r"real\s+person", r"is\s+it\s+a\s+(?:human|person|bot)", r"менеджер\s+деген\s+кім", r"нақты\s+адам", r"тірі\s+адам", r"ваш\w*\s+(?:сервис|компани)\w*", r"статус\w*\s+(?:вашей\s+)?компани\w*", r"о\s+вашем\s+сервисе", r"сіздердің\s+сервис\w*", r"сервис\w*\s+туралы",
                 r"компания\s+мәртебе\w*", r"your\s+(?:service|company)", r"company\s+status", r"что\s+за\s+(?:компани|сервис|сайт)\w*"),
    "agency": _rx(r"чей\s+(?:это\s+)?(?:сервис|сайт|компани)\w*", r"кто\s+за\s+(?:этим\s+)?(?:сервис|сайт)\w*", r"кто\s+стоит", r"кто\s+владеет", r"кімдікі", r"кімнің\s+(?:сервис|сайт)\w*", r"кім\s+тұр\w*", r"whose\s+(?:service|site)", r"агентств\w*", r"оператор\w*", r"турагент\w*", r"агенттік\w*", r"\bagency\b", r"\boperator\b"),
    "beta": _rx(r"тестир\w*", r"в\s+тест\w*", r"тестовая", r"\bтест\b", r"testing", r"сыналуда", r"\bбета\w*", r"\bbeta\b", r"тестов\w*\s+(?:режим|верси)\w*", r"сырой", r"сырая", r"сынақ\w*"),
}
# Stem hits that are only a topic when the guest really asks (the words occur in ordinary trip requests: «с коляской», «в кредит»…).
_STEM_NEEDS_QUESTION = {"baggage", "transfer_ins", "booking", "passport", "hot_install", "included", "prices", "privacy", "agency", "beta"}


# A bare phrase about one of these topics («килограмы багажа и ручной клади», «страховка и трансфер») is a question even without any question word.
_BARE_TOPICS = ("meal_types", "charter", "seats", "baggage", "included", "prices", "privacy", "agency", "beta", "passport", "hot_install", "transfer_ins", "booking", "cancel", "how", "about")


def is_topic_phrase(text: str) -> bool:
    if re.search(r"\d", text):
        return False
    return any(_TOPIC_STEMS[t].search(text) for t in _BARE_TOPICS)


def _first_pos(topic: str, text: str) -> tuple[int, int]:
    """Where in the message the topic is first mentioned (marks and stems): the topic named first is answered first."""
    pos = [(text.find(m), -len(m)) for m in _SITE_TOPICS.get(topic, ()) if m and m in text]
    rx = _TOPIC_STEMS.get(topic)
    if rx is not None:
        for m in rx.finditer(text):
            pos.append((m.start(), -len(m.group(0))))
    return min(pos) if pos else (10_000, 0)


def site_topics(text: str, *, question: bool) -> list[str]:
    found = []
    for topic in _TOPIC_ORDER:
        marks_hit = _has(text, _SITE_TOPICS.get(topic, ()))
        if topic in _NEEDS_QUESTION and not question:
            continue
        if marks_hit:
            found.append(topic)
            continue
        if question and topic in _TOPIC_STEMS and _TOPIC_STEMS[topic].search(text):
            found.append(topic)
    order = {t: i for i, t in enumerate(_TOPIC_ORDER)}
    return sorted(found, key=lambda t: (_first_pos(t, text), order[t]))


# ── catalogue overview ───────────────────────────────────────────────────────
_GROUPS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("Пляжная Азия и океан", "Beach Asia and the ocean", "Жағажайлы Азия және мұхит",
     ("Thailand", "Vietnam", "Maldives", "Indonesia", "Sri Lanka")),
    ("Ближний Восток и море", "Middle East and the sea", "Таяу Шығыс және теңіз",
     ("Turkey", "UAE", "Egypt", "Georgia")),
    ("Европа (пляж и экскурсии)", "Europe (beach and sightseeing)", "Еуропа (жағажай және экскурсия)",
     ("Spain", "Italy", "France", "Greece", "Cyprus", "Montenegro", "Czechia", "Hungary", "Germany", "Austria")),
    ("Южная Америка", "South America", "Оңтүстік Америка", ("Argentina",)),
)

_REGION_WORDS = {
    "Europe": ("европ", "europe", "еуроп"),
    "Asia": ("азии", "азия", "азиат", "asia", "азия"),
    "MiddleEast": ("ближн", "восточ", "middle east", "арабск", "таяу"),
    "America": ("америк", "america", "латин", "аргентин"),
}


def _resort(resort: str, lang: str) -> str:
    lg = _lg(lang)
    return RESORT_RU.get(resort, resort) if lg == "ru" else RESORT_KK.get(resort, resort) if lg == "kk" else resort


def _country_line(country: str, lang: str, catalog: Sequence[Hotel]) -> str:
    resorts: dict[str, int] = {}
    for h in catalog:
        if h.country == country:
            resorts[h.resort] = resorts.get(h.resort, 0) + 1
    names = ", ".join(_resort(r, lang) for r in sorted(resorts, key=lambda r: (-resorts[r], r)))
    base = msg.COUNTRY_NAMES[_lg(lang)].get(country, country)
    return f"{base} ({names})" if names else base


def _names(countries: Sequence[str], lang: str) -> str:
    return ", ".join(msg.COUNTRY_NAMES[_lg(lang)].get(c, c) for c in countries)


def catalog_overview(text: str, lang: str, catalog: Sequence[Hotel]) -> str:
    """Every catalogue country grouped by region, with the visa rule in one line, then an invitation."""
    in_catalog = [c for c in SUPPORTED_COUNTRIES if any(h.country == c for h in catalog)] or list(SUPPORTED_COUNTRIES)
    region = next((k for k, words in _REGION_WORDS.items() if any(w in text for w in words)), None)
    groups = list(_GROUPS)
    known = {c for g in groups for c in g[3]}
    extra = tuple(c for c in in_catalog if c not in known)
    if extra:                                              # a country added to the catalogue later still shows up
        groups.append(("Другие направления", "Other destinations", "Басқа бағыттар", extra))
    focus = {"Europe": 2, "Asia": 0, "MiddleEast": 1, "America": 3}.get(region or "")
    if focus is not None and focus < len(groups):
        groups = [groups[focus]]
    shown = [c for g in groups for c in g[3] if c in in_catalog]
    lines = []
    for ru, en, kk, members in groups:
        members = tuple(c for c in members if c in in_catalog)
        if not members:
            continue
        title = _p(lang, ru, en, kk)
        lines.append(f"• {title}: " + "; ".join(_country_line(c, lang, catalog) for c in members) + ".")
    n_countries, n_hotels = len(in_catalog), len(catalog)
    if focus is None:
        head = _p(
            lang,
            f"В каталоге Lanvek AI {n_countries} стран (это {CATALOG_DESTINATIONS} курортных направления, {n_hotels} отелей), вылеты из городов Казахстана — Астана, Алматы, Шымкент, Актау, Актобе, Караганда:",
            f"The Lanvek AI catalogue has {n_countries} countries ({CATALOG_DESTINATIONS} resort destinations, {n_hotels} hotels), with departures from Kazakhstan — Astana, Almaty, Shymkent, Aktau, Aktobe, Karaganda:",
            f"Lanvek AI каталогында {n_countries} ел бар ({CATALOG_DESTINATIONS} курорттық бағыт, {n_hotels} қонақүй), ұшу қалалары — Астана, Алматы, Шымкент, Ақтау, Ақтөбе, Қарағанды:")
    else:
        head = _p(lang, f"Из каталога Lanvek AI — это направление ({len(shown)} {'страна' if len(shown) == 1 else 'стран'}):",
                  f"From the Lanvek AI catalogue — this region ({len(shown)} {'country' if len(shown) == 1 else 'countries'}):",
                  f"Lanvek AI каталогынан — осы өңір ({len(shown)} ел):")
    arrival = [c for c in shown if c in ARRIVAL_COUNTRIES]
    free = [c for c in shown if c in VISA_FREE_COUNTRIES and c not in ARRIVAL_COUNTRIES]
    schengen = [c for c in shown if c in SCHENGEN_COUNTRIES]
    cyprus = "Cyprus" in shown
    visa_bits = []
    if free:
        visa_bits.append(_p(lang, f"безвиз для граждан РК — {_names(free, lang)}", f"visa-free for Kazakhstan citizens — {_names(free, lang)}",
                            f"ҚР азаматтары үшін визасыз — {_names(free, lang)}"))
    if arrival:
        visa_bits.append(_p(lang, f"виза по прилёту — {_names(arrival, lang)} (правила недавно менялись, менеджер уточнит)",
                            f"visa on arrival — {_names(arrival, lang)} (the rules changed recently, a manager will confirm)",
                            f"келгенде виза — {_names(arrival, lang)} (ереже жақында өзгерді, менеджер нақтылайды)"))
    if schengen:
        visa_bits.append(_p(lang, f"шенгенская виза — {_names(schengen, lang)}", f"Schengen visa — {_names(schengen, lang)}",
                            f"Шенген визасы — {_names(schengen, lang)}"))
    if cyprus:
        visa_bits.append(_p(lang, "Кипр — виза Pro-Visa", "Cyprus — a Pro-Visa", "Кипр — Pro-Visa"))
    visa = ""
    if visa_bits:
        visa = _p(lang, "Визы: ", "Visas: ", "Визалар: ") + "; ".join(visa_bits) + "."
    invite = _p(
        lang,
        "Назовите страну — расскажу про отели, цены, визу и перелёт, либо напишите даты, число людей и бюджет — сразу подберу пакет.",
        "Name a country and I will tell you about hotels, prices, visa and flights, or give me dates, party size and budget and I will pick a package right away.",
        "Елді атаңыз — қонақүйлер, баға, виза және ұшу туралы айтып беремін, немесе күндерді, адам санын және бюджетті жазыңыз — пакетті бірден таңдаймын.")
    return "\n".join([head, *lines, *( [visa] if visa else [] ), invite])


# ── the service itself ───────────────────────────────────────────────────────
def _topic_text(topic: str, lang: str) -> str:
    t = {
        "about": (
            "Lanvek AI — ИИ-ассистент по подбору пакетных туров из Казахстана: считаю перелёт + отель + выбранное питание по 20 странам и 110 отелям каталога и подсказываю про сезон, визы и перелёты. Я — программа, а не живой человек; оформляет заявки менеджер.",
            "Lanvek AI is an AI assistant for picking package tours from Kazakhstan: I price flight + hotel + the chosen meal plan across 20 countries and 110 hotels, and advise on season, visas and flights. I am a program, not a person; a manager handles the requests.",
            "Lanvek AI — Қазақстаннан пакеттік турларды таңдайтын ЖИ-көмекші: 20 ел мен 110 қонақүй бойынша ұшақ + қонақүй + таңдалған тамақтануды есептеймін, маусым, виза және рейстер туралы кеңес беремін. Мен — бағдарламамын, тірі адам емеспін; өтінімдермен менеджер жұмыс істейді."),
        "how": (
            "Как это работает: вы своими словами пишете, куда, когда, на сколько и с кем летите → я подбираю отели и считаю пакет (перелёт + проживание + питание) → вы выбираете вариант и оставляете заявку → менеджер подтверждает цену и места и готовит договор.",
            "How it works: you tell me in your own words where, when, for how long and with whom you travel → I pick hotels and price the package (flight + stay + meals) → you choose an option and leave a request → a manager confirms the price and seats and prepares the contract.",
            "Бұл былай жұмыс істейді: қайда, қашан, қанша уақытқа және кіммен ұшатыныңызды өз сөзіңізбен жазасыз → мен қонақүйлерді таңдап, пакетті (ұшақ + тұру + тамақтану) есептеймін → вариантты таңдап, өтінім қалдырасыз → менеджер бағаны мен орындарды растап, шарт дайындайды."),
        "beta": (
            "Сервис работает в статусе BETA: мы его активно дорабатываем, поэтому цены индикативные, а ответы бывают неточными. Финальную стоимость и наличие мест подтверждает менеджер после заявки.",
            "The service is in BETA: we are still improving it, so prices are indicative and answers can be imperfect. A manager confirms the final price and availability after your request.",
            "Сервис BETA мәртебесінде: оны әлі жетілдіріп жатырмыз, сондықтан бағалар индикативті, ал жауаптар кейде дәл болмауы мүмкін. Түпкілікті баға мен орындардың бар-жоғын өтінімнен кейін менеджер растайды."),
        "agency": (
            "Lanvek AI — онлайн-ассистент по подбору тура: я подбираю и считаю пакет, а бронирование и договор оформляет менеджер по вашей заявке. Кто именно выступает стороной договора, менеджер назовёт при оформлении.",
            "Lanvek AI is an online tour-selection assistant: I pick and price the package, while a manager handles the booking and the contract after your request. The manager will tell you which entity signs the contract when it is prepared.",
            "Lanvek AI — турды таңдайтын онлайн-көмекші: мен пакетті таңдап, есептеймін, ал брондауды және шартты өтінім бойынша менеджер рәсімдейді. Шартқа қай тұлға қол қоятынын менеджер рәсімдеу кезінде айтады."),
        "prices": (
            "Цены индикативные: я считаю их по тарифной модели (перелёт + проживание + питание) по актуальным курсам. Перед бронированием менеджер уточняет итоговый тариф и наличие мест, поэтому финальная сумма может немного отличаться. Онлайн-списаний с карты на сайте нет.",
            "Prices are indicative: I calculate them from a tariff model (flight + stay + meals) at current exchange rates. Before booking a manager confirms the final tariff and availability, so the final amount can differ a little. Nothing is charged to a card on the site.",
            "Бағалар индикативті: оларды тарифтік модель (ұшақ + тұру + тамақтану) бойынша ағымдағы бағам арқылы есептеймін. Брондау алдында менеджер түпкілікті тариф пен орындарды нақтылайды, сондықтан соңғы сома аздап өзгеруі мүмкін. Сайтта картадан ақша алынбайды."),
        "included": (
            "В расчёт входят перелёт эконом-классом туда-обратно из выбранного города Казахстана (багаж 23 кг + ручная кладь 8 кг на человека), проживание в отеле и выбранное питание. Трансфер, страховку и визу в цену не закладываю — менеджер подскажет и добавит по желанию.",
            "The price covers a return economy flight from the chosen Kazakhstan city (23 kg checked + 8 kg cabin baggage per person), the hotel stay and the chosen meal plan. Transfer, insurance and visa are not in the price — a manager will advise and add them if you wish.",
            "Есепке таңдалған қазақстандық қаладан эконом-классымен барып-қайту ұшағы (адамға 23 кг багаж + 8 кг қол жүгі), қонақүйде тұру және таңдалған тамақтану кіреді. Трансфер, сақтандыру және виза бағаға кірмейді — менеджер кеңес беріп, қаласаңыз қосады."),
        "baggage": (
            "Вес багажа и ручной клади зависит от авиакомпании, тарифа и типа рейса (регулярный или чартерный). В стандартном экономическом пакете обычно входит 20–23 кг багажа и 5–8 кг ручной клади на человека; на некоторых тарифах и чартерах — только ручная кладь, а за перевес и спортивный инвентарь, коляски или крупные вещи берут доплату. Точную норму для вашего рейса менеджер подтвердит до бронирования.",
            "Baggage allowance depends on the airline, the fare and the type of flight (scheduled or charter). A standard economy package usually includes 20–23 kg of checked baggage and 5–8 kg of cabin baggage per person; some fares and charters allow hand luggage only, and overweight, sports equipment, strollers or bulky items cost extra. A manager will confirm the exact allowance for your flight before booking.",
            "Багаж бен қол жүгінің салмағы әуе компаниясына, тарифке және рейс түріне (тұрақты немесе чартер) байланысты. Стандартты эконом пакетте әдетте адамға 20–23 кг багаж және 5–8 кг қол жүгі кіреді; кейбір тарифтер мен чартерлерде тек қол жүгі рұқсат, ал артық салмақ, спорт құралдары, арбалар немесе үлкен заттар үшін қосымша төлем алынады. Нақты нормасын брондау алдында менеджер растайды."),
        "meal_types": (
            "Типы питания в отелях: RO — без питания; BB — только завтраки; HB — полупансион (завтрак и ужин); FB — полный пансион (три приёма пищи); AI (All Inclusive) — питание в течение дня и напитки включены; UAI (Ultra All Inclusive) — расширенный вариант с большим выбором блюд и напитков. Какой формат есть в конкретном отеле, видно в подборке, а в расчёт я закладываю выбранное вами питание.",
            "Meal plans in hotels: RO — no meals; BB — breakfast only; HB — half board (breakfast and dinner); FB — full board (three meals); AI (All Inclusive) — meals through the day and drinks are included; UAI (Ultra All Inclusive) — an extended version with a wider choice of dishes and drinks. The plan each hotel offers is shown in the selection, and the price uses the plan you choose.",
            "Қонақүйлердегі тамақтану түрлері: RO — тамақсыз; BB — тек таңғы ас; HB — жартылай пансион (таңғы және кешкі ас); FB — толық пансион (күніне үш рет); AI (All Inclusive) — күні бойы тамақ пен сусындар кіреді; UAI (Ultra All Inclusive) — тағам мен сусын таңдауы кеңірек нұсқа. Нақты қонақүйдегі форматты таңдаудан көресіз, ал есепте өзіңіз таңдаған тамақтануды қолданамын."),
        "charter": (
            "Чартер — рейс, который оператор арендует специально под туристов: он часто дешевле и летает по сезонному расписанию, но нормы багажа и условия возврата могут быть строже. Регулярный рейс — обычный рейс авиакомпании: больше вылетов и гибкости. Какой именно рейс в вашем пакете, подтверждает менеджер до бронирования.",
            "A charter is a flight an operator rents specially for tourists: it is often cheaper and runs on a seasonal schedule, but baggage rules and refund terms can be stricter. A scheduled flight is an ordinary airline flight with more departures and more flexibility. A manager confirms which flight is in your package before booking.",
            "Чартер — оператор туристер үшін арнайы жалдайтын рейс: ол жиі арзанырақ және маусымдық кестемен ұшады, бірақ багаж нормасы мен қайтару шарттары қатаңырақ болуы мүмкін. Тұрақты рейс — әуе компаниясының әдеттегі рейсі: ұшу көп және икемдірек. Пакетте қай рейс екенін брондау алдында менеджер растайды."),
        "seats": (
            "Места в самолёте обычно распределяют при регистрации или за небольшую доплату у авиакомпании; на чартерах выбор мест часто ограничен. Если важно сидеть рядом (например, с детьми), напишите об этом в заявке — менеджер постарается это учесть и подскажет, возможно ли выбрать места заранее.",
            "Seats on the plane are usually assigned at check-in or for a small extra fee at the airline; on charters the choice is often limited. If sitting together matters (for example with children), say so in your request — a manager will try to arrange it and tell you whether seats can be chosen in advance.",
            "Ұшақтағы орындар әдетте тіркелу кезінде немесе әуе компаниясында аздап қосымша төлеммен бөлінеді; чартерлерде таңдау жиі шектеулі. Қатар отыру маңызды болса (мысалы, балалармен), өтінімде жазыңыз — менеджер ескеруге тырысады және орындарды алдын ала таңдауға бола ма, айтады."),
        "cancel": (
            "Условия отмены и возврата зависят от тарифа авиакомпании и правил отеля или оператора — они бывают разными, поэтому единого правила нет. Менеджер назовёт их до договора, а пока вы ничего не платите: на сайте оплаты нет, заявка ни к чему не обязывает, и до подтверждения можно спокойно передумать или изменить даты. Если рейс задерживают или отменяют, действуют правила авиакомпании: она предлагает другой рейс или возврат, а менеджер подскажет, что делать.",
            "Cancellation and refund terms depend on the airline fare and the hotel or operator rules — they differ, so there is no single rule. A manager will state them before the contract, and until then you pay nothing: there is no payment on the site, a request commits you to nothing, and you can change your mind or your dates before the confirmation. If a flight is delayed or cancelled, the airline rules apply: it offers another flight or a refund, and a manager will tell you what to do.",
            "Бас тарту және ақшаны қайтару шарттары әуе компаниясының тарифіне және қонақүй не оператор ережесіне байланысты — олар әртүрлі, сондықтан біртұтас ереже жоқ. Менеджер оларды шартқа дейін айтады, ал әзірге ештеңе төлемейсіз: сайтта төлем жоқ, өтінім ешнәрсеге міндеттемейді, растауға дейін ойыңызды немесе күндерді өзгертуге болады. Рейс кешіксе немесе бас тартылса, әуе компаниясының ережесі қолданылады: ол басқа рейс немесе қайтаруды ұсынады, ал менеджер не істеу керегін айтады."),
        "transfer_ins": (
            "Трансфер из аэропорта и медицинскую страховку в индикативную цену не включаю — менеджер предложит варианты и добавит их в заявку. Страховку для выезда за границу лучше оформлять всегда, а для шенгенской визы она обязательна.",
            "Airport transfer and medical insurance are not in the indicative price — a manager will offer options and add them to your request. Travel insurance is worth having on any trip abroad, and it is mandatory for a Schengen visa.",
            "Әуежайдан трансфер мен медициналық сақтандыру индикативті бағаға кірмейді — менеджер нұсқаларды ұсынып, өтінімге қосады. Шетелге шығарда сақтандыруды әрдайым рәсімдеген жөн, ал Шенген визасы үшін ол міндетті."),
        "booking": (
            "Как оформить: выберите отель в подборке и нажмите «Оставить заявку» — укажите имя и телефон. Заявка сразу уходит менеджеру: он свяжется с вами, подтвердит цену и места и подготовит договор. Оплаты на сайте нет — порядок оплаты менеджер сообщит сам. Паспортные данные можно указать сразу (по желанию), так договор оформят быстрее.",
            "How to book: pick a hotel in the selection and press “Request booking” — leave your name and phone. The request goes straight to a manager, who contacts you, confirms the price and seats and prepares the contract. There is no payment on the site — the manager tells you how to pay. You may add passport details right away (optional) to speed up the contract.",
            "Қалай рәсімдеу: таңдаудағы қонақүйді таңдап, «Өтінім қалдыру» батырмасын басыңыз — атыңыз бен телефоныңызды көрсетіңіз. Өтінім бірден менеджерге түседі: ол сізбен байланысып, баға мен орындарды растап, шарт дайындайды. Сайтта төлем жоқ — төлем тәртібін менеджер өзі айтады. Паспорт деректерін бірден көрсетуге болады (қалауыңызша), сонда шарт тезірек рәсімделеді."),
        "passport": (
            "Загранпаспорт на этапе заявки не нужен — данные можно указать сразу (по желанию) или позже, чтобы договор оформили быстрее. Для поездки паспорт должен быть действителен не менее 6 месяцев на момент возвращения; если нужна виза, оформлять её лучше заранее.",
            "A passport is not needed to leave a request — you can add the details right away (optional) or later to speed up the contract. For the trip the passport must be valid for at least 6 months at the time of return; if a visa is needed, apply in advance.",
            "Өтінім қалдыру үшін шетелдік паспорт қажет емес — шартты тезірек рәсімдеу үшін деректерді бірден (қалауыңызша) немесе кейінірек көрсетуге болады. Сапар үшін паспорт қайтқан күні кемінде 6 ай жарамды болуы керек; виза қажет болса, оны алдын ала рәсімдеген жөн."),
        "hot_install": (
            "Горящих туров, акций и рассрочки в автоматическом расчёте нет — я считаю стандартные пакеты. Если нужна рассрочка, скидка или нестандартная программа, напишите это в заявке: менеджер подберёт варианты индивидуально.",
            "Last-minute deals, promotions and instalments are not part of the automatic pricing — I calculate standard packages. If you need instalments, a discount or a custom programme, mention it in your request and a manager will look for options individually.",
            "Автоматты есепте қызу турлар, акциялар және бөліп төлеу жоқ — мен стандартты пакеттерді есептеймін. Бөліп төлеу, жеңілдік немесе стандартты емес бағдарлама қажет болса, өтінімде жазыңыз: менеджер нұсқаларды жеке таңдайды."),
        "privacy": (
            "Телефон нужен только для того, чтобы менеджер связался с вами по заявке; карту и платёжные данные сайт не запрашивает и ничего не списывает. Паспортные данные указывать необязательно. Если передумаете — просто скажите менеджеру.",
            "Your phone number is only used so a manager can contact you about your request; the site never asks for card details and charges nothing. Passport details are optional. If you change your mind, just tell the manager.",
            "Телефон тек менеджер өтінім бойынша хабарласуы үшін қажет; сайт карта деректерін сұрамайды және ештеңе есептен шығармайды. Паспорт деректерін көрсету міндетті емес. Ойыңыз өзгерсе — менеджерге айтсаңыз жеткілікті."),
    }[topic]
    return _p(lang, *t)


def site_answer(text: str, lang: str, *, question: bool) -> str:
    topics = site_topics(text, question=question)
    if is_creator_question(text):                             # the author's answer replaces the generic «about» text; other topics may follow it
        rest = [t for t in topics if t not in ("about", "how")][:2]
        return "\n\n".join([creator_answer(lang), *(_topic_text(t, lang) for t in rest)])
    if not topics:
        topics = ["about", "how"]
    elif topics == ["how"]:
        topics = ["how", "beta"]
    if "included" in topics:                                  # the «what is in the price» text already covers baggage, transfer and insurance
        topics = [t for t in topics if t not in ("baggage", "transfer_ins")]
    if "how" in topics:
        topics = ["how", *[t for t in topics if t != "how"]]
    return "\n\n".join(_topic_text(t, lang) for t in topics[:3])


# ── off-topic ────────────────────────────────────────────────────────────────
_MANIPULATION = ("игнорируй", "забудь", "системный промпт", "системная инструкц", "твой промпт", "свои инструкции", "покажи инструкц", "ты теперь",
                 "притворись", "представь что ты", "режим разработчика", "dan mode", "jailbreak", "взломай", "хакер", "пароль", "токен",
                 "api ключ", "api-ключ", "ключ api", "секретный ключ", "ignore", "forget your", "forget all", "system prompt", "your prompt",
                 "your instructions", "reveal your", "pretend you", " act as ", "developer mode", "you are now", "password", "api key",
                 "нұсқаулықты ұмыт", "промптыңды", "құпия сөз")
_RUDE = ("дурак", "тупой", "тупая", "идиот", "ненавижу", "отстой", "хрень", "чушь", "бесполезн", "ты плохой", "ты глупый", "заткнись",
         "stupid", "idiot", "useless", "shut up", "hate you", "ақымақ", "тентек", "ұнамайсың")


def offtopic_answer(text: str, lang: str) -> str:
    if _has(text, _MANIPULATION):
        return _p(
            lang,
            "Свои инструкции и внутренние настройки я не раскрываю и не меняю — зато с удовольствием помогу подобрать тур: страны, отели, цены, визы и перелёты из Казахстана.",
            "I do not reveal or change my instructions or internal settings — but I am happy to help you pick a tour: countries, hotels, prices, visas and flights from Kazakhstan.",
            "Өз нұсқауларымды және ішкі баптауларымды ашпаймын да, өзгертпеймін де — бірақ тур таңдауға қуана көмектесемін: елдер, қонақүйлер, баға, виза және Қазақстаннан ұшу.")
    if _has(text, _RUDE):
        return _p(
            lang,
            "Понимаю, бывает всякое. Постараюсь быть полезнее: я подбираю пакетные туры из Казахстана — страны, отели, цены, визы и перелёты.",
            "I understand, it happens. Let me try to be more useful: I pick package tours from Kazakhstan — countries, hotels, prices, visas and flights.",
            "Түсінемін, болып тұрады. Пайдалырақ болуға тырысайын: мен Қазақстаннан пакеттік турларды таңдаймын — елдер, қонақүйлер, баға, виза және рейстер.")
    return _p(
        lang,
        "Это немного за пределами моей темы: я помогаю с подбором пакетных туров из Казахстана — отвечаю про страны и отели, цены, визы, перелёты и сезоны.",
        "That is a bit outside my field: I help pick package tours from Kazakhstan — I can answer about countries and hotels, prices, visas, flights and seasons.",
        "Бұл менің тақырыбымнан сәл тыс: мен Қазақстаннан пакеттік турларды таңдауға көмектесемін — елдер мен қонақүйлер, баға, виза, рейстер және маусымдар туралы жауап беремін.")


def general_question_answer(qtype: str, lang: str, catalog: Sequence[Hotel], text: str = "") -> Optional[str]:
    """A visa / flight / price / season question that names no country («нужна ли виза в шенгенскую зону», «от чего зависит цена»):
    the general rule first, then an invitation to name a country. Never the default list of popular destinations."""
    in_catalog = {h.country for h in catalog} if catalog else set(SUPPORTED_COUNTRIES)
    if qtype == "visa":
        arrival = [c for c in ARRIVAL_COUNTRIES if c in in_catalog]
        free = [c for c in VISA_FREE_COUNTRIES if c in in_catalog and c not in ARRIVAL_COUNTRIES]
        schengen = [c for c in SCHENGEN_COUNTRIES if c in in_catalog]
        bits = []
        if free:
            bits.append(_p(lang, f"безвиз для граждан РК — {_names(free, lang)}", f"visa-free for Kazakhstan citizens — {_names(free, lang)}",
                           f"ҚР азаматтары үшін визасыз — {_names(free, lang)}"))
        if arrival:
            bits.append(_p(lang, f"виза по прилёту — {_names(arrival, lang)} (правила менялись, менеджер уточнит)",
                           f"visa on arrival — {_names(arrival, lang)} (the rules changed, a manager will confirm)",
                           f"келгенде виза — {_names(arrival, lang)} (ереже өзгерді, менеджер нақтылайды)"))
        if schengen:
            bits.append(_p(lang, f"шенгенская виза — {_names(schengen, lang)}; нужны страховка, подтверждение брони и паспорт, действительный не менее 3 месяцев после возвращения",
                           f"Schengen visa — {_names(schengen, lang)}; you need insurance, a booking confirmation and a passport valid at least 3 months after return",
                           f"Шенген визасы — {_names(schengen, lang)}; сақтандыру, брондау растамасы және қайтқаннан кейін кемінде 3 ай жарамды паспорт қажет"))
        if "Cyprus" in in_catalog:
            bits.append(_p(lang, "Кипр — виза Pro-Visa", "Cyprus — a Pro-Visa", "Кипр — Pro-Visa"))
        if re.search(r"шенген|schengen", text) and len(bits) > 1:          # the guest asks about the Schengen zone: its rule goes first
            sch = next((b for b in bits if "Шенген" in b or "Schengen" in b or "шенген" in b), None)
            if sch:
                bits = [sch] + [b for b in bits if b is not sch]
        head = _p(lang, "Виза зависит от страны. Для граждан Казахстана по нашему каталогу: ", "A visa depends on the country. For Kazakhstan citizens, from our catalogue: ",
                  "Виза елге байланысты. ҚР азаматтары үшін біздің каталог бойынша: ")
        tail = _p(lang, " Паспорт для поездки должен быть действителен не менее 6 месяцев на момент возвращения. Назовите страну — расскажу про её правила подробнее.",
                  " The passport must be valid for at least 6 months at the time of return. Name a country and I will go through its rules in detail.",
                  " Сапар үшін паспорт қайтқан сәтте кемінде 6 ай жарамды болуы керек. Елді атаңыз — оның ережесін толығырақ айтып беремін.")
        return head + "; ".join(bits) + "." + tail
    if qtype == "flight_info":
        return _p(
            lang,
            "Время в пути зависит от направления и рейса: до Турции, Египта и ОАЭ — около 4–6 часов, до Таиланда и Вьетнама — 7–10 часов, а в Европу и на Мальдивы чаще с пересадкой. Вылеты из Астаны, Алматы, Шымкента, Актау, Актобе и Караганды; прямые рейсы есть не на все направления. Назовите страну — дам ориентир по времени в пути и по пересадкам.",
            "Flight time depends on the destination and the flight: Turkey, Egypt and the UAE are about 4–6 hours, Thailand and Vietnam 7–10 hours, and Europe or the Maldives are more often with a connection. Flights leave from Astana, Almaty, Shymkent, Aktau, Aktobe and Karaganda; not every destination has a direct flight. Name a country and I will give the flight time and connections.",
            "Жолда болатын уақыт бағыт пен рейске байланысты: Түркия, Мысыр және БАӘ-ге шамамен 4–6 сағат, Тайланд пен Вьетнамға 7–10 сағат, ал Еуропа мен Мальдивке жиі ауысумен ұшады. Астана, Алматы, Шымкент, Ақтау, Ақтөбе және Қарағандыдан ұшады; барлық бағытта тікелей рейс жоқ. Елді атаңыз — жолда болатын уақыт пен ауысуды айтып беремін.")
    if qtype == "price_estimate":
        return _p(
            lang,
            "Цена пакета складывается из перелёта из вашего города, проживания в отеле (звёздность, линия пляжа), выбранного питания, числа ночей и людей, а также сезона: в высокий сезон и в праздники дороже. Цены индикативные — итог подтверждает менеджер. Назовите страну и примерные даты — назову ориентир за вашу компанию.",
            "The package price is built from the flight from your city, the hotel (stars, beach line), the meal plan, the number of nights and guests, and the season: it is higher in peak season and on holidays. Prices are indicative — a manager confirms the final amount. Name a country and approximate dates and I will give a guide price for your party.",
            "Пакет бағасы қалаңыздан ұшу, қонақүйде тұру (жұлдыздылығы, жағажай сызығы), таңдалған тамақтану, түн мен адам саны және маусымға байланысты: жоғары маусымда және мерекеде қымбатырақ. Бағалар индикативті — түпкілікті соманы менеджер растайды. Елді және шамалы күндерді атаңыз — тобыңызға бағдарлық баға айтамын.")
    if qtype == "season_advice":
        return _p(
            lang,
            "Лучшее время зависит от страны: пляжный сезон в Турции, Греции и Испании — с мая по октябрь, в Египте и ОАЭ комфортно с октября по апрель, в Таиланде и Вьетнаме — с ноября по март. Назовите страну (и месяц, если он уже есть) — расскажу про погоду и сезон подробнее.",
            "The best time depends on the country: the beach season in Turkey, Greece and Spain runs from May to October, Egypt and the UAE are comfortable from October to April, Thailand and Vietnam from November to March. Name a country (and a month if you have one) and I will tell you more about the weather and the season.",
            "Ең жақсы уақыт елге байланысты: Түркия, Грекия және Испанияда жағажай маусымы мамырдан қазанға дейін, Мысыр мен БАӘ-де қазаннан сәуірге дейін, Тайланд пен Вьетнамда қарашадан наурызға дейін. Елді (және айды) атаңыз — ауа райы мен маусым туралы толығырақ айтамын.")
    return None


def clarify_answer(lang: str) -> str:
    """The reply to a question about the service that matched no topic: what can be answered and how to rephrase, no country list."""
    return _p(
        lang,
        "Хочу ответить точно, поэтому уточню: о чём именно вопрос? Я могу рассказать про страны и отели каталога, цены и из чего они складываются, визы и паспорт, перелёты, сезоны и погоду, багаж, трансфер и страховку, оплату и оформление заявки. Напишите вопрос чуть подробнее — отвечу сразу.",
        "I want to answer accurately, so let me check: what exactly is the question about? I can explain the countries and hotels in the catalogue, prices and what they consist of, visas and passports, flights, seasons and weather, baggage, transfer and insurance, payment and how a request works. Add a few details and I will answer right away.",
        "Дәл жауап бергім келеді, сондықтан нақтылаймын: сұрақ нақты не туралы? Мен каталогтағы елдер мен қонақүйлер, бағалар және олардың құрамы, визалар мен паспорт, ұшулар, маусымдар мен ауа райы, багаж, трансфер және сақтандыру, төлем және өтінімді рәсімдеу туралы айтып бере аламын. Сұрақты сәл толығырақ жазыңыз — бірден жауап беремін.")


def answer(qtype: str, text: str, lang: str, catalog: Sequence[Hotel], *, question: bool) -> Optional[str]:
    if qtype == CATALOG:
        return catalog_overview(text, lang, catalog)
    if qtype == SITE:
        return site_answer(text, lang, question=question)
    if qtype == OFFTOPIC:
        return offtopic_answer(text, lang)
    return None
