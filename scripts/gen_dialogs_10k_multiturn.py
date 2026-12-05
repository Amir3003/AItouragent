"""Deterministic generator of the ROUND 3 corpus: 10 000 «crooked» multi-turn WhatsApp / Instagram style dialogues.

    python scripts/gen_dialogs_10k_multiturn.py                 # tests/data/synthetic_10k_multiturn.jsonl (seed 3000)
    python scripts/gen_dialogs_10k_multiturn.py --seed 777 --total 2000 --out /tmp/fresh.jsonl   # an independent fresh set

A live guest almost never gives all the parameters in one message. This generator simulates one: it opens from afar, ignores the
bot's questionnaire and asks counter-questions, gives the parameters one piece at a time, changes the country / the party / the month /
the nights / the budget on the fly, throws in jokes and arithmetic, types without «?» and with typos in RU / KK / EN — and in the END
of every dialogue the bot must still show valid hotel cards for the ACCUMULATED parameters.

Exactly 10 000 unique dialogues (6 000 RU / 2 500 KK / 1 500 EN), 4–8 guest turns each, in 8 behaviour scenarios:
  01 evasive_asker        1800  a counter-question instead of an answer at (almost) every step, parameters one piece per 2 turns
  02 country_switch       1500  country A → price / visa question → «не, давай лучше B» → dates + party → cards of B only
  03 floating_party       1400  «вдвоём» → «а ещё ребёнок 4 года» → «нет, без детей» / «плюс ещё один взрослый, итого трое» → cards rebuilt
  04 budget_haggling      1400  unreal budget → raised to «7-9млн на всех» / «1500$ на одного» → «на недельку» → «лучше на 10 ночей»
  05 advisor_to_tour      1300  «куда на море» (no invented month) → «в апреле» → picks a resort → origin + budget → cards
  06 exotic_to_analog      900  Japan / Qatar / Brazil / Hainan → polite refusal with analogues → agrees on a catalogue country → cards
  07 offtopic_mid          900  a joke / «2+2» / weather / politics / greeting in the middle: slots must survive, the guest finishes
  08 dirty_colloquial      800  case forms, typos, no punctuation, KK constructions («екеуміз», «баламен», «бөліп төлеу бар ма»), KK→RU switch

The expectations are written from the PRODUCT RULES (what is accumulated, which visa class a country has, what a package includes), never
copied from the replies. Per-turn assertion keys are those of train_eval_1000.py (first_any, any, all, forbid, cards, slots, slots_null)
plus `match` (checked on the hotel cards: country / nights / adults / children / children_ages + names that must NOT appear in the reply).
"""

from __future__ import annotations

import argparse
import json
import random
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from agents import textnorm as _textnorm  # noqa: E402  (a typo shared by two known words is not generated: nobody could repair it)
import gen_dialogs_1000 as g1  # noqa: E402  (reference tables: countries, visa classes, cities, unsupported countries)
import gen_dialogs_v2_natural as g2  # noqa: E402  (answer keywords per service topic)

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "tests" / "data" / "synthetic_10k_multiturn.jsonl"
SEED = 3000

#            name                  total  ru    kk    en
SCENARIOS = [("01_evasive_asker",       1800, 1080, 450, 270),
             ("02_country_switch",      1500, 900, 375, 225),
             ("03_floating_party",      1400, 840, 350, 210),
             ("04_budget_haggling",     1400, 840, 350, 210),
             ("05_advisor_to_tour",     1300, 780, 325, 195),
             ("06_exotic_to_analog",     900, 540, 225, 135),
             ("07_offtopic_mid",         900, 540, 225, 135),
             ("08_dirty_colloquial",     800, 480, 200, 120)]
assert sum(s[1] for s in SCENARIOS) == 10000 and sum(s[2] for s in SCENARIOS) == 6000
assert sum(s[3] for s in SCENARIOS) == 2500 and sum(s[4] for s in SCENARIOS) == 1500

C = g1.C
KEYS = list(C)
CHEAP = ["Turkey", "Egypt", "UAE", "Thailand", "Vietnam", "Georgia", "Indonesia", "Montenegro", "Greece", "Cyprus"]
BEACH = ["Turkey", "Egypt", "UAE", "Thailand", "Vietnam", "Indonesia", "Greece", "Cyprus", "Montenegro", "Spain", "Maldives", "Sri Lanka"]
CITIES = {"ru": ["Пхукет", "Фукуок", "Дананг", "Бали", "Анталья", "Дубай", "Крит", "Родос", "Будва", "Батуми", "Лимассол"],
          "en": ["Phuket", "Phu Quoc", "Da Nang", "Bali", "Antalya", "Dubai", "Crete", "Rhodes", "Budva", "Batumi", "Limassol"]}
CITY_RU2I = {c: i for i, c in enumerate(CITIES["ru"])}
ORIGIN = {"Almaty": ("Алматы", "Алматы", "Алматыдан", "Almaty"), "Astana": ("Астаны", "Астана", "Астанадан", "Astana"),
          "Shymkent": ("Шымкента", "Шымкент", "Шымкенттен", "Shymkent")}
STUB = g2.STUB
ENTOUR = {"ru": ["тур"], "kk": ["тур"], "en": ["tour"]}

# ── small language helpers ────────────────────────────────────────────────────
MON_RU = g1.MONTHS_PREP
MON_KK = g1.MONTHS_KK_IN
MON_EN = g1.MONTHS_EN
RU_NUM = {1: "один", 2: "двое", 3: "трое", 4: "четверо"}
KK_NUM = {1: "жалғыз", 2: "екеу", 3: "үшеу", 4: "төртеу"}
EN_NUM = {1: "one", 2: "two", 3: "three", 4: "four"}


def ru_year(x: int) -> str:
    return "год" if x % 10 == 1 and x % 100 != 11 else "года" if x % 10 in (2, 3, 4) and x % 100 not in (12, 13, 14) else "лет"


def to_(L: str, key: str) -> str:
    return g1.to_(L, key)


def nm(L: str, key: str) -> str:
    return g1.names(L, key)


def cap(s: str) -> str:
    return s[:1].upper() + s[1:]


def pick(rng: random.Random, seq):
    return seq[rng.randrange(len(seq))]


def mess(rng: random.Random, s: str, p: float) -> str:
    """Typos on words of >= 6 letters: drop / swap / double one inner letter (never touches digits)."""
    out = []
    for w in s.split(" "):
        if len(w) >= 6 and w.isalpha() and rng.random() < p:
            i = rng.randrange(1, len(w) - 2)
            kind = rng.randrange(3)
            typo = w[:i] + w[i + 1:] if kind == 0 else w[:i] + w[i + 1] + w[i] + w[i + 2:] if kind == 1 else w[:i] + w[i] + w[i:]
            # a typo that two different known words share («баалар» = балалар / бағалар) cannot be repaired by anyone — a human would ask again; keep the word
            if w.lower() in _textnorm._known() and _textnorm.fix_token(typo).lower() != w.lower():
                typo = w
            w = typo
        out.append(w)
    return " ".join(out)


# ═════════════════════════════════════════════════════════════════════════════
# phrase banks:  BANK[name][lang] -> list of templates
# ═════════════════════════════════════════════════════════════════════════════
B_COUNTRY = {
    "ru": ["{to}", "хотим {to}", "давайте {to}", "а может {to}", "{to} наверное", "думаем {to}", "поедем {to}", "тогда {to}", "{to} хотим", "ну давай {to}", "интересует {to}"],
    "kk": ["{to} барамыз", "{to} барғымыз келеді", "{to} қарайық", "{to} барайық", "онда {to}", "{to} болсын", "{to} кетейік деп отырмыз"],
    "en": ["let's do {n}", "maybe {n}", "we are thinking about {n}", "how about {n}", "{n} sounds good", "I want to go to {n}", "then {n}", "{n} please"]}
B_SWITCH = {
    "ru": ["не, давай лучше {to}", "нет, {old} дорого, давай {to}", "ой, передумали, лучше {to}", "а знаешь, лучше {to}", "не хочу {old}, давайте {to}", "отмена, едем {to}",
           "не {old} не надо, давай {to}", "всё-таки {to}"],
    "kk": ["жоқ, {to} барайық", "{old} қымбат екен, {to} барсақ", "ой, ойымыз өзгерді, {to} барайық", "{old} емес, {to} барамыз", "жоқ, {to} қарайық"],
    "en": ["no, let's go to {n} instead", "{old} is too expensive, let's do {n}", "oh we changed our mind, {n} please", "actually {n} would be better", "scrap {old}, we take {n}"]}
B_MONTH = {
    "ru": ["в {m}", "{m} хотим", "полетим в {m}", "где-то в {m}", "в {m} получится", "хотим в {m}"],
    "kk": ["{m} барамыз", "{m}", "{m} ұшқымыз келеді", "шамамен {m}"],
    "en": ["in {m}", "{m} works for us", "we fly in {m}", "sometime in {m}"]}
B_MONTH_CHANGE = {
    "ru": ["давай не в {old}, а в {new}", "перенесём на {new}", "а можно лучше в {new}", "нет, в {new} удобнее"],
    "kk": ["{new} болсын", "жоқ, {new} барайық", "{new} ұшсақ қалай"],
    "en": ["let's move it to {new}", "no, {new} is better", "actually in {new}"]}
B_NIGHTS = {
    "ru": ["на {n} ночей", "ночей {n}", "{n} ночей хотим", "на {n} ночей хватит"],
    "kk": ["{n} түнге", "{n} түн", "{n} түнге барамыз"],
    "en": ["for {n} nights", "{n} nights", "{n} nights is fine"]}
B_NIGHTS_CHANGE = {
    "ru": ["лучше на {n} ночей", "давайте на {n} ночей", "нет, на {n} ночей", "а можно на {n} ночей"],
    "kk": ["жоқ, {n} түнге болсын", "{n} түнге өзгертейік", "{n} түнге болса жақсы"],
    "en": ["make it {n} nights instead", "actually {n} nights", "no, {n} nights please"]}
B_WEEK = {"ru": ["на недельку", "на неделю", "на неделю хотим"], "kk": ["бір аптаға", "бір апта"], "en": ["for a week", "a week"]}
B_TWOWEEKS = {"ru": ["на две недели", "недели на две"], "kk": ["екі аптаға", "екі апта"], "en": ["for two weeks", "two weeks"]}
B_ORIGIN = {"ru": ["из {o}", "вылет из {o}", "летим из {o}"], "kk": ["{o} ұшамыз", "{o} ұшу"], "en": ["from {o}", "flying from {o}"]}

# party:  (adults, ages) -> templates
PARTY_ADULTS = {
    "ru": {1: ["я один", "еду одна", "один взрослый", "1 взрослый", "я один лечу"], 2: ["нас двое", "вдвоём", "едем вдвоём", "я и жена", "мы с мужем", "двое взрослых", "2 взрослых", "нас двое взрослых"],
           3: ["нас трое", "втроём", "трое взрослых", "3 взрослых", "нас трое взрослых"], 4: ["нас четверо", "вчетвером", "4 взрослых", "четверо взрослых"]},
    "kk": {1: ["мен жалғызбын", "жалғыз барамын", "бір ересек"], 2: ["екеуміз", "екі ересек", "екеуміз барамыз", "жұбайыммен екеуміз"],
           3: ["біз үшеуміз", "үш ересек", "үшеуміз барамыз"], 4: ["біз төртеуміз", "төрт ересек", "төртеуміз"]},
    "en": {1: ["just me", "solo trip", "1 adult", "I am travelling alone"], 2: ["two of us", "just the two of us", "me and my wife", "2 adults", "we are a couple"],
           3: ["three of us", "3 adults", "there are three of us"], 4: ["four of us", "4 adults", "a group of four"]}}
PARTY_KID = {  # {x} age, {y} ru «год/года/лет»
    "ru": {1: ["я с ребёнком {x} {y}", "один взрослый и ребёнок {x} {y}"],
           2: ["двое взрослых и ребёнок {x} {y}", "мы с женой и ребёнок {x} {y}", "нас двое и ребёнок {x} {y}", "вдвоём с ребёнком {x} {y}", "2 взрослых и 1 ребёнок {x} {y}"],
           3: ["трое взрослых и ребёнок {x} {y}", "нас трое и ребёнок {x} {y}", "3 взрослых и ребёнок {x} {y}"], 4: ["четверо взрослых и ребёнок {x} {y}", "4 взрослых и ребёнок {x} {y}"]},
    "kk": {1: ["мен және {x} жастағы бала"], 2: ["екі ересек және {x} жастағы бала", "екеуміз және {x} жастағы баламыз"], 3: ["үш ересек және {x} жастағы бала"], 4: ["төрт ересек және {x} жастағы бала"]},
    "en": {1: ["me and a {x} year old kid"], 2: ["2 adults and a {x} year old child", "two of us plus a {x} year old"], 3: ["3 adults and a {x} year old child"], 4: ["4 adults and a {x} year old child"]}}
B_ADD_CHILD = {
    "ru": ["а ещё ребёнок {x} {y}", "ой, ещё с нами ребёнок {x} {y}", "а ещё ребёнка {x} {y} берём", "ещё ребёнок {x} {y}"],
    "kk": ["тағы {x} жастағы бала бар", "ал {x} жастағы баламен барамыз", "баламыз да бар, {x} жаста"],
    "en": ["and also a {x} year old child", "oh and we are bringing a {x} year old kid", "plus a kid, {x} years old"]}
B_NO_KIDS = {"ru": ["нет, без детей", "ой, дети не едут", "нет, детей не будет"], "kk": ["жоқ, балаларсыз барамыз", "балалар бармайды"], "en": ["no kids actually", "no, without children", "the kids are not coming"]}
B_PLUS_ADULT = {
    "ru": ["плюс ещё один взрослый, итого {w}", "с нами ещё один взрослый, всего {w}", "ещё один взрослый едет, итого {w}"],
    "kk": ["тағы бір ересек қосылады, барлығы {w}"], "en": ["plus one more adult, {n} in total", "one more adult joins, {n} in total"]}
B_REPLACE = {
    "ru": ["ой, нас не {w1}, а {w2} + ребёнок {x} {y}", "ошиблись, нас не {w1}, а {w2}, и ребёнок {x} {y}"],
    "kk": ["біз {w1} емес, {w2} болдық, және {x} жастағы бала бар"], "en": ["oh wait, not {n1} but {n2} of us plus a {x} year old"]}
B_MINUS = {
    "ru": {1: ["ой, я один поеду"], 2: ["нас теперь двое"], 3: ["нас теперь трое"]}, "kk": {1: ["мен жалғыз барамын"], 2: ["енді екеуміз ғана"], 3: ["енді үшеуміз ғана"]},
    "en": {1: ["I will go alone"], 2: ["now it is just two of us"], 3: ["now there are three of us"]}}

# budget
B_BMAX = {"ru": ["бюджет {M} млн", "до {M} млн", "в пределах {M} млн", "{M} млн максимум", "бюджет {M} млн на всех"],
          "kk": ["бюджет {M} млн", "{M} млн-ға дейін", "{M} млн шамасында болса екен"], "en": ["budget {M} million", "up to {M} million tenge", "under {M} million"]}
B_RANGE = {"ru": ["{a}-{b} млн на всех", "{a}-{b}млн", "от {a} до {b} млн", "вилка {a}-{b} млн", "{a}-{b}млн на всех"],
           "kk": ["{a}-{b} млн барлығына", "{a}-{b} млн аралығында"], "en": ["{a}-{b} million total", "between {a} and {b} million"]}
B_PERSON = {"ru": ["{u}$ на одного", "{u} долларов на человека", "по {u}$ на каждого"], "kk": ["бір адамға {u}$", "әр адамға {u}$"], "en": ["{u}$ per person", "{u} dollars each"]}
B_UNREAL = {"ru": [("бюджет 100 тысяч", 100000), ("у нас 150 тысяч", 150000), ("до 120 тысяч", 120000)], "kk": [("бюджет 100 мың", 100000), ("120 мың ғана", 120000)],
            "en": [("budget 100 thousand", 100000), ("only 120 thousand", 120000)]}
B_RAISE = {"ru": ["ладно, ", "хорошо, ", "ну тогда ", "ок, "], "kk": ["жарайды, ", "онда ", "ал "], "en": ["ok, ", "fine, ", "then "]}

# ── counter-questions: topic -> {lang: [phrases]}, keywords the first answer must contain ──────────────────────────
Q = {
    "visa": {"ru": ["а виза нужна", "виза нужна или как", "визу делать надо", "а с визой как"], "kk": ["виза керек пе", "виза қажет пе", "визамен қалай"],
             "en": ["do we need a visa", "is a visa required", "what about the visa"]},
    "baggage": {"ru": ["багаж входит", "а багаж сколько кг", "чемодан можно взять", "ручная кладь есть"], "kk": ["багаж кіре ме", "багаж неше келі", "қол жүгі бар ма"],
                "en": ["is baggage included", "how many kg of luggage", "hand luggage allowed"]},
    "flight": {"ru": ["а пересадка есть", "прямой рейс или с пересадкой", "а сколько лететь", "долго лететь"], "kk": ["ауыстырып отыру бар ма", "тікелей рейс бола ма", "қанша сағат ұшады"],
               "en": ["is there a layover", "direct flight or with a stop", "how long is the flight"]},
    "meal": {"ru": ["питание какое", "питание входит", "всё включено есть", "а кормят как"], "kk": ["тамақтану кіре ме", "тамақтану қандай", "бәрі қосылған ба"],
             "en": ["are meals included", "what about meals", "is it all inclusive"]},
    "insurance": {"ru": ["страховка входит", "страхование есть", "медстраховка включена", "трансфер входит"], "kk": ["сақтандыру кіре ме", "трансфер бар ма"],
                  "en": ["is insurance included", "is there a transfer", "do you include insurance"]},
    "beta": {"ru": ["это бета", "сайт рабочий или тестовый", "это бета версия вообще"], "kk": ["бұл бета ма", "бұл сынақ нұсқа ма"], "en": ["is this a beta", "is the site still in testing"]},
    "how": {"ru": ["как работает ваш сервис", "а как это вообще работает", "как у вас всё устроено"], "kk": ["сервис қалай жұмыс істейді", "бұл қалай жұмыс істейді"],
            "en": ["how does your service work", "how does this work"]},
    "passport": {"ru": ["срок паспорта какой нужен", "паспорт нужен сейчас", "загран когда истекает должен"], "kk": ["паспорт мерзімі қандай болу керек", "паспорт қажет пе"],
                 "en": ["passport validity", "do I need a passport now"]},
    "prices": {"ru": ["цены точные", "цена окончательная", "цены реальные или примерные"], "kk": ["бағалар нақты ма", "баға соңғы ма"], "en": ["are the prices exact", "is that the final price"]},
    "pricelevel": {"ru": ["а дорого там", "сколько примерно стоит", "по деньгам как там"], "kk": ["қымбат па", "шамамен қанша тұрады"], "en": ["is it expensive there", "roughly how much does it cost"]},
    "season": {"ru": ["когда лучше ехать", "в какое время года лучше", "когда там сезон"], "kk": ["қашан арзан", "қай мезгілде жақсы"], "en": ["when is the best time to go", "when is it cheaper"]},
    "installment": {"ru": ["рассрочка есть", "можно в рассрочку", "скидки бывают"], "kk": ["бөліп төлеу бар ма", "жеңілдіктер бар ма"], "en": ["do you have installments", "are there any discounts"]},
}
QKW = {  # keywords of the answer (lower case); `first` = must be in the FIRST paragraph
    "baggage": ({"ru": ["23 кг"], "kk": ["23 кг"], "en": ["23 kg"]}, True),
    "flight": ({"ru": ["рейс", "лёта", "часов", "лететь"], "kk": ["рейс", "сағ", "ұшу"], "en": ["flight", "hours", "h "]}, True),
    "meal": ({"ru": ["питани"], "kk": ["тамақтан"], "en": ["meal"]}, True),
    "insurance": ({"ru": ["страхов"], "kk": ["сақтандыр"], "en": ["insurance"]}, True),
    "beta": ({"ru": ["beta"], "kk": ["beta"], "en": ["beta"]}, True),
    "how": ({"ru": ["менеджер подтверждает", "оставляете заявку"], "kk": ["өтінім қалдырасыз", "менеджер"], "en": ["manager confirms", "leave a request"]}, True),
    "passport": ({"ru": ["паспорт"], "kk": ["паспорт", "төлқұжат"], "en": ["passport"]}, True),
    "prices": ({"ru": ["индикатив"], "kk": ["индикатив"], "en": ["indicative"]}, True),
    "pricelevel": ({"ru": ["₸", "перелёт", "цен", "стоим", "от "], "kk": ["₸", "ұшу", "баға", "бастап"], "en": ["₸", "flight", "price", "from "]}, False),
    "season": ({"ru": ["сезон", "лучш", "месяц", "от "], "kk": ["маусым", "мезгіл", "жақсы", "ай", "кезең", "қолайлы", "арзан", "бастап"], "en": ["season", "best", "month", "from ", "cheap"]}, False),
    "installment": ({"ru": ["рассрочк"], "kk": ["бөліп", "жеңілдік"], "en": ["instalment", "installment", "discount"]}, True),
    "visa": ({"ru": ["виз"], "kk": ["виза"], "en": ["visa"]}, True),
}
OFF = {
    "arith": {"ru": ["сколько будет 2+2", "а 10+5 сколько", "посчитай 7+3", "2+2 равно"], "kk": ["2+2 неше болады", "10+5 қанша"], "en": ["what is 2+2", "10+5 equals", "calculate 7+3"]},
    "joke": {"ru": ["расскажи анекдот", "а ты шутить умеешь", "анекдот знаешь"], "kk": ["әзіл айтшы", "анекдот білесің бе"], "en": ["tell me a joke", "do you know any jokes"]},
    "weather": {"ru": ["какая погода в москве", "что там с погодой в питере"], "kk": ["Мәскеуде ауа райы қандай"], "en": ["what is the weather in London"]},
    "politics": {"ru": ["что думаешь про выборы", "за кого голосовать"], "kk": ["сайлау туралы не ойлайсың"], "en": ["who will win the election", "what do you think about politics"]},
    "hello": {"ru": ["привет", "здравствуйте ещё раз", "добрый вечер"], "kk": ["сәлем", "сәлеметсіз бе"], "en": ["hi again", "hello"]},
}
OPENERS = {
    "ru": ["здравствуйте", "добрый день", "привет", "подскажите по отдыху", "хотим на море куда нибудь", "ищем тур", "хотим отдохнуть"],
    "kk": ["сәлеметсіз бе", "сәлем", "демалғымыз келеді", "тур іздеп отырмыз"], "en": ["hello", "hi there", "we are looking for a holiday", "need a tour please"]}
ADVISOR = {
    "ru": ["куда на море", "хотим на море куда нибудь", "подскажите по отдыху", "куда съездить отдохнуть", "посоветуйте куда лететь отдыхать", "хочу в отпуск куда посоветуете"],
    "kk": ["теңізге қайда барсақ екен", "демалуға қайда барамыз", "қайда демалуға болады кеңес беріңіз"],
    "en": ["where should we go to the sea", "suggest a beach holiday", "where can we go on holiday", "any ideas where to go"]}
SLANG_END = {"ru": ["", "", " плиз", " пожалуйста", " ))", " братан", " заранее спасибо"], "kk": ["", "", " рахмет", " өтінемін", " ))"], "en": ["", "", " pls", " thanks", " :)"]}
UNREAL_ANALOG = {"Япония": ["Thailand", "Vietnam"], "Катар": ["UAE"], "Бразилия": ["Argentina"], "Хайнань": ["Vietnam", "Thailand"], "Куба": ["Maldives", "Argentina"],
                 "Мексика": ["Argentina", "Spain"], "Сейшелы": ["Maldives"], "Китай": ["Vietnam", "Thailand"], "Португалия": ["Spain"], "Тунис": ["Egypt", "Turkey"],
                 "Индия": ["Sri Lanka", "Thailand"], "Хорватия": ["Montenegro", "Greece"], "Болгария": ["Turkey", "Montenegro"], "Доминикана": ["Maldives", "Thailand"],
                 "Южная Корея": ["Vietnam", "Thailand"]}


# ═════════════════════════════════════════════════════════════════════════════
# the dialogue builder: keeps the MODEL of what the guest has said so far and derives the assertions from it
# ═════════════════════════════════════════════════════════════════════════════
class Dlg:
    def __init__(self, rng: random.Random, lang: str, *, typo: float = 0.04, slot_typo: float = 0.0, mixed: bool = False, no_punct: bool = False):
        self.rng, self.L, self.typo, self.slot_typo, self.mixed, self.no_punct = rng, lang, typo, slot_typo, mixed, no_punct
        self.turns: list[str] = []
        self.asserts: list[dict] = []
        self.m: dict = {}
        self.old_names: list[str] = []          # countries the guest dropped (must not leak into the final cards / reply)
        self.asked: set[str] = set()

    # ── language of one fragment (KK dialogues may slip into Russian) ──
    def lg(self) -> str:
        return "ru" if self.mixed and self.L == "kk" and self.rng.random() < 0.5 else self.L

    def t(self, bank: dict, l: str | None = None, **kw) -> str:
        l = l or self.L
        return pick(self.rng, bank[l]).format(**kw)

    # ── fragments (each returns text and updates the model through `upd`) ──
    def f_country(self, key: str, l: str | None = None) -> str:
        l = l or self.lg()
        return cap(self.t(B_COUNTRY, l, to=to_(l, key), n=nm(l, key))) if self.rng.random() < 0.3 else self.t(B_COUNTRY, l, to=to_(l, key), n=nm(l, key))

    def f_city(self, ru_city: str, l: str | None = None) -> str:
        l = l or self.L
        name = {"ru": ru_city, "en": g1.CITY[ru_city][0], "kk": g1.CITY[ru_city][1]}[l]
        return pick(self.rng, {"ru": ["{c}", "давайте {c}", "хочу {c}", "{c} нравится", "а {c}"], "kk": ["{c} барайық", "{c}", "{c} қызықтырады"],
                               "en": ["{c}", "let's do {c}", "{c} sounds good", "I like {c}"]}[l]).format(c=name)

    def f_month(self, mi: int, l: str | None = None) -> str:
        l = l or self.lg()
        name = {"ru": MON_RU, "kk": MON_KK, "en": MON_EN}[l][mi - 1]
        return self.t(B_MONTH, l, m=name)

    def f_nights(self, n: int, l: str | None = None) -> str:
        l = l or self.lg()
        if n == 7 and self.rng.random() < 0.35:
            return self.t(B_WEEK, l)
        if n == 14 and self.rng.random() < 0.5:
            return self.t(B_TWOWEEKS, l)
        return self.t(B_NIGHTS, l, n=n)

    def f_party(self, adults: int, ages: list[int], l: str | None = None) -> str:
        l = l or self.lg()
        if ages:
            x = ages[0]
            return pick(self.rng, PARTY_KID[l][adults]).format(x=x, y=ru_year(x))
        return pick(self.rng, PARTY_ADULTS[l][adults])

    def f_origin(self, o: str, l: str | None = None) -> str:
        l = l or self.lg()
        return self.t(B_ORIGIN, l, o=ORIGIN[o][{"ru": 0, "kk": 2, "en": 3}[l]])

    def f_budget(self, kind: str, l: str | None = None) -> tuple[str, dict]:
        l = l or self.lg()
        r = self.rng
        if kind == "max":
            M = pick(r, [7, 8, 9, 10, 8.5])
            Ms = (str(M).replace(".", ",") if l != "en" else str(M))
            return self.t(B_BMAX, l, M=Ms), {"bmax": int(M * 1_000_000), "bmin": None, "bpp": False}
        if kind == "range":
            a, b = pick(r, [(7, 9), (8, 10), (7, 8), (6, 9)])
            return self.t(B_RANGE, l, a=a, b=b), {"bmax": b * 1_000_000, "bmin": a * 1_000_000, "bpp": False}
        if kind == "person":
            u = pick(r, [6000, 7000, 8000])
            return self.t(B_PERSON, l, u=u), {"bpp": True, "bmax": None, "bmin": None}
        txt, v = pick(r, B_UNREAL[l])
        return txt, {"bmax": v, "bmin": None, "bpp": False}

    # ── turns ──
    def complete(self) -> bool:
        m = self.m
        return bool(m.get("country") and m.get("month") and m.get("nights") and m.get("adults") and (not m.get("children") or len(m.get("ages") or []) >= m["children"]))

    def snapshot(self) -> dict:
        m, s = self.m, {}
        if m.get("country"):
            s["destination_country"] = m["country"]
        if m.get("month"):
            s["travel_month"] = m["month"]
        for src, dst in (("nights", "nights"), ("adults", "adults"), ("origin", "departure_city")):
            if m.get(src):
                s[dst] = m[src]
        if m.get("children") is not None:
            s["children"] = m["children"]
            if m["children"] == 0:
                s["children_ages"] = []
            elif m.get("ages"):
                s["children_ages"] = list(m["ages"])
        if m.get("bmax") and not m.get("bpp"):
            s["budget_kzt"] = m["bmax"]
        if m.get("bmin") and not m.get("bpp"):
            s["budget_min_kzt"] = m["bmin"]
        return s

    def _null(self) -> list[str]:
        return [f for f, k in (("destination_country", "country"), ("travel_month", "month")) if not self.m.get(k)]

    def finish(self, text: str, a: dict, protect: str = "") -> None:
        """Dress the message (typos / slang / case) and store it with its assertions."""
        r = self.rng
        text = mess(r, text, self.slot_typo if self.slot_typo else self.typo)
        if self.no_punct:
            text = text.replace(",", "").replace("?", "")
        if r.random() < 0.25:
            text = cap(text)
        text += pick(r, SLANG_END[self.L]) if self.no_punct else ""
        self.turns.append(text.strip())
        self.asserts.append(a)

    def say(self, frags: list[str], upd: dict | None = None, *, cards: str | None = None, extra: dict | None = None, match: bool = True) -> None:
        """A guest message that GIVES slots. `upd` updates the model; the reply must keep exactly the accumulated slots."""
        r = self.rng
        for k, v in (upd or {}).items():
            self.m[k] = v
        text = self._join(frags)
        a: dict = {"slots": self.snapshot(), "slots_null": self._null()}
        if cards is None:
            cards = "some" if self.complete() else "none"
        a["cards"] = cards
        if cards == "some" and match:
            a["match"] = self.match()
        a.update(extra or {})
        a["kind"] = "slot"
        self.finish(text, a)

    def _join(self, frags: list[str]) -> str:
        out = frags[0]
        glue = {"ru": [" ", ", ", " и ", ", "], "kk": [" ", ", ", " және ", ", "], "en": [" ", ", ", " and ", ", "]}[self.L]
        for f in frags[1:]:
            out += pick(self.rng, glue) + f
        return out

    def match(self) -> dict:
        m = self.m
        d = {"country": m["country"], "nights": m["nights"], "adults": m["adults"], "children": m.get("children") or 0}
        if m.get("children"):
            d["ages"] = list(m["ages"])
        if self.old_names:
            d["not_in_reply"] = list(self.old_names)
        return d

    def ask(self, topic: str) -> None:
        """A counter-question: it must be ANSWERED (first paragraph), the slots must stay as they were, no default country list."""
        L = self.L
        QL = L if not (self.mixed and self.rng.random() < 0.3) else "ru"        # a Kazakh-UI guest may type the question in Russian; the reply stays in the UI language
        self.asked.add(topic)
        kws, first = QKW[topic]
        a: dict = {"slots": self.snapshot(), "slots_null": self._null(), "forbid": list(STUB)}
        if topic == "visa" and self.m.get("country"):
            cls = C[self.m["country"]][5]
            a["any"] = g1.VISA_KW[cls][L]
        else:
            a["first_any" if first else "any"] = kws[L]
        if not self.complete():
            a["cards"] = "none"
        a["kind"] = "q:" + topic
        self.finish(pick(self.rng, Q[topic][QL]), a)

    def offtopic(self, kind: str) -> None:
        a = {"slots": self.snapshot(), "slots_null": self._null(), "any": ENTOUR[self.L]}
        if not self.complete():
            a["cards"] = "none"
        a["kind"] = "off:" + kind
        if kind == "hello":
            a["any"] = {"ru": ["ассистент", "lanvek"], "kk": ["көмекші", "lanvek"], "en": ["assistant", "lanvek"]}[self.L]
        self.finish(pick(self.rng, OFF[kind][self.L]), a)

    def free_topic(self, topic: str) -> str:
        return topic

    def pick_topics(self, n: int, pool: list[str] | None = None) -> list[str]:
        pool = [t for t in (pool or list(QKW)) if t not in self.asked]
        self.rng.shuffle(pool)
        return pool[:n]

    def result(self, scenario: str, idx: int) -> dict:
        return {"id": f"m{idx:05d}", "category": scenario, "lang": self.L, "turns": self.turns, "assertions": self.asserts}


# ═════════════════════════════════════════════════════════════════════════════
# scenarios
# ═════════════════════════════════════════════════════════════════════════════
def rnd_party(r: random.Random, kids: bool | None = None) -> tuple[int, list[int]]:
    a = pick(r, [1, 2, 2, 2, 3, 4])
    k = r.random() < 0.3 if kids is None else kids
    return a, ([r.randint(2, 11)] if k else [])


def base_slots(g: Dlg, country: str | None = None) -> dict:
    r = g.rng
    a, ages = rnd_party(r)
    return {"country": country or pick(r, KEYS), "month": r.randint(3, 11), "nights": pick(r, [5, 6, 7, 8, 9, 10, 12, 14]), "adults": a, "ages": ages}


def sc_evasive(g: Dlg) -> None:
    r = g.rng
    s = base_slots(g)
    pieces = [("country", [g.f_country(s["country"])], {"country": s["country"]}), ("month", [g.f_month(s["month"])], {"month": s["month"]}),
              ("nights", [g.f_nights(s["nights"])], {"nights": s["nights"]}),
              ("party", [g.f_party(s["adults"], s["ages"])], {"adults": s["adults"], "children": len(s["ages"]), "ages": list(s["ages"])})]
    r.shuffle(pieces)
    if r.random() < 0.35:                       # one extra piece rides with a slot
        o = pick(r, list(ORIGIN))
        pieces[0][1].append(g.f_origin(o))
        pieces[0][2]["origin"] = o
    if r.random() < 0.5:
        g.turns.append(pick(r, OPENERS[g.L]))
        g.asserts.append({"slots": {}, "slots_null": ["destination_country", "travel_month"], "cards": "none", "kind": "open"})
    topics = g.pick_topics(r.randint(2, 3))
    for i, (_, frags, upd) in enumerate(pieces):
        if i < len(topics) and (len(g.turns) + len(pieces) - i < 8):
            g.ask(topics[i])
        g.say(frags, upd)


def sc_switch(g: Dlg) -> None:
    r = g.rng
    A, B = r.sample(BEACH, 2)
    s = base_slots(g, B)
    first = [g.f_country(A)]
    upd = {"country": A}
    if r.random() < 0.4:
        mo = r.randint(3, 11)
        first.append(g.f_month(mo))
        upd["month"] = mo
        s["month"] = mo
    if r.random() < 0.4:
        g.turns.append(pick(r, OPENERS[g.L]))
        g.asserts.append({"slots": {}, "slots_null": ["destination_country", "travel_month"], "cards": "none", "kind": "open"})
    g.say(first, upd)
    for t in g.pick_topics(r.randint(1, 2), ["visa", "pricelevel", "baggage", "flight", "prices", "season"]):
        g.ask(t)
    l = g.lg()
    g.old_names = [nm(L, A).lower() for L in ("ru", "kk", "en")]
    if r.random() < 0.15 and g.L != "kk":                       # «не, давай лучше в Европу» — the old country is dropped, then a concrete one
        eu = pick(r, g.rng.sample([k for k in g1.EUROPE if k != A], 3))
        txt = {"ru": "не, давай лучше в Европу", "en": "no, let's go to Europe instead"}[g.L]
        g.m["country"] = "Europe"
        g.finish(txt, {"slots": g.snapshot(), "cards": "none", "kind": "region"})
        B = s["country"] = eu
        g.say([g.f_country(B)], {"country": B})
    else:
        sw = g.t(B_SWITCH, g.L, to=to_(g.L, B), n=nm(g.L, B), old=nm(g.L, A))
        g.say([sw], {"country": B})
    # the rest: month / nights / party in 1–3 messages
    rest = []
    if not g.m.get("month"):
        rest.append(("month", g.f_month(s["month"]), {"month": s["month"]}))
    rest.append(("nights", g.f_nights(s["nights"]), {"nights": s["nights"]}))
    rest.append(("party", g.f_party(s["adults"], s["ages"]), {"adults": s["adults"], "children": len(s["ages"]), "ages": list(s["ages"])}))
    r.shuffle(rest)
    groups = [rest] if r.random() < 0.3 else [[x] for x in rest]
    for grp in groups:
        u: dict = {}
        for _, _, d in grp:
            u.update(d)
        g.say([x[1] for x in grp], u)


def sc_party(g: Dlg) -> None:
    r = g.rng
    s = base_slots(g)
    a0 = pick(r, [2, 2, 2, 1, 3])
    g.say([g.f_country(s["country"])], {"country": s["country"]})
    g.say([g.f_month(s["month"]), g.f_nights(s["nights"])], {"month": s["month"], "nights": s["nights"]})
    g.say([g.f_party(a0, [])], {"adults": a0, "children": 0, "ages": []})
    for _ in range(r.randint(2, 3)):
        m = g.m
        opts = []
        if m["children"] == 0:
            opts += ["add_child", "add_child", "replace"] if m["adults"] in (2, 3) else ["add_child"]
            if m["adults"] < 4:
                opts.append("plus_adult")
            if m["adults"] >= 2:
                opts.append("minus_adult")
        else:
            opts += ["no_kids", "no_kids"]
        k = pick(r, opts)
        L = g.L
        if k == "add_child":
            x = r.randint(2, 11)
            g.say([g.t(B_ADD_CHILD, L, x=x, y=ru_year(x))], {"children": 1, "ages": [x]})
        elif k == "no_kids":
            g.say([g.t(B_NO_KIDS, L)], {"children": 0, "ages": []})
        elif k == "plus_adult":
            n = m["adults"] + 1
            g.say([g.t(B_PLUS_ADULT, L, w={"ru": RU_NUM, "kk": KK_NUM, "en": EN_NUM}[L][n], n=n)], {"adults": n})
        elif k == "minus_adult":
            n = m["adults"] - 1
            g.say([pick(r, B_MINUS[L][n])], {"adults": n})
        else:
            n, x = m["adults"] + 1, r.randint(2, 11)
            g.say([g.t(B_REPLACE, L, w1=KK_NUM[m["adults"]] if L == "kk" else RU_NUM[m["adults"]], w2=KK_NUM[n] if L == "kk" else RU_NUM[n], n1=EN_NUM[m["adults"]], n2=EN_NUM[n],
                       x=x, y=ru_year(x))], {"adults": n, "children": 1, "ages": [x]})


def sc_budget(g: Dlg) -> None:
    r = g.rng
    country = pick(r, CHEAP)
    mo = r.randint(3, 11)
    g.say([g.f_country(country)], {"country": country})
    g.say([g.f_month(mo), pick(r, [g.f_nights(7), g.f_nights(7)])], {"month": mo, "nights": 7})
    txt, upd = g.f_budget("unreal")
    g.say([g.f_party(2, []), txt], dict(upd, adults=2, children=0, ages=[]), cards="none", extra={"any": ["₸", "kzt", "тг"]})
    kind = pick(r, ["range", "range", "person"])
    txt, upd = g.f_budget(kind)
    g.say([pick(r, B_RAISE[g.L]) + txt], upd)
    if r.random() < 0.8:
        n = pick(r, [9, 10, 12])
        g.say([g.t(B_NIGHTS_CHANGE, g.L, n=n)], {"nights": n})
    if r.random() < 0.5:
        o = pick(r, list(ORIGIN))
        g.say([g.f_origin(o)], {"origin": o})


def sc_advisor(g: Dlg) -> None:
    r = g.rng
    g.turns.append(pick(r, ADVISOR[g.L]))
    g.asserts.append({"slots": {}, "slots_null": ["destination_country", "travel_month"], "cards": "none", "kind": "open"})
    mo = r.randint(3, 11)
    g.say([g.f_month(mo)], {"month": mo}, cards="none")
    city = pick(r, list(CITY_RU2I))
    ckey = g1.CITY[city][2]
    if ckey not in C:
        ckey = "Thailand"
    g.turns.append(g.f_city(city, g.L)); g.m["country"] = ckey
    g.asserts.append({"slots": g.snapshot(), "slots_null": g._null(), "cards": "none", "kind": "city"})
    a, ages = rnd_party(r, False)
    o = pick(r, list(ORIGIN))
    n = pick(r, [6, 7, 8, 10])
    kind = pick(r, ["max", "range", "none"])
    frags = [g.f_origin(o)]
    upd = {"origin": o}
    if kind != "none":
        txt, u2 = g.f_budget(kind)
        frags.append(txt)
        upd.update(u2)
    g.say(frags, upd, cards="none")
    g.say([g.f_nights(n), g.f_party(a, ages)], {"nights": n, "adults": a, "children": 0, "ages": []})


def sc_exotic(g: Dlg) -> None:
    r = g.rng
    ex = pick(r, list(UNREAL_ANALOG))
    L = g.L
    exname = {"ru": ex, "en": g1.UNSUPPORTED[ex][0], "kk": g1.UNSUPPORTED[ex][1]}[L]
    tpl = {"ru": ["{x} есть у вас", "интересует {x}", "{x} какие туры", "а по {x} что"], "kk": ["{x} бар ма", "{x} қызықтырады"], "en": ["do you have {x}", "I want {x}", "{x} tours please"]}[L]
    if r.random() < 0.4:
        g.turns.append(pick(r, OPENERS[L])); g.asserts.append({"slots": {}, "slots_null": ["destination_country", "travel_month"], "cards": "none", "kind": "open"})
    g.turns.append(pick(r, tpl).format(x=exname))
    g.asserts.append({"slots": {}, "slots_null": ["destination_country"], "cards": "none", "any": g1.NOT_IN_CATALOG[L], "forbid": ["с учётом сезона"], "kind": "exotic"})
    key = pick(r, UNREAL_ANALOG[ex])
    s = base_slots(g, key)
    pre = {"ru": ["ладно, тогда {to}", "ну давай {to}", "хорошо, тогда {to}"], "kk": ["жарайды, онда {to}", "олай болса {to} барайық"], "en": ["ok then {n}", "fine, let's do {n}"]}
    g.say([g.t(pre, L, to=to_(L, key), n=nm(L, key))], {"country": key})
    rest = [([g.f_month(s["month"])], {"month": s["month"]}), ([g.f_nights(s["nights"])], {"nights": s["nights"]}),
            ([g.f_party(s["adults"], s["ages"])], {"adults": s["adults"], "children": len(s["ages"]), "ages": list(s["ages"])})]
    r.shuffle(rest)
    if r.random() < 0.4:
        rest = [(rest[0][0] + rest[1][0], {**rest[0][1], **rest[1][1]}), rest[2]]
    for frags, upd in rest:
        g.say(frags, upd)


def sc_offtopic(g: Dlg) -> None:
    r = g.rng
    s = base_slots(g)
    seq = [("country", g.f_country(s["country"]), {"country": s["country"]}), ("month", g.f_month(s["month"]), {"month": s["month"]}),
           ("nights", g.f_nights(s["nights"]), {"nights": s["nights"]}),
           ("party", g.f_party(s["adults"], s["ages"]), {"adults": s["adults"], "children": len(s["ages"]), "ages": list(s["ages"])})]
    r.shuffle(seq)
    kinds = list(OFF)
    r.shuffle(kinds)
    cut = r.randint(1, 3)
    for i, (_, f, u) in enumerate(seq):
        g.say([f], u)
        if i + 1 == cut or (i + 1 < len(seq) and r.random() < 0.25 and len(g.turns) < 6):
            if kinds:
                g.offtopic(kinds.pop())
    if r.random() < 0.3 and kinds:                     # after the cards: slots must survive, the guest only reacts
        g.offtopic(kinds.pop())


def sc_dirty(g: Dlg) -> None:
    r = g.rng
    s = base_slots(g)
    L = g.L
    items = [("country", g.f_country(s["country"]), {"country": s["country"]}), ("month", g.f_month(s["month"]), {"month": s["month"]}),
             ("nights", g.f_nights(s["nights"]), {"nights": s["nights"]})]
    if L == "kk" and r.random() < 0.4:                 # «баламен» — a child without an age, the age comes next
        x = r.randint(2, 11)
        a = pick(r, [2, 2, 3])
        items.append(("party", f"{pick(r, PARTY_ADULTS['kk'][a])} баламен", {"adults": a, "children": 1}))
        items.append(("age", pick(r, ["баласы {x} жаста", "{x} жаста бала", "бала {x} жаста"]).format(x=x), {"ages": [x]}))
        r.shuffle(items[:3])
        # the age must come after the party piece
        pi = [i for i, it in enumerate(items) if it[0] == "party"][0]
        ai = [i for i, it in enumerate(items) if it[0] == "age"][0]
        if ai < pi:
            items[ai], items[pi] = items[pi], items[ai]
    else:
        items.append(("party", g.f_party(s["adults"], s["ages"]), {"adults": s["adults"], "children": len(s["ages"]), "ages": list(s["ages"])}))
        r.shuffle(items)
    qs = g.pick_topics(r.randint(1, 2), ["installment", "season", "baggage", "visa", "pricelevel", "insurance"])
    if L == "kk" and r.random() < 0.6:
        qs = ["installment", "season"][: r.randint(1, 2)]
    if r.random() < 0.5:
        g.turns.append(pick(r, OPENERS[L])); g.asserts.append({"slots": {}, "slots_null": ["destination_country", "travel_month"], "cards": "none", "kind": "open"})
    qi = 0
    for i, (kind, f, u) in enumerate(items):
        if qi < len(qs) and i >= 1 and len(g.turns) + len(items) - i < 8:
            g.ask(qs[qi]); qi += 1
        if kind == "age" or (kind == "party" and "children" in u and "ages" not in u):
            g.m.update(u)
            g.turns.append(mess(r, f, g.slot_typo))
            g.asserts.append({"slots": g.snapshot(), "slots_null": g._null(), "cards": "none" if not g.complete() else "some", "kind": "slot"} | ({"match": g.match()} if g.complete() else {}))
            continue
        g.say([f], u)


SC_FN = {"01": sc_evasive, "02": sc_switch, "03": sc_party, "04": sc_budget, "05": sc_advisor, "06": sc_exotic, "07": sc_offtopic, "08": sc_dirty}


def one(rng: random.Random, scenario: str, lang: str, idx: int) -> dict:
    sid = scenario[:2]
    dirty = sid == "08"
    g = Dlg(rng, lang, typo=0.03 if not dirty else 0.18, slot_typo=0.0 if not dirty else 0.05, mixed=(dirty and lang == "kk"), no_punct=dirty)
    SC_FN[sid](g)
    return g.result(scenario, idx)


def build(seed: int = SEED, total: int = 10000, exclude: set | None = None) -> list[dict]:
    scale = total / 10000
    exclude = exclude if exclude is not None else set()
    seen: set = set(exclude)
    out: list[dict] = []
    idx = 0
    for sc in SCENARIOS:
        for lang, n in zip(("ru", "kk", "en"), sc[2:]):
            n = round(n * scale)
            rng = random.Random(f"{seed}-{sc[0]}-{lang}")
            got, tries = 0, 0
            while got < n:
                tries += 1
                if tries > n * 60:
                    raise RuntimeError(f"cannot make {n} unique dialogues for {sc[0]}/{lang}")
                d = one(rng, sc[0], lang, idx)
                if not 4 <= len(d["turns"]) <= 8:
                    continue
                key = (lang, tuple(d["turns"]))
                if key in seen:
                    continue
                seen.add(key)
                idx += 1
                d["id"] = f"m{idx:05d}"
                out.append(d)
                got += 1
    return out


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--seed", type=int, default=SEED)
    ap.add_argument("--total", type=int, default=10000)
    ap.add_argument("--out", default=str(OUT))
    ap.add_argument("--disjoint-from", help="a .jsonl whose dialogues must not be repeated (fresh generalisation seed)")
    args = ap.parse_args()
    exclude = None
    if args.disjoint_from:
        exclude = {(d["lang"], tuple(d["turns"])) for d in map(json.loads, Path(args.disjoint_from).read_text(encoding="utf-8").splitlines())}
    data = build(args.seed, args.total, exclude)
    Path(args.out).write_text("\n".join(json.dumps(d, ensure_ascii=False) for d in data) + "\n", encoding="utf-8")
    from collections import Counter
    print(f"{len(data)} dialogues -> {args.out}", dict(Counter(d["lang"] for d in data)), "turns:", sum(len(d["turns"]) for d in data))


if __name__ == "__main__":
    main()
