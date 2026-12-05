"""Deterministic generator of the SECOND training corpus (Round 2): 1 000 natural, live-sounding dialogues.

    python scripts/gen_dialogs_v2_natural.py        # writes tests/data/synthetic_1000_natural_v2.jsonl

The first corpus (gen_dialogs_1000.py) is written in clean «dictionary» phrasing. This one is how guests really type on a phone:
case forms («килограмы багажа и ручной клади»), typos («скока стоит турцыя»), questions WITHOUT a question mark, colloquial openers
(«слушай а правда что…», «объясни по нормальному как…», «мынау қалай жұмыс істейді», «tell me about…»), indirect questions about the
tour conditions, and multi-turn dialogues that jump between tour selection, service questions and off-topic / arithmetic.

Exactly 1 000 unique dialogues: 600 RU / 250 KK / 150 EN in four sections
  A  250  case forms + typos (questions with and without «?»)
  B  250  questions without «?» behind colloquial openers
  C  200  indirect questions about the tour conditions and the site (baggage, overweight, strollers / sports gear, transfer,
          medical insurance, refund / cancel, passport validity, payment, BETA, where the prices come from)
  D  300  multi-turn live dialogues: topic changes, off-topic and arithmetic («сколько будет 2+2» after a country was chosen —
          the party slots must NOT change), jumps between baggage / visa questions and the tour selection

The expectations come from the product rules (what a package includes, which visa class a country has, that nothing is paid on the
site), never from the replies. Every service question must be ANSWERED (first paragraph) and must never get the default list of
popular destinations («Месяц вы пока не называли…» is only for a guest who asks to pick a destination).
"""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import gen_dialogs_1000 as g1  # noqa: E402  (shared reference tables: countries, visa classes, keywords)

OUT = Path(__file__).resolve().parent.parent / "tests" / "data" / "synthetic_1000_natural_v2.jsonl"

SECTIONS = [  # key, name, total, ru, kk, en
    ("A", "case_forms_and_typos", 250, 150, 62, 38),
    ("B", "no_question_mark_colloquial", 250, 150, 63, 37),
    ("C", "indirect_tour_conditions", 200, 120, 50, 30),
    ("D", "multi_turn_live", 300, 180, 75, 45),
]
assert sum(s[2] for s in SECTIONS) == 1000 and sum(s[3] for s in SECTIONS) == 600
assert sum(s[4] for s in SECTIONS) == 250 and sum(s[5] for s in SECTIONS) == 150

STUB = ["Месяц вы пока не называли", "популярные направления", "Айын әлі атамағандықтан", "You have not named a month yet"]
A = g1.A

# what the first paragraph must contain, per topic (from the product rules)
KW = {
    "baggage": {"ru": ["23 кг"], "kk": ["23 кг"], "en": ["23 kg"]},
    "insurance": {"ru": ["страхов"], "kk": ["сақтандыр"], "en": ["insurance"]},
    "included": {"ru": ["перелёт"], "kk": ["ұшағы", "ұшақ"], "en": ["flight"]},
    "meal": {"ru": ["питани"], "kk": ["тамақтан"], "en": ["meal"]},
    "prices": {"ru": ["индикатив"], "kk": ["индикатив"], "en": ["indicative"]},
    "booking": {"ru": ["заявк"], "kk": ["өтінім"], "en": ["request"]},
    "passport": {"ru": ["6 месяцев"], "kk": ["6 ай"], "en": ["6 months"]},
    "beta": {"ru": ["beta"], "kk": ["beta"], "en": ["beta"]},
    "agency": {"ru": ["менеджер"], "kk": ["менеджер"], "en": ["manager"]},
    "installment": {"ru": ["рассрочк"], "kk": ["бөліп", "жеңілдік"], "en": ["instalment", "installment", "discount"]},
    "privacy": {"ru": ["телефон"], "kk": ["телефон"], "en": ["phone"]},
    "about": {"ru": ["ии-ассистент", "программа"], "kk": ["жи-көмекші", "бағдарлама"], "en": ["ai assistant", "program"]},
    "how": {"ru": ["менеджер подтверждает", "оставляете заявку"], "kk": ["өтінім қалдырасыз", "менеджер"], "en": ["manager confirms", "leave a request"]},
    "cancel": {"ru": ["возврат"], "kk": ["қайтару"], "en": ["refund"]},
    "visa": {"ru": ["шенген"], "kk": ["шенген"], "en": ["schengen"]},
    "flight": {"ru": ["часов"], "kk": ["сағат"], "en": ["hours"]},
    "price": {"ru": ["перелёт"], "kk": ["ұшу"], "en": ["flight"]},
    "season": {"ru": ["сезон"], "kk": ["маусым"], "en": ["season"]},
    "meal_types": {"ru": ["all inclusive"], "kk": ["all inclusive"], "en": ["all inclusive"]},
    "charter": {"ru": ["чартер"], "kk": ["чартер"], "en": ["charter"]},
    "seats": {"ru": ["мест"], "kk": ["орын"], "en": ["seat"]},
}
TOURISH = {"ru": ["тур"], "kk": ["тур"], "en": ["tour"]}


def kw(*topics: str, lang: str) -> list[str]:
    out: list[str] = []
    for t in topics:
        out.extend(KW[t][lang])
    return out


def ans(lang: str, *topics: str, strict: bool = True) -> dict:
    """The reply answers the question first, never shows the popular-destinations stub and never shows hotel cards."""
    keys = kw(*topics, lang=lang)
    a = A(cards="none", forbid=STUB)
    a["first_any" if strict and len(topics) == 1 else "any"] = keys
    return a


# ── openers / endings ─────────────────────────────────────────────────────────
RU_OPEN = ["", "", "", "Привет! ", "Подскажите, ", "Скажите пожалуйста, ", "Добрый день! ", "Слушайте, ", "Ребят, ", "Здравствуйте, ", "Эй, ", "Извините, "]
RU_END = ["", "", "", "", " пожалуйста", ", плиз", " плз", " заранее спасибо", " если не сложно"]
KK_OPEN = ["", "", "", "Сәлем! ", "Айтыңызшы, ", "Кешіріңіз, ", "Сәлеметсіз бе, ", "Ал ", "Бауырым, "]
KK_END = ["", "", "", "", " өтінемін", " рахмет", " ренжімесеңіз"]
EN_OPEN = ["", "", "", "Hi! ", "Hello, ", "Hey, ", "Quick one: ", "Good afternoon! ", "Sorry, "]
EN_END = ["", "", "", "", " please", " pls", " thanks", " if you don't mind"]


def dress(rng: random.Random, lang: str, s: str, *, qmark: bool | None) -> str:
    """Greeting + ending. qmark: True = force «?», False = strip it, None = leave as written."""
    opens, ends = {"ru": (RU_OPEN, RU_END), "kk": (KK_OPEN, KK_END), "en": (EN_OPEN, EN_END)}[lang]
    o = rng.choice(opens)
    s = s.rstrip("?! ")
    if o:
        s = s[:1].lower() + s[1:]
    s = o + s + rng.choice(ends)
    if qmark is True:
        s += rng.choice(["?", "?", " ?", "??"])
    return s.strip()


def lower_first(s: str) -> str:
    return s[:1].lower() + s[1:]


# ══════════════════════════════════════════════════════════════════════════════
# SECTION A — case forms and typos.  topic -> {lang: [phrases]}
# ══════════════════════════════════════════════════════════════════════════════
A_BANK: dict[str, dict[str, list[str]]] = {
    "baggage": {
        "ru": ["килограмы багажа и ручной клади", "сколько кг багажа можно взять", "какой вес чемодана разрешён", "норма провоза багажа", "вес ручной клади в самолёте",
               "сколько кило багажа положено", "скока кг багажа", "какие нормы ручной клади", "багажа сколько входит", "размеры ручной клади и чемодана",
               "перевес багажа сколько стоит", "сколько килограммов багажа бесплатно", "разрешённый вес чемодана", "багаж и ручная кладь сколько килограм",
               "килограмм багажа на человека", "багаж ручьная кладь нормы", "нормы багажа", "можно ли два чемодана взять"],
        "kk": ["багаж салмағы қанша", "қол жүгінің салмағы қанша килограмм", "чемодан салмағы қандай рұқсат", "багаж нормасы қандай", "қол жүгі мен багаж килограмы",
               "артық салмақ үшін қанша төлейді", "қол жүгіне қанша кг болады", "багажға қанша кг кіреді"],
        "en": ["how many kilos of baggage are allowed", "baggage allowance", "hand luggage weight limit", "kilograms of luggage and carry on", "carry-on and checked bag weight",
               "what is the luggage limit", "overweight baggage fee", "how heavy can my suitcase be", "kg of luggage included"],
    },
    "insurance": {
        "ru": ["медицинская страховка входит", "оформление договора и страховки", "страховку нужно покупать отдельно", "встретят ли в аэропорту и довезут до отеля", "трансфер из аэропорта до отеля есть",
               "мед страховка для выезда нужна", "страховки и трансфера нет в цене", "страхование путешественников", "трансфер от аэропорта", "довезут до отеля из аэропорта"],
        "kk": ["медициналық сақтандыру кіреді ме", "әуежайдан қонақүйге трансфер бар ма", "сақтандыруды бөлек алу керек пе", "сақтандыру мен трансфер бағаға кіре ме", "әуежайда қарсы алады ма"],
        "en": ["is medical insurance included", "airport transfer to the hotel", "do i need to buy insurance separately", "will someone meet us at the airport", "travel insurance and transfer",
               "is the transfer included in the price"],
    },
    "included": {
        "ru": ["что входит в стоимость тура", "что включено в цену", "в цену входит перелёт", "чо входит в пакет", "что входит в пакет", "из чего состоит пакет", "включает ли цена питание",
               "что включает стоимость", "входит ли перелет в стоимость"],
        "kk": ["бағаға не кіреді", "пакетке не кіреді", "тур құнына ұшақ кіре ме", "бағаға тамақ кіре ме"],
        "en": ["what is included in the price", "what does the package include", "is the flight included", "what does the price cover"],
    },
    "prices": {
        "ru": ["цены на сайте точные", "откуда берутся цены", "цены окончательные или нет", "это реальные цены", "цена потом изменится", "финальная стоимость такая же", "цены актуальные",
               "насколько точные цены", "ценнык точный или примерный", "можно верить ценам"],
        "kk": ["бағалар нақты ма", "баға қайдан алынады", "бағалар түпкілікті ме", "баға өзгере ме", "бағаға сенуге бола ма"],
        "en": ["are the prices on the site accurate", "where do the prices come from", "is the final price the same", "are these real prices", "can i trust the prices"],
    },
    "booking": {
        "ru": ["как забронировать тур", "оформление договора", "как проходит оплата", "оплата через каспи", "как оформить заявку", "как оплатить тур", "предоплата нужна",
               "договор когда подписывается", "как купить тур у вас", "оплата картой онлайн на сайте", "через каспи оплатить можно", "бронирование как происходит"],
        "kk": ["қалай брондаймыз", "төлем қалай жүреді", "шарт қашан жасалады", "каспимен төлеуге бола ма", "өтінімді қалай рәсімдейді", "алдын ала төлем керек пе"],
        "en": ["how do i book a tour", "how does the payment work", "can i pay with kaspi", "when is the contract signed", "how do i pay", "do i need a prepayment"],
    },
    "passport": {
        "ru": ["срок действия загранпаспорта", "какой загран паспорт нужен", "паспорт при заявке нужен", "паспорт должен быть действителен сколько", "срока паспорта хватит для поездки",
               "загранпаспорт на сколько месяцев нужен", "нужны ли паспортные данные сразу", "паспорт заканчивается скоро это ок"],
        "kk": ["шетелдік паспорттың мерзімі қанша болуы керек", "өтінімге паспорт керек пе", "төлқұжат қанша ай жарамды болуы керек", "паспорт деректерін бірден көрсету керек пе"],
        "en": ["passport validity for travel", "do i need a passport to leave a request", "how long must my passport be valid", "passport expiry rules"],
    },
    "beta": {
        "ru": ["это бета версия", "сервис в бета режиме", "сайт тестовый или рабочий", "вы в тестовом режиме", "бета это что значит", "сервис ещё сырой"],
        "kk": ["бұл бета нұсқа ма", "сервис сынақ режимінде ме", "сайт сынақ нұсқасы ма"],
        "en": ["is this a beta version", "is the service in beta", "is the site still in testing"],
    },
    "agency": {
        "ru": ["вы турагентство или оператор", "кто за сервисом стоит", "вы туроператор", "у вас агентство или просто бот", "чей это сервис", "вы агентство"],
        "kk": ["сіз турагенттіксіз бе әлде оператор ма", "бұл сервис кімдікі", "сіздер туроператорсыздар ма"],
        "en": ["are you a travel agency or an operator", "who is behind this service", "are you a tour operator"],
    },
    "installment": {
        "ru": ["есть рассрочка", "горящие туры бывают", "есть ли скидки и акции", "можно в кредит", "промокод есть", "в рассрочку через каспи", "скидки для постоянных клиентов", "рассрочка без переплаты"],
        "kk": ["бөліп төлеуге бола ма", "жеңілдіктер бар ма", "қызу турлар бола ма", "акциялар бар ма"],
        "en": ["do you have installments", "are there any discounts", "any hot last minute tours", "can i pay in parts"],
    },
    "privacy": {
        "ru": ["безопасно оставлять телефон", "мои данные не утекут", "это не развод", "вы не будете спамить звонками", "персональные данные защищены", "это не мошенники"],
        "kk": ["телефон қалдыру қауіпсіз бе", "жеке деректерім қорғалған ба", "бұл алаяқтық емес пе"],
        "en": ["is it safe to leave my phone", "is my personal data protected", "is this a scam", "will you spam me with calls"],
    },
    "about": {
        "ru": ["что такое Lanvek", "ты бот или человек", "что ты умеешь", "кто вы такие", "что это за сервис", "чем вы занимаетесь"],
        "kk": ["Lanvek деген не", "сен кімсің", "сіз бот па адам ба", "не істей аласыз"],
        "en": ["what is Lanvek", "are you a bot or a human", "what can you do", "who are you"],
    },
    "how": {
        "ru": ["как работает ваш сервис", "как устроен сайт", "как пользоваться чатом", "как это работает", "как у вас всё устроено"],
        "kk": ["сервис қалай жұмыс істейді", "сайт қалай жұмыс істейді", "қалай пайдалану керек"],
        "en": ["how does your service work", "how does the site work", "how to use this chat"],
    },
    "cancel": {
        "ru": ["возврат денег если передумаю", "можно отменить тур", "условия отмены", "штраф за отмену есть", "деньги вернут при отмене", "аннуляция тура"],
        "kk": ["ойымды өзгертсем ақшаны қайтарасыздар ма", "турды бас тартуға бола ма", "бас тарту шарттары қандай"],
        "en": ["refund if i change my mind", "can i cancel the tour", "cancellation terms", "is there a cancellation fee"],
    },
    "visa": {
        "ru": ["нужна ли виза в шенгенскую зону", "шенгенская виза нужна казахстанцам", "виза по прилёту это как", "какие виды виз бывают", "визы для граждан казахстана"],
        "kk": ["шенген аймағына виза керек пе", "қазақстандықтарға шенген визасы керек пе", "келгенде виза деген не"],
        "en": ["do i need a visa for the schengen zone", "schengen visa for kazakhstan citizens", "what is a visa on arrival"],
    },
    "flight": {
        "ru": ["сколько часов лететь вообще", "бывают ли прямые рейсы", "долго лететь до курортов", "сколько времени в пути обычно"],
        "kk": ["жалпы қанша сағат ұшады", "тікелей рейстер бола ма", "курортқа дейін ұзақ ұшасыз ба"],
        "en": ["how many hours is the flight usually", "are there direct flights", "how long does it take to fly"],
    },
    "price": {
        "ru": ["от чего зависит цена тура", "почему цены такие разные", "из чего складывается стоимость", "как считается цена"],
        "kk": ["тур бағасы неден байланысты", "баға неден құралады", "бағалар неге әртүрлі"],
        "en": ["what does the tour price depend on", "why are prices so different", "how is the price calculated"],
    },
}

# phrases found by probing the live engine with fresh wording (Round 2 tuning): every one of them used to get the default list or a vague reply
A_EXTRA: dict[str, dict[str, list[str]]] = {
    "baggage": {"ru": ["а сколько вещей можно в самолёт", "от чего зависит стоимость багажа", "какой максимальный вес чемодана", "сколько стоит перевес", "можно ли взять с собой ноутбук и жидкости",
                       "сколько мест багажа на одного человека", "размер ручной клади какой", "что нельзя в ручную кладь", "а детское питание можно в самолёт"],
                "kk": ["багаж неше килограмм болады", "қол жүгіне не салуға болады", "чемоданым артық салмақ болса не болады", "арбамен ұшуға бола ма"],
                "en": ["what does baggage depend on", "how many kg can i take", "can i bring a stroller", "what if my bag is overweight"]},
    "insurance": {"ru": ["чо по страховке", "нужна ли страховка для турции", "какую страховку лучше брать", "как попасть из аэропорта в отель"],
                  "kk": ["сақтандыру міндетті ме", "әуежайдан қонақүйге қалай жетемін"], "en": ["do i need insurance", "how do i get from the airport to the hotel"]},
    "booking": {"ru": ["кто подтверждает бронь", "как узнать что бронь подтверждена", "почему нельзя оплатить на сайте", "а правда что вы работаете без предоплаты", "расскажи как оформляется договор",
                       "в каком виде приходит договор"],
                "kk": ["бұл жерде төлем қалай жүреді", "шартты қайда қол қоямын"], "en": ["how does payment work", "when do i sign the contract"]},
    "prices": {"ru": ["как узнать цену тура окончательную", "как вы считаете цену", "почему менеджер перезванивает"], "kk": ["бағаны кім растайды", "бағалар неге өзгереді"],
               "en": ["who confirms the price", "why do prices change"]},
    "privacy": {"ru": ["зачем нужен телефон"], "kk": ["неге телефон керек", "бұл сайт сенімді ме"], "en": ["why do you need my phone number", "is this site reliable"]},
    "passport": {"ru": ["от чего зависит срок действия паспорта", "паспорт нужен действующий или любой", "сколько нужно паспорту до конца срока"], "kk": ["паспорт мерзімі аяқталып қалса не істеймін"],
                 "en": ["how long must my passport be valid"]},
    "cancel": {"ru": ["а если задержат рейс что будет", "что если рейс отменят"], "kk": ["рейс кешіксе не болады"], "en": ["what if the flight is delayed"]},
    "about": {"ru": ["LANVEK это что вообще", "кто тебя создал", "расскажи про вашу компанию"], "kk": ["менеджер кім", "сіздер кімсіздер"], "en": ["who are you guys"]},
    "meal_types": {"ru": ["что значит all inclusive", "что значит ультра все включено", "что такое полупансион", "виды питания в отелях"], "kk": ["All Inclusive деген не", "тамақтану түрлері қандай"],
                   "en": ["what does all inclusive mean", "what are the meal plans"]},
    "charter": {"ru": ["что такое чартер", "чем отличается чартер от регулярного"], "kk": ["чартер деген не"], "en": ["what is a charter flight"]},
    "seats": {"ru": ["можно ли выбрать место в самолёте", "посадят ли нас рядом"], "kk": ["орынды таңдауға бола ма"], "en": ["can i choose my seat", "can we sit together on the plane"]},
}
for _t, _by in A_EXTRA.items():
    for _lg, _lst in _by.items():
        A_BANK.setdefault(_t, {}).setdefault(_lg, []).extend(_lst)
TOPIC_KEY = {"installment": "installment"}   # keys of KW equal the bank keys, spelled out for readability
A_WEIGHTS = {"baggage": 8, "insurance": 5, "included": 4, "prices": 4, "booking": 5, "passport": 4, "beta": 2, "agency": 2, "installment": 3, "privacy": 3, "about": 2,
             "how": 2, "cancel": 3, "visa": 2, "flight": 1, "price": 2, "meal_types": 3, "charter": 2, "seats": 1}
# phrases that answer from two topics → accept either keyword in the reply
A_MULTI = {"что значит ультра все включено": ("meal_types",), "от чего зависит стоимость багажа": ("baggage", "prices"), "сколько стоит перевес": ("baggage", "prices"),
           "какую страховку лучше брать": ("insurance", "included"), "нужна ли страховка для турции": ("insurance", "visa"), "чо по страховке": ("insurance", "included"),
           "почему менеджер перезванивает": ("prices", "price", "privacy", "booking"), "кто подтверждает бронь": ("booking", "prices", "agency", "how"), "как узнать что бронь подтверждена": ("booking", "how"),
           "а правда что вы работаете без предоплаты": ("booking", "installment"), "в каком виде приходит договор": ("booking",), "почему нельзя оплатить на сайте": ("booking", "prices"),
           "от чего зависит срок действия паспорта": ("passport", "visa"), "сколько нужно паспорту до конца срока": ("passport", "visa"), "паспорт нужен действующий или любой": ("passport", "visa"),
           "бағаны кім растайды": ("prices", "price", "booking"), "who confirms the price": ("prices", "price", "booking"), "бұл сайт сенімді ме": ("privacy", "beta", "agency"),
           "is this site reliable": ("privacy", "beta", "agency"), "менеджер кім": ("about", "agency", "how"), "сіздер кімсіздер": ("about", "agency"), "кто тебя создал": ("about", "agency"),
           "who are you guys": ("about", "agency"), "расскажи про вашу компанию": ("about", "agency"), "тамақтану түрлері қандай": ("meal_types",), "what are the meal plans": ("meal_types",),
           "виды питания в отелях": ("meal_types",), "что такое полупансион": ("meal_types",), "bағалар": ("prices",),
           "can we sit together on the plane": ("seats",), "посадят ли нас рядом": ("seats",), "а детское питание можно в самолёт": ("baggage", "meal"),
           "how do i get from the airport to the hotel": ("insurance", "included"), "как попасть из аэропорта в отель": ("insurance", "included"), "әуежайдан қонақүйге қалай жетемін": ("insurance", "included"),
           "сақтандыру міндетті ме": ("insurance", "visa", "included"), "do i need insurance": ("insurance", "visa", "included"), "how does payment work": ("booking", "prices", "installment"),
           "when do i sign the contract": ("booking", "cancel"), "бұл жерде төлем қалай жүреді": ("booking", "installment"), "шартты қайда қол қоямын": ("booking", "cancel"),
           "why do you need my phone number": ("privacy", "booking"), "неге телефон керек": ("privacy", "booking"), "зачем нужен телефон": ("privacy", "booking"),
           "расскажи как оформляется договор": ("booking", "cancel"), "как узнать цену тура окончательную": ("prices", "price", "booking"), "как вы считаете цену": ("prices", "price"),
           "почему нельзя оплатить на сайте": ("booking", "prices"), "бағалар неге өзгереді": ("prices", "price"), "why do prices change": ("prices", "price"),
           "а если задержат рейс что будет": ("cancel", "booking"), "что если рейс отменят": ("cancel", "booking"), "рейс кешіксе не болады": ("cancel", "booking"), "what if the flight is delayed": ("cancel", "booking"),
           "оформление договора и страховки": ("booking", "insurance"), "страховки и трансфера нет в цене": ("insurance", "included"),
           "в рассрочку через каспи": ("installment", "booking"), "оплата через каспи": ("booking", "installment"), "каспимен төлеуге бола ма": ("booking", "installment"),
           "can i pay with kaspi": ("booking", "installment"), "сақтандыру мен трансфер бағаға кіре ме": ("insurance", "included"), "is the transfer included in the price": ("insurance", "included"),
           "что включает стоимость": ("included", "prices"), "оплата картой онлайн на сайте": ("booking", "prices"), "включает ли цена питание": ("included", "prices", "meal"),
           "входит ли перелет в стоимость": ("included", "prices"), "цена потом изменится": ("prices", "price"), "насколько точные цены": ("prices", "price"),
           "можно верить ценам": ("prices", "price"), "финальная стоимость такая же": ("prices", "price"), "цены актуальные": ("prices", "price"),
           "договор когда подписывается": ("booking", "cancel"), "деньги вернут при отмене": ("cancel", "booking"), "возврат денег если передумаю": ("cancel", "booking"),
           "страхование путешественников": ("insurance", "visa"), "визы для граждан казахстана": ("visa", "passport"), "паспорт заканчивается скоро это ок": ("passport", "visa"),
           "бағаға тамақ кіре ме": ("included", "prices", "meal"), "бағаға не кіреді": ("included", "prices"), "тур құнына ұшақ кіре ме": ("included", "prices"),
           "what does the price cover": ("included", "prices"), "is the flight included": ("included", "prices"), "what is included in the price": ("included", "prices"),
           "can i trust the prices": ("prices", "price"), "is the final price the same": ("prices", "price"), "are these real prices": ("prices", "price"),
           "жалпы қанша сағат ұшады": ("flight", "price"), "ойымды өзгертсем ақшаны қайтарасыздар ма": ("cancel", "booking"), "бағалар түпкілікті ме": ("prices", "price"),
           "шарт қашан жасалады": ("booking", "cancel"), "when is the contract signed": ("booking", "cancel"), "бағалар нақты ма": ("prices", "price"),
           "бағаға сенуге бола ма": ("prices", "price"), "баға өзгере ме": ("prices", "price"), "baga": ("prices", "price")}


def pick_topic(rng: random.Random) -> str:
    return rng.choices(list(A_WEIGHTS), weights=list(A_WEIGHTS.values()))[0]


def sec_a(rng: random.Random, lang: str):
    topic = pick_topic(rng)
    phrase = rng.choice(A_BANK[topic][lang])
    qmark = rng.choice([True, None, None, False])
    text = dress(rng, lang, phrase, qmark=qmark)
    topics = A_MULTI.get(phrase, (topic,))
    return [text], [ans(lang, *topics)]


# ══════════════════════════════════════════════════════════════════════════════
# SECTION B — no question mark behind colloquial openers
# ══════════════════════════════════════════════════════════════════════════════
# noun phrases (nom, acc, gen) per topic
NP = {
    "baggage": [("вес багажа", "вес багажа", "веса багажа"), ("килограммы багажа и ручной клади", "килограммы багажа и ручной клади", "килограммов багажа и ручной клади"),
                ("норма ручной клади", "норму ручной клади", "нормы ручной клади"), ("перевес чемодана", "перевес чемодана", "перевеса чемодана"), ("багаж", "багаж", "багажа"),
                ("вес чемодана", "вес чемодана", "веса чемодана"), ("провоз коляски и спортинвентаря", "провоз коляски и спортинвентаря", "провоза коляски и спортинвентаря")],
    "insurance": [("медицинская страховка", "медицинскую страховку", "медицинской страховки"), ("страховка", "страховку", "страховки"),
                  ("трансфер из аэропорта", "трансфер из аэропорта", "трансфера из аэропорта")],
    "included": [("состав пакета", "состав пакета", "состава пакета"), ("то что входит в стоимость", "то что входит в стоимость", "того что входит в стоимость"),
                 ("то что включено в цену", "то что включено в цену", "того что включено в цену")],
    "prices": [("точность цен", "точность цен", "точности цен"), ("окончательные цены", "окончательные цены", "окончательных цен"), ("актуальность цен", "актуальность цен", "актуальности цен")],
    "booking": [("оплата тура", "оплату тура", "оплаты тура"), ("оформление договора", "оформление договора", "оформления договора"),
                ("бронирование", "бронирование", "бронирования"), ("предоплата", "предоплату", "предоплаты")],
    "passport": [("срок загранпаспорта", "срок загранпаспорта", "срока загранпаспорта"), ("паспортные данные в заявке", "паспортные данные в заявке", "паспортных данных в заявке")],
    "beta": [("бета версия сервиса", "бета версию сервиса", "бета версии сервиса")],
    "agency": [("статус вашей компании", "статус вашей компании", "статуса вашей компании"), ("турагентство или оператор", "турагентство или оператора", "турагентства или оператора")],
    "installment": [("рассрочка", "рассрочку", "рассрочки"), ("горящие туры", "горящие туры", "горящих туров"), ("скидки и акции", "скидки и акции", "скидок и акций")],
    "privacy": [("безопасность данных", "безопасность данных", "безопасности данных"), ("защита телефона и данных", "защиту телефона и данных", "защиты телефона и данных")],
    "cancel": [("возврат денег", "возврат денег", "возврата денег"), ("отмена тура", "отмену тура", "отмены тура"), ("условия отмены", "условия отмены", "условий отмены")],
    "about": [("ваш сервис", "ваш сервис", "вашего сервиса")],
    "how": [("работа сервиса", "работу сервиса", "работы сервиса")],
}
B_NOUN_RU = ["от чего зависит {nom}", "расскажи про {acc}", "короче расскажи про {acc}", "интересует вопрос по поводу {gen}", "хочу узнать про {acc}",
             "объясни по нормальному про {acc}", "объясни про {acc}", "мне непонятно что с {ins}", "что насчёт {gen}", "хотел бы разобраться с {ins}"]
B_NOUN_RU_ALL = {"от чего зависит {nom}": {"baggage", "prices", "cancel", "booking", "insurance"}}
INS_RU = {"вес багажа": "весом багажа", "килограммы багажа и ручной клади": "килограммами багажа и ручной клади", "норма ручной клади": "нормой ручной клади",
          "перевес чемодана": "перевесом чемодана", "багаж": "багажом", "вес чемодана": "весом чемодана", "провоз коляски и спортинвентаря": "провозом коляски и спортинвентаря",
          "медицинская страховка": "медицинской страховкой", "страховка": "страховкой", "трансфер из аэропорта": "трансфером из аэропорта", "состав пакета": "составом пакета",
          "то что входит в стоимость": "тем что входит в стоимость", "то что включено в цену": "тем что включено в цену", "точность цен": "точностью цен",
          "окончательные цены": "окончательными ценами", "актуальность цен": "актуальностью цен", "оплата тура": "оплатой тура", "оформление договора": "оформлением договора",
          "бронирование": "бронированием", "предоплата": "предоплатой", "срок загранпаспорта": "сроком загранпаспорта", "паспортные данные в заявке": "паспортными данными в заявке",
          "бета версия сервиса": "бета версией сервиса", "статус вашей компании": "статусом вашей компании", "турагентство или оператор": "турагентством или оператором",
          "рассрочка": "рассрочкой", "горящие туры": "горящими турами", "скидки и акции": "скидками и акциями", "безопасность данных": "безопасностью данных",
          "защита телефона и данных": "защитой телефона и данных", "возврат денег": "возвратом денег", "отмена тура": "отменой тура", "условия отмены": "условиями отмены",
          "ваш сервис": "вашим сервисом", "работа сервиса": "работой сервиса"}
B_CLAUSE_RU = {
    "baggage": ["за перевес багажа нужно доплачивать", "багаж входит в стоимость билета", "ручную кладь можно брать без доплаты", "коляску можно провезти бесплатно",
                "вес багажа зависит от авиакомпании"],
    "insurance": ["страховка не входит в цену", "трансфер из аэропорта нужно заказывать отдельно", "без медицинской страховки нельзя вылететь"],
    "included": ["в пакет входит и перелёт и отель", "питание включено в цену"],
    "prices": ["цены на сайте не окончательные", "цены потом могут вырасти", "цены берутся из реальных тарифов"],
    "booking": ["оплата идёт через менеджера", "на сайте нельзя оплатить картой", "договор подписывают после заявки"],
    "passport": ["паспорт нужен уже при заявке", "паспорт должен быть действителен шесть месяцев"],
    "beta": ["сервис пока в бета версии", "сайт ещё тестируется"],
    "agency": ["вы не настоящее турагентство", "бронирует менеджер, а не бот"],
    "installment": ["у вас бывает рассрочка", "горящие туры есть со скидкой"],
    "privacy": ["вам можно оставлять телефон без риска", "данные никому не передаются"],
    "cancel": ["деньги вернут если отменить тур", "за отмену берут штраф", "тур можно отменить без последствий"],
}
B_HOW_RU = {"baggage": ["считается багаж", "определяется вес ручной клади"], "booking": ["проходит оплата", "оформляется договор", "происходит бронирование"],
            "insurance": ["работает страховка", "организован трансфер"], "prices": ["формируются цены", "вы считаете стоимость"], "cancel": ["происходит возврат денег", "отменяют тур"],
            "how": ["работает ваш сервис", "устроен этот сайт", "пользоваться этим чатом"], "passport": ["проверяют срок паспорта"]}
B_CLAUSE_OPEN_RU = ["слушай а правда что {c}", "а правда что {c}", "короче {c} или нет", "не пойму {c} или как", "слушай, {c} вообще"]
B_HOW_OPEN_RU = ["объясни по нормальному как {c}", "объясни как {c}", "не понимаю как {c}", "расскажи как {c}", "хочу понять как {c}", "интересно как {c}"]

# KK / EN noun phrases (nom only)
KK_NP = {
    "baggage": ["багаж салмағы", "қол жүгінің нормасы", "чемодан салмағы", "артық салмақ", "жүк нормасы"],
    "insurance": ["медициналық сақтандыру", "сақтандыру", "әуежайдан трансфер"],
    "included": ["пакет құрамы", "бағаға не кіретіні"],
    "prices": ["бағалардың нақтылығы", "түпкілікті баға"],
    "booking": ["төлем жүйесі", "шарт жасау", "брондау тәртібі", "алдын ала төлем"],
    "passport": ["паспорт мерзімі", "өтінімдегі паспорт деректері"],
    "beta": ["бета нұсқа"],
    "agency": ["компания мәртебесі", "турагенттік пе оператор ма деген мәселе"],
    "installment": ["бөліп төлеу", "жеңілдіктер мен акциялар", "қызу турлар"],
    "privacy": ["деректер қауіпсіздігі", "телефон нөмірін қорғау"],
    "cancel": ["ақшаны қайтару", "турдан бас тарту", "бас тарту шарттары"],
    "about": ["сіздердің сервис"],
    "how": ["сервис жұмысы"],
}
B_NOUN_KK = ["{x} туралы айтып берші", "{x} жайлы түсіндіріп берші", "{x} неден байланысты", "{x} туралы білгім келеді", "мынау {x} деген не", "{x} туралы түсіндірші",
             "{x} қалай жұмыс істейді", "{x} жайында сұрағым бар"]
B_CLAUSE_KK = {
    "baggage": ["артық салмақ үшін қосымша төлейді екен", "багаж билет бағасына кіреді екен", "арбаны тегін алып өтуге болады екен"],
    "insurance": ["сақтандыру бағаға кірмейді екен", "трансферді бөлек тапсырыс беру керек екен"],
    "prices": ["бағалар түпкілікті емес екен", "бағалар кейін өсуі мүмкін екен"],
    "booking": ["төлем менеджер арқылы өтеді екен", "сайтта картамен төлеуге болмайды екен"],
    "cancel": ["бас тартсаң ақша қайтарады екен", "бас тартқаны үшін айыппұл алады екен"],
    "passport": ["паспорт мерзімі 6 ай болуы керек екен"],
    "beta": ["сервис әлі бета нұсқада екен"],
}
B_CLAUSE_OPEN_KK = ["рас па {c}", "әлде {c}", "мына {c} деген рас па"]
B_HOW_KK = {"booking": ["төлем жүреді", "шарт жасалады"], "insurance": ["сақтандыру жұмыс істейді"], "how": ["бұл сервис жұмыс істейді", "бұл сайт жұмыс істейді"],
            "prices": ["бағалар құралады"], "baggage": ["багаж есептеледі"], "cancel": ["ақша қайтарылады"]}

EN_NP = {
    "baggage": ["baggage allowance", "carry-on weight", "overweight fees", "the luggage limit", "stroller and sports gear on the plane"],
    "insurance": ["medical insurance", "airport transfer", "travel insurance"],
    "included": ["what the package includes", "what is in the price"],
    "prices": ["price accuracy", "the final price", "where prices come from"],
    "booking": ["the payment process", "the contract", "booking", "the prepayment"],
    "passport": ["passport validity", "passport details in the request"],
    "beta": ["the beta status"],
    "agency": ["your company status", "agency versus operator"],
    "installment": ["installments", "hot tours", "discounts and promotions"],
    "privacy": ["data privacy", "leaving my phone number"],
    "cancel": ["refunds", "cancellation", "cancellation terms"],
    "about": ["your service"],
    "how": ["how the site works"],
}
B_NOUN_EN = ["tell me about {x}", "what does {x} depend on", "explain {x} to me", "i wonder about {x}", "can you explain {x}", "i want to understand {x}", "i'd like to know about {x}",
             "so what about {x}", "why is {x} like that"]
B_CLAUSE_EN = {
    "baggage": ["overweight baggage costs extra", "baggage is included in the ticket", "a stroller flies for free"],
    "insurance": ["insurance is not in the price", "the airport transfer is booked separately"],
    "prices": ["the prices are not final", "prices can go up later"],
    "booking": ["payment goes through a manager", "you cannot pay by card on the site"],
    "cancel": ["you get a refund if you cancel", "cancelling costs a fee"],
    "passport": ["the passport must be valid for six months"],
    "beta": ["the service is still in beta"],
}
B_CLAUSE_OPEN_EN = ["is it true that {c}", "i heard that {c}", "so {c} right", "what if {c}"]
B_HOW_EN = {"booking": ["does the payment work", "is the contract made"], "insurance": ["does the insurance work"], "how": ["does your service work", "does this site work"],
            "prices": ["are the prices calculated"], "baggage": ["is baggage counted"], "cancel": ["does a refund work"]}
B_HOW_OPEN_EN = ["how {c}", "explain how {c}", "i don't get how {c}", "tell me how {c}"]
B_HOW_OPEN_KK = ["мынау қалай жұмыс істейді, түсіндіріп берші, қалай {c}", "қалай {c} түсіндірші", "қалай {c} білгім келеді"]

B_KEY = {"insurance": "insurance", "included": "included", "prices": "prices", "booking": "booking", "passport": "passport", "beta": "beta", "agency": "agency",
         "installment": "installment", "privacy": "privacy", "cancel": "cancel", "about": "about", "how": "how", "baggage": "baggage"}
# topics whose answer text may be led by a neighbouring topic when the phrase is ambiguous
B_ALSO = {"prices": ("prices", "price"), "booking": ("booking", "installment", "cancel"), "cancel": ("cancel", "booking"), "included": ("included", "prices", "meal"),
          "insurance": ("insurance", "included"), "agency": ("agency", "about"), "about": ("about", "how"), "how": ("how", "about"),
          "privacy": ("privacy",), "passport": ("passport",), "installment": ("installment",), "baggage": ("baggage",), "beta": ("beta",)}
B_WEIGHTS = {"baggage": 9, "insurance": 5, "included": 3, "prices": 5, "booking": 6, "passport": 3, "beta": 2, "agency": 2, "installment": 3, "privacy": 3, "cancel": 4, "about": 1, "how": 3}


def sec_b(rng: random.Random, lang: str):
    topic = rng.choices(list(B_WEIGHTS), weights=list(B_WEIGHTS.values()))[0]
    mode = rng.choice(["np", "np", "clause", "how"])
    text = ""
    if lang == "ru":
        if mode == "clause" and topic in B_CLAUSE_RU:
            text = rng.choice(B_CLAUSE_OPEN_RU).format(c=rng.choice(B_CLAUSE_RU[topic]))
        elif mode == "how" and topic in B_HOW_RU:
            text = rng.choice(B_HOW_OPEN_RU).format(c=rng.choice(B_HOW_RU[topic]))
        else:
            nom, acc, gen = rng.choice(NP[topic])
            ops = [o for o in B_NOUN_RU if o not in B_NOUN_RU_ALL or topic in B_NOUN_RU_ALL[o]]
            text = rng.choice(ops).format(nom=nom, acc=acc, gen=gen, ins=INS_RU[nom])
    elif lang == "kk":
        if mode == "clause" and topic in B_CLAUSE_KK:
            text = rng.choice(B_CLAUSE_OPEN_KK).format(c=rng.choice(B_CLAUSE_KK[topic]))
        elif mode == "how" and topic in B_HOW_KK:
            text = rng.choice(B_HOW_OPEN_KK).format(c=rng.choice(B_HOW_KK[topic]))
        else:
            text = rng.choice(B_NOUN_KK).format(x=rng.choice(KK_NP[topic]))
    else:
        if mode == "clause" and topic in B_CLAUSE_EN:
            text = rng.choice(B_CLAUSE_OPEN_EN).format(c=rng.choice(B_CLAUSE_EN[topic]))
        elif mode == "how" and topic in B_HOW_EN:
            text = rng.choice(B_HOW_OPEN_EN).format(c=rng.choice(B_HOW_EN[topic]))
        else:
            text = rng.choice(B_NOUN_EN).format(x=rng.choice(EN_NP[topic]))
    text = dress(rng, lang, text, qmark=False)
    topics = B_ALSO[topic]
    if lang == "kk" and "қалай жұмыс" in text:                 # «… қалай жұмыс істейді» is also the generic «how does it work» question
        topics = tuple(dict.fromkeys(topics + ("how",)))
    a = ans(lang, *topics) if len(topics) > 1 else ans(lang, topic)
    return [text], [a]


# ══════════════════════════════════════════════════════════════════════════════
# SECTION C — indirect questions about the tour conditions
# ══════════════════════════════════════════════════════════════════════════════
C_BANK = {
    "ru": [
        ("я лечу с маленьким ребёнком, коляску можно взять в самолёт", ("baggage",)),
        ("а если у меня будет перевес чемодана, что делать", ("baggage",)),
        ("мы хотим взять с собой лыжи, это можно", ("baggage",)),
        ("я везу сноуборд и велосипед, как с багажом", ("baggage",)),
        ("можно ли взять серфборд в самолёт и сколько это стоит", ("baggage",)),
        ("моя ручная кладь тяжелее восьми килограмм, это проблема", ("baggage",)),
        ("а сколько килограмм багажа на человека и на ребёнка", ("baggage",)),
        ("а в аэропорту нас кто-нибудь встретит или самим добираться до отеля", ("insurance", "included")),
        ("без медицинской страховки меня вообще выпустят из страны", ("insurance", "visa")),
        ("страховку мне надо оформлять самому или вы её добавите", ("insurance", "included")),
        ("а если я передумаю после заявки, деньги вернут", ("cancel", "booking")),
        ("что будет если я отменю поездку за неделю до вылета", ("cancel",)),
        ("мне нужно перенести даты, это возможно", ("cancel", "booking")),
        ("у меня паспорт заканчивается через пять месяцев, ничего страшного", ("passport", "visa")),
        ("надо ли мне сразу загранпаспорт показывать при заявке", ("passport",)),
        ("а оплатить можно картой прямо на сайте", ("booking", "prices")),
        ("как вообще у вас происходит оплата и подписание договора", ("booking",)),
        ("это точно рабочий сайт или бета какая-нибудь", ("beta",)),
        ("а откуда у вас вообще цены берутся", ("prices", "price")),
        ("почему на сайте цена одна, а менеджер назовёт другую", ("prices", "price")),
        ("мне нужна рассрочка, у вас такое бывает", ("installment",)),
        ("а скидку для семьи можно получить", ("installment",)),
        ("а вы за мои данные отвечаете, не передадите никому", ("privacy",)),
        ("а кто такой менеджер, он живой человек", ("how", "agency", "about")),
        ("что будет после того как я нажму на кнопку заявки", ("booking", "how")),
        ("сколько можно везти вещей с собой в отпуск", ("baggage",)),
        ("в отпуск с коляской и огромным чемоданом, не возьмут же доплату", ("baggage",)),
        ("а детям положен отдельный багаж", ("baggage",)),
        ("с котом можно лететь, как с багажом", ("baggage",)),
        ("шенген для казахстанцев получают заранее или на границе", ("visa",)),
    ],
    "kk": [
        ("кішкентай баламен ұшамын, арбаны ұшаққа алуға бола ма", ("baggage",)),
        ("чемодан артық салмақ болып шықса не істеймін", ("baggage",)),
        ("шаңғы алып ұшқым келеді, бұған болады ма", ("baggage",)),
        ("қол жүгім сегіз келіден ауыр болса, бұл мәселе ме", ("baggage",)),
        ("әуежайда бізді біреу қарсы алады ма әлде өзіміз барамыз ба", ("insurance", "included")),
        ("медициналық сақтандыруды өзім рәсімдеуім керек пе әлде сіздер қосасыздар ма", ("insurance", "included")),
        ("өтінімнен кейін ойымды өзгертсем, ақшамды қайтарады ма", ("cancel", "booking")),
        ("турды бас тартсам не болады", ("cancel",)),
        ("паспортымның мерзімі бес айдан кейін бітеді, бұл қауіпті ме", ("passport", "visa")),
        ("өтінім қалдырғанда паспортты бірден көрсету керек пе", ("passport",)),
        ("картамен сайтта төлеуге бола ма", ("booking", "prices")),
        ("бағалар қайдан алынады, олар нақты ма", ("prices", "price")),
        ("бұл сайт жұмыс істейтін нұсқа ма әлде бета ма", ("beta",)),
        ("бөліп төлеу мүмкіндігі бар ма", ("installment",)),
        ("менің телефонымды басқаларға бермейсіздер ме", ("privacy",)),
        ("менеджер деген кім, ол нақты адам ба", ("how", "agency", "about")),
        ("өтінім батырмасын бассам не болады", ("booking", "how")),
        ("демалысқа қанша зат алып кетуге болады", ("baggage",)),
        ("балаларға бөлек багаж беріле ме", ("baggage",)),
        ("шенген визасын алдын ала аламыз ба", ("visa",)),
    ],
    "en": [
        ("i am travelling with a baby, can i take a stroller on the plane", ("baggage",)),
        ("what happens if my suitcase is overweight", ("baggage",)),
        ("we want to bring skis, is that allowed", ("baggage",)),
        ("my hand luggage is heavier than eight kilos, is that a problem", ("baggage",)),
        ("will someone meet us at the airport or do we get to the hotel ourselves", ("insurance", "included")),
        ("do i have to arrange medical insurance myself or do you add it", ("insurance", "included")),
        ("if i change my mind after the request, do i get my money back", ("cancel", "booking")),
        ("what happens if i cancel a week before departure", ("cancel",)),
        ("my passport expires in five months, is that okay", ("passport", "visa")),
        ("do i have to show my passport when i leave a request", ("passport",)),
        ("can i pay by card right on the site", ("booking", "prices")),
        ("where do your prices actually come from", ("prices", "price")),
        ("is this a working site or just some beta", ("beta",)),
        ("do you have anything like installments", ("installment",)),
        ("will you pass my phone number to anyone", ("privacy",)),
        ("who is the manager, is it a real person", ("how", "agency", "about")),
        ("what happens after i press the request button", ("booking", "how")),
        ("how much stuff can i take on holiday", ("baggage",)),
        ("do children get a separate baggage allowance", ("baggage",)),
        ("do kazakhstan citizens get a schengen visa in advance or at the border", ("visa",)),
    ],
}


def sec_c(rng: random.Random, lang: str):
    phrase, topics = rng.choice(C_BANK[lang])
    text = dress(rng, lang, phrase, qmark=rng.choice([True, None, False]))
    return [text], [ans(lang, *topics)]


# ══════════════════════════════════════════════════════════════════════════════
# SECTION D — multi-turn live dialogues
# ══════════════════════════════════════════════════════════════════════════════
MATH = {
    "ru": ["сколько будет 2+2", "сколько будет 3+4", "чему равно 5+5", "посчитай 12+7", "2+2=?", "а сколько будет 7+1", "сколько будет 2 + 2", "2+2 сколько", "а 6+3 сколько",
           "сколько будет 9+9", "посчитай мне 4+4", "чему равно 3+5"],
    "kk": ["2+2 неше болады", "3+4 қанша болады", "5+5 неше болады", "2+2=?", "7+1 қанша болады", "6+3 неше болады"],
    "en": ["what is 2+2", "what's 3+4", "calculate 5+5", "what is 7+1", "2+2=?", "what is 6+3", "what's 9+9"],
}
JOKES = {
    "ru": ["расскажи анекдот", "кто президент США", "дай рецепт борща", "какой курс биткоина", "напиши стих про море", "кто выиграл вчера в футбол"],
    "kk": ["әзіл айтшы", "өлең жазып берші", "рецепт бер", "биткоин бағамы қандай"],
    "en": ["tell me a joke", "who is the president", "give me a recipe for pasta", "what is the bitcoin price"],
}
SERVICE_Q = {  # (topic keys for the assertion, {lang: [questions]})
    "baggage": ("baggage", {"ru": ["от чего зависит килограмы багажа и ручной клади", "а сколько кг багажа можно", "какой вес ручной клади", "а перевес багажа как считают", "можно ли с коляской"],
                            "kk": ["багаж салмағы неден байланысты", "қол жүгіне қанша кг болады", "артық салмақ қалай есептеледі"],
                            "en": ["what does the baggage allowance depend on", "how many kilos of luggage can i take", "what about overweight fees"]}),
    "insurance": ("insurance", {"ru": ["а страховка входит", "трансфер в аэропорту есть", "медицинскую страховку надо отдельно"],
                                "kk": ["сақтандыру кіре ме", "әуежайдан трансфер бар ма"], "en": ["is insurance included", "is there an airport transfer"]}),
    "booking": ("booking", {"ru": ["как оплатить тур", "как проходит оформление договора", "оплата через каспи возможна"], "kk": ["төлем қалай жүреді", "шартты қалай рәсімдейді"],
                            "en": ["how does the payment work", "how is the contract made"]}),
    "passport": ("passport", {"ru": ["какой срок паспорта нужен", "паспорт при заявке нужен"], "kk": ["паспорт мерзімі қанша болу керек"], "en": ["how long must my passport be valid"]}),
    "prices": ("prices", {"ru": ["цены точные или примерные", "откуда у вас цены"], "kk": ["бағалар нақты ма"], "en": ["are the prices exact"]}),
    "cancel": ("cancel", {"ru": ["а если передумаю, деньги вернут", "можно отменить тур"], "kk": ["бас тартсам ақша қайтады ма"], "en": ["can i get a refund if i cancel"]}),
}
SERVICE_ALSO = {"booking": ("booking", "installment"), "prices": ("prices", "price"), "cancel": ("cancel", "booking"), "insurance": ("insurance", "included")}
VISA_Q = {"ru": ["нужна ли виза в шенгенскую зону", "шенген нужен казахстанцам"], "kk": ["шенген визасы керек пе"], "en": ["do i need a schengen visa"]}
NO_STUB_FALLBACK = {"ru": ["почему так дорого", "а почему так", "как это вообще понять"], "kk": ["неге бұлай қымбат", "бұл қалай болады"], "en": ["why is it so expensive", "how does this happen"]}


def want(lang: str, key: str, rng: random.Random):
    k = rng.choice(KEYS)
    ru_to, kk_to, en_to = g1.to_("ru", k), g1.to_("kk", k), g1.to_("en", k)
    return k, {"ru": f"хочу {ru_to}", "kk": f"{kk_to} барғым келеді", "en": f"I want to go {en_to}"}[lang]


KEYS = g1.KEYS


def party_text(lang: str, adults: int, nights: int) -> str:
    return {"ru": f"{adults} взрослых, {nights} ночей", "kk": f"{adults} ересек, {nights} түн", "en": f"{adults} adults, {nights} nights"}[lang]


def sec_d(rng: random.Random, lang: str):
    pat = rng.choices(["math_after_country", "math_after_party", "baggage_in_flow", "visa_then_choose", "joke_between", "services_chain", "stub_guard", "country_math_country", "typos_flow"],
                      weights=[4, 4, 4, 3, 3, 3, 1, 2, 3])[0]
    k, t_country = want(lang, "country", rng)
    adults = rng.choice([2, 3, 4])
    nights = rng.choice([7, 10, 14])
    if pat == "math_after_country":
        t1 = dress(rng, lang, t_country, qmark=False)
        t2 = dress(rng, lang, rng.choice(MATH[lang]), qmark=None)
        return [t1, t2], [A(slots={"destination_country": k}), A(first_any=TOURISH[lang], slots={"destination_country": k}, slots_null=["adults", "children"], cards="none", forbid=STUB)]
    if pat == "math_after_party":
        t1 = f"{t_country}, {party_text(lang, adults, nights)}"
        t2 = dress(rng, lang, rng.choice(MATH[lang]), qmark=None)
        return [t1, t2], [A(slots={"destination_country": k, "adults": adults, "nights": nights}),
                          A(first_any=TOURISH[lang], slots={"destination_country": k, "adults": adults, "nights": nights}, slots_null=["children"], forbid=STUB)]
    if pat == "baggage_in_flow":
        t1 = dress(rng, lang, t_country, qmark=False)
        q = rng.choice(SERVICE_Q["baggage"][1][lang])
        t2 = dress(rng, lang, q, qmark=rng.choice([None, False]))
        t3 = f"{party_text(lang, adults, nights)}"
        return [t1, t2, t3], [A(slots={"destination_country": k}), A(first_any=KW["baggage"][lang], slots={"destination_country": k}, cards="none", forbid=STUB),
                              A(slots={"destination_country": k, "adults": adults, "nights": nights})]
    if pat == "visa_then_choose":
        t1 = dress(rng, lang, rng.choice(VISA_Q[lang]), qmark=rng.choice([True, False]))
        t2 = t_country
        q = rng.choice(SERVICE_Q["baggage"][1][lang])
        t3 = dress(rng, lang, q, qmark=False)
        return [t1, t2, t3], [A(first_any=KW["visa"][lang], cards="none", forbid=STUB, slots_null=["destination_country"]), A(slots={"destination_country": k}),
                              A(first_any=KW["baggage"][lang], slots={"destination_country": k}, cards="none", forbid=STUB)]
    if pat == "joke_between":
        t1 = dress(rng, lang, t_country, qmark=False)
        t2 = dress(rng, lang, rng.choice(JOKES[lang]), qmark=None)
        t3 = party_text(lang, adults, nights)
        return [t1, t2, t3], [A(slots={"destination_country": k}), A(first_any=TOURISH[lang], slots={"destination_country": k}, cards="none", forbid=STUB),
                              A(slots={"destination_country": k, "adults": adults, "nights": nights})]
    if pat == "services_chain":
        keys = rng.sample(list(SERVICE_Q), 3)
        turns, asserts = [], []
        for key in keys:
            topic, bank = SERVICE_Q[key]
            turns.append(dress(rng, lang, rng.choice(bank[lang]), qmark=rng.choice([None, False, True])))
            tp = SERVICE_ALSO.get(key, (key,))
            asserts.append(ans(lang, *tp) | {"slots_null": ["destination_country", "adults", "children", "nights"]})
        return turns, asserts
    if pat == "stub_guard":
        t1 = dress(rng, lang, rng.choice(NO_STUB_FALLBACK[lang]), qmark=False)
        return [t1], [A(cards="none", forbid=STUB, slots_null=["destination_country", "adults", "children"])]
    if pat == "country_math_country":
        k2 = rng.choice([x for x in KEYS if x != k])
        t1 = dress(rng, lang, t_country, qmark=False)
        t2 = rng.choice(MATH[lang])
        t3 = {"ru": f"нет, лучше {g1.to_('ru', k2)}", "kk": f"жоқ, {g1.to_('kk', k2)} барайық", "en": f"no, let's go {g1.to_('en', k2)} instead"}[lang]
        return [t1, t2, t3], [A(slots={"destination_country": k}), A(first_any=TOURISH[lang], slots={"destination_country": k}, forbid=STUB, cards="none"),
                              A(slots={"destination_country": k2})]
    # typos_flow: a typo-ridden country request, a service question and a family detail
    typo = {"ru": [("хочу в турцыю", "Turkey"), ("хочу в таиланд", "Thailand"), ("в египет хочу", "Egypt"), ("в дубай хотим", "UAE"), ("хотим в чехию", "Czechia")],
            "kk": [("Түркияға барғым келеді", "Turkey"), ("Дубайға ұшқым келеді", "UAE"), ("Тайландқа барсақ", "Thailand")],
            "en": [("wanna go to turkey", "Turkey"), ("i want thailnd", "Thailand"), ("egipt trip pls", "Egypt")]}[lang]
    ttxt, tk = rng.choice(typo)
    bq = rng.choice(SERVICE_Q["baggage"][1][lang])
    return [ttxt, dress(rng, lang, bq, qmark=False), f"{adults} {'взрослых' if lang == 'ru' else 'ересек' if lang == 'kk' else 'adults'}"], [
        A(slots={"destination_country": tk}), A(first_any=KW["baggage"][lang], slots={"destination_country": tk}, cards="none", forbid=STUB),
        A(slots={"destination_country": tk, "adults": adults})]


GENERATORS = {"A": sec_a, "B": sec_b, "C": sec_c, "D": sec_d}


def build(seed: int = 2000) -> list[dict]:
    rng = random.Random(seed)
    out: list[dict] = []
    seen: set[tuple] = set()
    for key, name, total, n_ru, n_kk, n_en in SECTIONS:
        for lang, need in (("ru", n_ru), ("kk", n_kk), ("en", n_en)):
            made, attempts = 0, 0
            while made < need:
                attempts += 1
                if attempts > 50_000:
                    raise SystemExit(f"section {key} {name} [{lang}]: cannot make {need} unique dialogues (got {made})")
                turns, asserts = GENERATORS[key](rng, lang)
                uniq = (lang, tuple(turns))
                if uniq in seen:
                    continue
                seen.add(uniq)
                made += 1
                out.append({"id": f"n{len(out) + 1:04d}", "category": f"{key}_{name}", "lang": lang, "turns": turns, "assertions": asserts})
    assert len(out) == 1000
    return out


def main() -> None:
    import argparse
    ap = argparse.ArgumentParser(description="Generate the Round-2 natural-language corpus (default seed = the committed dataset).")
    ap.add_argument("--seed", type=int, default=2000)
    ap.add_argument("--out", default=str(OUT))
    args = ap.parse_args()
    rows = build(args.seed)
    out = Path(args.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    with out.open("w", encoding="utf-8") as f:
        for r in rows:
            f.write(json.dumps(r, ensure_ascii=False) + "\n")
    by: dict[str, int] = {}
    for r in rows:
        by[r["lang"]] = by.get(r["lang"], 0) + 1
    print(f"wrote {len(rows)} dialogues to {out}  {by}")


if __name__ == "__main__":
    sys.exit(main())
