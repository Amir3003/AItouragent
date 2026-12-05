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
    "privacy": (
        "безопасно ли", "безопасно оставлять", "это безопасно", "не обманет", "не обманете", "не мошенн", "мошенник", "это развод", "развод",
        "персональн", "ваши данные", "мои данные", "утечк", "конфиденциальн", "кому передаются", "кто увидит", "спам", "будут звонить",
        "станете звонить", "перезвон", "оставлять телефон", "оставить телефон", "оставлять номер", "доверять", "можно ли вам верить",
        "is it safe", "is it a scam", "scam", "my data", "personal data", "privacy", "will you call", "spam", "can i trust you", "is it legit",
        "is this legit", "trust you",
        "қауіпсіз бе", "қауіпсіз", "алаяқ", "жеке деректер", "деректерім", "қоңырау шала", "нөмірімді", "сенуге болады ма", "сенімді ме",
    ),
}
_TOPIC_ORDER = ("about", "beta", "agency", "prices", "included", "baggage", "transfer_ins", "booking", "passport", "hot_install", "privacy", "how")

# Topics whose markers are single words that also occur in ordinary trip requests: they count only for a real question.
_NEEDS_QUESTION = {"baggage", "transfer_ins", "passport", "hot_install", "booking"}

_OFFTOPIC_MARKS = (
    "анекдот", "шутк", "пошути", "расскажи что-нибудь", "расскажи что нибудь", "расскажи сказку", "сказку", "стих", "песн", "рецепт",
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


def classify(text: str, *, n_countries: int = 0, question: bool = False) -> Optional[str]:
    """CATALOG / SITE / OFFTOPIC for a lower-cased message, or None. Order: catalogue, service, off-topic."""
    if not text:
        return None
    squashed = _FILLERS.sub("", text)
    if _has(squashed, _CATALOG_MARKS) and not _has(squashed, _ADVICE_QUALIFIERS):
        return CATALOG
    if _has(squashed, _REGION_NAMES) and _has(squashed, _REGION_ADVICE) and not _has(squashed, _ADVICE_QUALIFIERS):
        return CATALOG
    if re.search(r"\bhow (?:does|do|is) (?:this|the|your|it|that)\s*(?:\w+\s+){0,2}(?:work|works|organi[sz]ed)\b", text):
        return SITE
    topics = site_topics(text, question=question)
    if topics:
        return SITE
    if n_countries == 0 and _has(text, _OFFTOPIC_MARKS):
        return OFFTOPIC
    return None


def site_topics(text: str, *, question: bool) -> list[str]:
    found = []
    for topic in _TOPIC_ORDER:
        if topic in _NEEDS_QUESTION and not question:
            continue
        if _has(text, _SITE_TOPICS[topic]):
            found.append(topic)
    return found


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
            "Багаж: в расчёт перелёта входят 23 кг багажа и 8 кг ручной клади на человека. Условия конкретного перевозчика менеджер уточнит перед бронированием.",
            "Baggage: the flight price includes 23 kg of checked baggage and 8 kg of cabin baggage per person. A manager will confirm the specific carrier's rules before booking.",
            "Багаж: ұшақ бағасына адамға 23 кг багаж және 8 кг қол жүгі кіреді. Нақты тасымалдаушының ережесін брондау алдында менеджер нақтылайды."),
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


def answer(qtype: str, text: str, lang: str, catalog: Sequence[Hotel], *, question: bool) -> Optional[str]:
    if qtype == CATALOG:
        return catalog_overview(text, lang, catalog)
    if qtype == SITE:
        return site_answer(text, lang, question=question)
    if qtype == OFFTOPIC:
        return offtopic_answer(text, lang)
    return None
