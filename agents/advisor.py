"""Consultant layer: turns an open conversation into expert advice instead of a form with blanks.

It sits between slot extraction and the search and never replaces them:

  * `parse_signals`  — deterministic reading of the *consultative* parts of a message (exclusions, season and weather
    wishes, split-room parties, hubs, meal questions, departure/date flexibility). ReDoS-safe like `rule_parser`.
  * `sanitize`       — repairs the slots the generic parser gets wrong when those signals are present
    ("1–7 января", "детей 12 и 8 лет", "Дубай и Египет холодно" must not select Dubai).
  * `apply_signals`  — stores the consultant memory in `TravelContext` so a later turn keeps every recognised fact.
  * `advise`         — builds the reply parts: country recommendations with reasoning, transfer/hub guidance, villa or
    two-room options, meal-plan honesty, and a natural (never template) follow-up question.

Copy exists in Russian, English and Kazakh (`lang == "kk"` never falls back to Russian). Prices are never invented here: the orchestrator
passes a `probe` that asks the real pricing engine.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Callable, Optional, Sequence

import geo
import pricing_engine as pe
from agents import knowledge as kb
from agents import messages as msg
from agents import questions
from agents import service_info
from agents import sights
from agents.knowledge_kk import CITY_FROM_KK, KK_IN_MONTH
from agents.rule_parser import _NOT_A_DAY_AFTER, _WORDNUM, _roll_year, _safe_date, _starts, child_age_runs, extract_budget_range, month_of
from schemas import (
    DEPARTURE_CITIES,
    ExtractedTravelSlots,
    Hotel,
    MAX_GUESTS,
    RoomGroup,
    TravelContext,
    country_set,
)

MAX_LEN = 1000
Probe = Callable[..., Optional[int]]      # probe(country, ctx, city=None) -> cheapest indicative package

_RU_PREP = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"]
_EN_MONTH = ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"]


def _lg(lang: str) -> str:
    return lang if lang in ("en", "kk") else "ru"    # every language has its own copy: "ru", "en" and "kk"


def _pick(lang: str, ru: str, en: str, kk: str) -> str:
    lg = _lg(lang)
    return en if lg == "en" else kk if lg == "kk" else ru


# ── signals ──────────────────────────────────────────────────────────────────
_ADVICE_REQ = re.compile(
    r"куда\s+(?:бы\s+)?(?:поехать|полететь|лететь|ехать|съездить|слетать|отправиться|податься|отдохнуть|махнуть|поедем|полетим)|куда\s+(?:нам\s+|мне\s+)?(?:лучше|стоит|можно)|"
    r"посоветуй\w*|порекомендуй\w*|рекомендуй\w*|подбери\w*|предложи\w*|подсказ\w*\s+(?:страну|направлени|куда|вариант|тур)|"
    r"хоч\w+\s+(?:на\s+море|на\s+пляж|отдохнуть|в\s+отпуск|к\s+морю|погреться|тепл|солнц|куда)|хотим\s+(?:на\s+море|на\s+пляж|отдохнуть|в\s+отпуск|к\s+морю|погреться|тепл|солнц|куда)|"
    r"где\s+(?:лучше\s+)?отдохнуть|где\s+(?:тепло|отдыхать)|какую\s+страну|какое\s+направлени\w*\s+(?:выбрать|лучше|подойд)|выбрать\s+(?:страну|направление)|"
    r"отпуск\w*|каникул\w*|\bотдых\w*|отдохнуть|на\s+море|\bк\s+морю|пляжн\w*|подобрать\s+тур|подобр\w+\s+(?:мне\s+)?(?:тур|отпуск|поездк)|нужен\s+тур|ищу\s+тур|ищем\s+тур|"
    r"қайда\s+(?:барсам|барамыз|демалу|ұшамыз|ұшсам)|қайда\s+демал\w*|ұсын\w*|кеңес\s+бер\w*|демал\w*|теңізге|жағажай\w*|тур\s+керек|тур\s+іздеп|"
    r"where\s+(?:to|should\s+i|should\s+we|can\s+i|can\s+we)\s+(?:go|travel|fly|vacation|holiday)|recommend\w*|suggest\w*|advise|vacation|holiday|"
    r"want\s+(?:to\s+go\s+)?(?:to\s+the\s+(?:sea|beach)|a\s+(?:beach|holiday|vacation)|sun)|looking\s+for\s+a\s+(?:tour|trip|holiday|vacation)|beach",
    re.I | re.U)
_PLAN_DATA = re.compile(
    r"\d|\bвзросл\w*|\bдет(?:ей|ьми|ям|и|ск\w*|ьм\w*)\b|\bребен\w*|\bребён\w*|\bчеловек\w*|\bноч\w*|\bнедел\w*|\bдвое\b|\bтроe\b|\bтрое\b|\bвдвоем\b|\bвтроем\b|\bсемь\w*|\bсемей\w*|"
    r"\bмуж\w*|\bжен[аыуе]\b|\bвылет\w*|\bиз\s+(?:алматы|астаны|шымкента|актау|актобе|караганды)\b|\bбюджет\w*|\bмлн\b|\bтыс\b|"
    r"\bтенге\b|\bдоллар\w*|\badult\w*|\bchild\w*|\bkids?\b|\bnights?\b|\bweeks?\b|\bbudget\b|\bfamily\b|\bcouple\b|\bfrom\s+(?:almaty|astana)\b|"
    r"ересек\w*|\bбала\w*|\bтүн\b|\bапта\w*|\bбюджет\w*|\bжалғыз\b|\bотбасы\w*|\bекеуміз\b|\bүшеуміз\b|"
    r"\bянвар\w*|\bфеврал\w*|\bмарт\w*|\bапрел\w*|\bмая\b|\bмае\b|\bиюн\w*|\bиюл\w*|\bавгуст\w*|\bсентябр\w*|\bоктябр\w*|\bноябр\w*|\bдекабр\w*|"
    r"\bлет[оа]м?\b|\bзим\w*|\bвесн\w*|\bосен\w*|\bновый\s+год|\bнов\w+\s+год\w*|"
    r"\bjanuary\b|\bfebruary\b|\bmarch\b|\bapril\b|\bmay\b|\bjune\b|\bjuly\b|\baugust\b|\bseptember\b|\boctober\b|\bnovember\b|\bdecember\b|\bsummer\b|\bwinter\b",
    re.I | re.U)
# a wish for a kind of holiday («хочу культурную программу», «где можно и купаться и ходить по музеям», «термальные источники») is a request to pick a destination
_DESIRE = re.compile(
    r"\bхоч\w*|\bхотим\b|\bхотел\w*|\bхочется\b|\bмечта\w*|\bищ[уе]\w*|\bинтересу\w*|\bгде\b|\bпоех\w*|\bполет\w*|\bсъезд\w*|"
    r"\bтерма\w*|\bмузе\w*|\bкультур\w*|\bэкскурс\w*|\bдостопримечат\w*|\bгор[ыа]\b|\bгорн\w*|\bлыж\w*|\bшопинг\w*|\bкупа\w*|\bмор[ея]\b|\bпляж\w*|\bсолн\w*|\bтепл\w*|\bэкзотик\w*|\bромантик\w*|\bтишин\w*|"
    r"\bқалаймын\b|\bқалаймыз\b|\bіздеп\b|\bқайда\b|\bтеңіз\w*|\bмұражай\w*|\bтермал\w*|\bwant\w*|\bwould\s+like\b|\blooking\s+for\b|\bwhere\b|\bthermal\b|\bmuseum\w*|\bbeach\w*|\bsea\b|\bcultur\w*|\bsightsee\w*|\bhoneymoon\b|\bromantic\b", re.I | re.U)
_INFO_VERBS = re.compile(
    r"\b(?:узнать|понять|спросить|уточнить|выяснить|знать|задать|информаци\w*|сведени\w*|разобраться|разобрать)\b|білгім|\b(?:know|understand|ask|clarify|info|information)\b", re.I | re.U)

# «быстрый вопрос: …», «интересует вопрос по поводу …», «quick question: …» are frames around a question, not wishes
_QUESTION_FRAME = re.compile(r"(?:интересует\s+|один\s+|быстрый\s+|такой\s+)?вопрос\w*(?:\s+по\s+поводу)?|quick\s+question|one\s+question|a\s+question|сұрағым\s+бар|сұрақ\w*", re.I | re.U)

# arithmetic and idle small talk carry digits too: «сколько будет 2+2» is not a trip
_ARITH = re.compile(r"\d\s*[+\-*/x×÷=]\s*\d|сколько\s+будет|посчитай|вычисли|реши|корень|в\s+квадрат|процент", re.I | re.U)


@dataclass
class Signals:
    months: list[int] = field(default_factory=list)
    new_year: bool = False
    excluded: list[str] = field(default_factory=list)            # countries (catalog names)
    picked: list[str] = field(default_factory=list)              # countries the guest chose with «нет, покажи Испанию» — never excluded, even if the LLM says so
    wishes: list[str] = field(default_factory=list)
    date_range: Optional[tuple[date, date]] = None               # "1–7 января" as a stay
    arrival_window: Optional[tuple[date, date]] = None           # "прилёт 11–12 апреля"
    latest_day: Optional[int] = None                             # "максимум 12" / "не позже 12 апреля"
    latest_month: Optional[int] = None
    month_only: bool = False
    child_ages: Optional[list[int]] = None
    rooms: list[RoomGroup] = field(default_factory=list)
    accommodation: Optional[str] = None
    asks_transfer: bool = False
    hubs: list[str] = field(default_factory=list)
    interest: Optional[str] = None                               # advice-only destination key (e.g. "mauritius")
    asks_meal: bool = False
    meal_regions: list[str] = field(default_factory=list)        # "asia" or destination keys
    departure_primary: Optional[str] = None
    departure_alts: list[str] = field(default_factory=list)
    solo: bool = False
    resolved: tuple[Optional[str], Optional[str], Optional[str]] = (None, None, None)   # destination w/o hubs/exclusions
    hub_mentions: bool = False
    one_child: bool = False                                      # "2 взрослых и ребёнок": a child without a number
    explicit_meal: bool = False                                  # "пересчитайте с AI" — a request, not a question
    asks_sights: bool = False                                    # "что посмотреть во Вьетнаме?"
    text: str = ""                                                # the normalised message (region words for the catalogue overview)
    question: Optional[str] = None                               # availability / visa / price_estimate / flight_info / season_advice / comparison
    unsupported_names: list[str] = field(default_factory=list)  # every unsupported place named, in order (Doha, Vienna…)
    countries: list[str] = field(default_factory=list)           # every supported destination named, in order (a comparison needs two)
    region: Optional[str] = None                                 # "asia": the guest wants ideas from a region, not a country
    cities: dict[str, str] = field(default_factory=dict)         # country -> resort named with it («Бали» -> Indonesia: Bali)
    budget_range: Optional[tuple[int, int]] = None               # "3-4 млн" -> (3_000_000, 4_000_000)
    budget_scope: Optional[str] = None                           # "each" (per person) | "all" (the whole party)
    reset_destination: bool = False                              # "посоветуй страны": forget the destination chosen earlier
    advice_request: bool = False                                 # «куда поехать», «посоветуй страну», «хочу на море»: the guest wants a destination picked
    planning: bool = False                                       # the message carries trip data (dates, nights, party, budget, a place…)
    info_question: bool = False                                  # a question about the service / rules with no trip data in it

    @property
    def any(self) -> bool:
        return bool(self.excluded or self.wishes or self.rooms or self.asks_transfer or self.asks_meal or self.new_year
                    or self.months or self.date_range or self.departure_alts or self.latest_day or self.interest or self.asks_sights)


_THROUGH = {"через", "via", "арқылы", "транзитом", "транзит", "пересадка", "пересадки", "пересадку", "пересадке", "пересадкой",
            "пересадок", "стыковка", "стыковки", "стыковку", "стыковке", "стыковкой", "layover", "transit",
            "connection", "connections", "stopover", "ауысу", "ауысуы", "ауысумен", "ауысып", "ауыспалы", "ауысатын", "ауыстыру"}
_TRANSFER_NOUNS = _THROUGH - {"через", "via", "арқылы"}
_FILLER = {"в", "во", "на", "at", "in", "through", "or", "или", "и", "and", "либо", "а", "также", "with", "с", "со", "через"}
_NEG_BEFORE = {"не", "без", "кроме", "исключая", "no", "not", "except", "without", "нет", "жоқ",
               "исключи", "исключите", "исключить", "убери", "уберите", "exclude", "skip", "excluding", "шығар", "алып"}
# «нет, покажи Испанию» / «no, let's do Spain» / «жоқ, Испанияны көрсетші»: a leading yes/no word + a verb of choosing is a REPLY that picks the country
_REPLY_WORDS = {"нет", "не", "жоқ", "no", "nope", "nah", "нет-нет"}
_CHOICE_VERBS = ("покажи", "показать", "показывай", "посмотрим", "посмотреть", "давай", "лучше", "хочу", "хотим", "хотелось", "поехали", "поедем", "едем",
                 "летим", "полетим", "посчитай", "посчитайте", "дай", "выбираю", "выберем", "берём", "берем", "предложи", "тоже", "также", "ещё", "еще",
                 "show", "let's", "lets", "rather", "prefer", "want", "wanna", "instead", "also", "too", "how", "what", "give", "take", "go", "choose",
                 "көрсет", "барайық", "барамыз", "барсақ", "қалаймын", "қаласақ", "жақсы", "керек")
_NEG_SUFFIXES = ("сыз", "сіз", "сыз.", "siz")
_NEG_AFTER_STEMS = ("холодн", "ветрен", "ветер", "cold", "windy", "исключ", "суық", "желді", "қаламай", "басқа")
_NEG_AFTER_PAIRS = {("не", "хочу"), ("не", "надо"), ("не", "нужен"), ("не", "нужна"), ("не", "нужно"), ("не", "подходит"),
                    ("не", "интересует"), ("не", "рассматриваем"), ("не", "рассматриваю"), ("не", "хотим"),
                    ("не", "поеду"), ("не", "поедем"), ("не", "летим"), ("not", "interested"), ("no", "thanks"), ("керек", "емес"), ("барғым", "келмейді")}
_SWITCH_RE = re.compile(
    r"давай\w*|лучше|вместо|передумал\w*|отмена|всё-таки|все-таки|поедем|едем|берём|берем|выбираем|не\s+хочу|дорог\w+|"
    r"let'?s|instead|we\s+take|scrap|too\s+expensive|changed\s+our\s+mind|\bswitch\b|барайық|барсақ|барамыз|болсын|қымбат\w*|емес|ойымыз\s+өзгерді", re.I | re.U)
_ASIA_RE = re.compile(r"\bазия\w*|\bазии\b|\bазию\b|\bазией\b|\bазиатск\w*|\basia\w*|\basian\b", re.I | re.U)
_COMPARE_RE = re.compile(r"\bили\b|\bor\b|\bvs\b|сравн\w*|compare|что\s+лучше|which\s+is\s+better|немесе|қайсысы|разниц\w*|difference", re.I | re.U)
_CLAUSE = re.compile(r"[,.;!?\n]| но | а | but ")
_DAY_MONTH = re.compile(r"(?<!\d)(\d{1,2})(?:[.\s]*(?:го|th|st|nd|rd))?\s*[-–—]\s*(\d{1,2})(?!\d)[ .]*([^\W\d_]{3,12})", re.U)
_DAY_MONTH_X2 = re.compile(r"(?<!\d)(\d{1,2})\s+([^\W\d_]{3,12})\s*(?:по|[-–—]|to|until|till)\s*(\d{1,2})\s+([^\W\d_]{3,12})", re.U)
_ARRIVAL_CUE = ("прилет", "прилёт", "вылет", "заезд", "arriv", "check in", "check-in", "depart")
_LATEST = re.compile(
    r"(?:максимум|не позже|не позднее|latest|at the latest|крайний срок|крайняя дата|not later than|до крайнего)\D{0,6}(\d{1,2})(?:[ .]{1,2}([^\W\d_]{3,12}))?",
    re.U)
_AGES_LIST = re.compile(
    r"(?<!\d)(\d{1,2})(?:\s*(?:,|и|and|&|және)\s*(\d{1,2})){1,3}\s*(?:лет|года|год|yo|y\.o\.?|years?|жас)", re.U)
_ROOM_GROUP = re.compile(
    r"(\d{1,2}|[^\W\d_]{3,8})\s*(?:взросл\w{0,6}|adult\w{0,2}|ересек\w{0,4})"
    r"(?:\s{0,2}(?:\+|и|,|and|with|с|және)\s{0,2}(?:(\d{1,2}|[^\W\d_]{3,8})\s*)?(?:ребен\w{0,6}|ребён\w{0,6}|дет\w{0,4}|child\w{0,3}|kid\w{0,2}|бала\w{0,4}))?",
    re.U)
_VILLA = re.compile(r"\bвилл\w{0,4}|\bvilla\w{0,2}|\bбунгало|\bbungalow", re.U)           # "вилла" is the same word in Kazakh
_TWO_ROOMS = re.compile(
    r"(?<!\d)(?:2|две|два|two)\s{0,2}(?:комнат\w{0,4}|номер\w{0,4}|rooms?|спальн\w{0,4}|bedrooms?)|\bсмежн\w{0,8}|\bconnecting\b|\badjoining\b|(?<!\d)(?:2|екі)\s{0,2}бөлме\w{0,4}|\bжалғас\w{0,8}",
    re.U)
_MEAL_WORDS = ("питани", "кормят", "кормит", "кормёжк", "кормежк", "meal", "food", "feed you", "feed us", "тамағы", "тамағ", "all inclusive", "все включено", "всё включено", "завтрак", "полупансион", "board", "ультра",
               "тамақтан", "тамақ", "таңғы ас", "пансион", "бәрі кіреді", "барлығы кіреді", "бәрі қосылған")
_QUESTION_WORDS = ("какое", "какой", "какие", "есть ли", "бывает", "везде", "только", "разниц", "что лучше", "what", "which",
                   "are there", "is there", "does", "do they", "правда", "или только",
                   "қандай", "қайсы", "бар ма", "бола ма", "әр жерде", "тек ", "айырма", "шынымен", "ма?", "ба?", "бе?", "пе?")
_SOLO_RE = re.compile(
    r"\b(?:поеду|поехать|еду|полечу|лечу|лететь|отдохнуть|съездить|собираюсь)\s{1,3}(?:один|одна)\b|\b(?:один|одна)\s{1,3}(?:поеду|поехать|еду|полечу|в|на)\b"
    r"|\bжалғыз\s{1,3}(?:барамын|ұшамын|демаламын|барғым|ұшқым|кетемін|баратын|ұшпақпын)",
    re.U)
_ONE_CHILD = re.compile(r"(?:\bи|\+|\bплюс|\band|\bplus|\bwith a|\bс)\s{0,2}(?:один\s{1,2})?(?:ребен\w{0,5}|ребён\w{0,5}|child\b|kid\b)", re.U)
_NEW_YEAR = ("новогод", "новый год", "нового года", "новому году", "новом году", "new year", "новым годом", "жаңа жыл", "жаңажыл")
_WISH_WARM = ("тепл", "warm", "тёпл", "жылы теңіз", "жылы болсын", "жылы ауа", "жылырақ")
_WISH_CALM = ("не ветрен", "без ветр", "безветр", "спокойн", "calm", "not windy", "no wind", "штил", "желсіз", "жел жоқ", "желі жоқ", "жел соқпасын", "жел болмасын", "тыныш")
_WISH_SWIM = ("купан", "купаться", "искупа", "поплав", "swim", "бассейн", "жүзу", "жүзгім", "жүзем", "жүзуге", "шомыл")
_BUDGET_EACH = ("на человека", "на одного", "на каждого", "с человека", "с каждого", "на душу", "на чел", "на персону", "каждому",
                "per person", "per head", "per adult", "each person", "a head", "dollars each", "dollar each", "usd each", "$ each", "$each", "tenge each", "euros each", "million each", "thousand each", "k each", "each one", "each of us", "per traveler", "per traveller",
                "бір адамға", "әр адамға", "адам басына", "бір адамнан", "әрқайсысына")
_BUDGET_ALL = ("на всех", "на всю компанию", "на всю семью", "за всех", "на всю группу", "общий бюджет", "общая сумма", "суммарно",
               "в сумме", "на всех вместе", "in total", "total budget", "all together", "for everyone", "for all of us", "for the whole",
               "overall", "барлығына", "жалпы бюджет", "бәріне", "бәрімізге", "отбасына")
_RESET_DEST = re.compile(
    r"(?:посоветуй\w*|подскажи\w*|предложи\w*|порекомендуй\w*|рекомендуй\w*|подбери\w*|подберите|посоветуете|порекомендуете)\W+"
    r"(?:\w+\W+){0,4}?(?:стран\w*|направлени\w*|куда|вариант\w*|мест\w*)"
    r"|куда\s+(?:лучше\s+|бы\s+)?(?:поехать|лететь|слетать|съездить|отправиться|поедем|полетим)"
    r"|друг\w+\s+(?:направлен\w*|стран\w*|мест\w*|вариант\w*)|передума\w+|не\s+знаю\s+куда|выбер\w+\s+(?:сам|за\s+нас|вы)\b"
    r"|recommend(?:\s+me)?\s+(?:some\s+)?(?:countries|destinations|places)|suggest\s+(?:some\s+)?(?:countries|destinations|places)"
    r"|where\s+(?:should|to)\s+(?:we\s+|i\s+)?(?:go|travel|fly)|(?:another|other)\s+(?:destinations?|countries|country)"
    r"|қай\s+елге|басқа\s+бағыт\w*|бағыт\w*\s+ұсын\w*|ел\w*\s+ұсын\w*",
    re.U)
_PLACES = {"город": "city", "city": "city", "города": "city", "городом": "city", "экскурс": "city", "excursion": "city",
           "море": "sea", "моря": "sea", "sea": "sea", "пляж": "sea", "beach": "sea", "морем": "sea", "пляжем": "sea",
           "қала": "city", "қаланы": "city", "қалада": "city", "қалаға": "city", "экскурсия": "city", "экскурсиялар": "city",
           "теңіз": "sea", "теңізге": "sea", "теңізде": "sea", "теңізден": "sea", "жағажай": "sea", "жағажайда": "sea", "жағажайға": "sea"}


def _has_any(text: str, marks: tuple[str, ...]) -> bool:
    return any(m in text for m in marks)


def _words_to_int(token: str) -> Optional[int]:
    if token.isdigit():
        return int(token)
    if token.startswith("одн") or token.startswith("один"):
        return 1
    return _WORDNUM.get(token)


def _mentions(tokens: list[str]) -> list[tuple[int, Optional[str], Optional[str], Optional[str]]]:
    """(index, supported_country, city, unsupported_name) for every geographic mention, in order."""
    out = []
    i = 0
    while i < len(tokens):
        step = 1
        phrase2 = " ".join(tokens[i:i + 2])
        if i + 1 < len(tokens) and (phrase2 in geo._DEST_EXACT or geo.unsupported_lookup(phrase2) is not None):
            hit = geo.find_destination(tokens[i:i + 2])
            step = 2
        else:
            hit = geo.find_destination(tokens[i:i + 1])
        if hit[0] or hit[2]:
            out.append((i, hit[0], hit[1], hit[2]))
        i += step
    return out


def _cities(tokens: list[str]) -> list[str]:
    found: list[str] = []
    for i, tok in enumerate(tokens):
        city = geo._DEPARTURE_EXACT.get(tok) or geo._CITY_IATA.get(tok)
        if not city:
            for n in (2, 3):
                phrase = " ".join(tokens[i:i + n])
                city = geo._DEPARTURE_EXACT.get(phrase)
                if city:
                    break
        if city and city in DEPARTURE_CITIES and (i == 0 or tokens[i - 1] not in {"в", "во", "на", "to", "in", "at"}):
            if city not in found:
                found.append(city)
    return found


def parse_signals(message: str, today: date, *, focus: bool = False) -> Signals:
    text = " ".join(message[:MAX_LEN].lower().split())
    tokens = geo.tokenize(text)
    sig = Signals()

    # months and the New Year season
    for i, tok in enumerate(tokens):
        m = month_of(tok)
        if m is None:
            continue
        if tok in {"may", "mar", "dec", "sep", "sept", "jun", "oct", "nov", "apr", "aug"} and not (
                (i > 0 and tokens[i - 1] in {"in", "during", "for", "next", "this", "of"})
                or (tok == "may" and i + 1 < len(tokens) and tokens[i + 1] in {"works", "is", "would", "trip", "holiday", "vacation", "tour", "please", "sounds", "suits", "then"})
                or (i + 1 < len(tokens) and tokens[i + 1].isdigit())
                or (i > 0 and tokens[i - 1].isdigit())):
            continue
        if m not in sig.months:
            sig.months.append(m)
    if 5 not in sig.months and (any(t.startswith("майск") for t in tokens) or any(p in text for p in ("may holiday", "may day", "мамыр мерек"))):
        sig.months.append(5)                                  # «на майские» — the May holidays
    sig.new_year = any(p in text for p in _NEW_YEAR)
    if sig.new_year and not sig.months:
        sig.months = [12, 1]

    # exclusions: "Дубай и Египет холодно", "Таиланд не хочу", "без Турции"
    for clause in _CLAUSE.split(text):
        ctoks = geo.tokenize(clause)
        if not ctoks:
            continue
        neg_at = None
        for i, tok in enumerate(ctoks):
            if any(tok.startswith(s) for s in _NEG_AFTER_STEMS) and not (i > 0 and ctoks[i - 1] in {"не", "no", "not"}):
                neg_at = i
                break
            if i + 1 < len(ctoks) and (tok, ctoks[i + 1]) in _NEG_AFTER_PAIRS:
                neg_at = i
                break
        reply_pick = ctoks[0] in _REPLY_WORDS and len(ctoks) > 1 and any(t.startswith(v) for t in ctoks[1:3] for v in _CHOICE_VERBS) \
            and not (ctoks[0] == "не" and ctoks[1] in {"хочу", "хотим", "надо", "нужен", "нужна", "нужно", "хотелось"})
        for i, country, _city, _unsup in _mentions(ctoks):
            if not country:
                continue
            before = ctoks[max(0, i - 3):i]
            near_before = ctoks[max(0, i - 2):i]
            if reply_pick and i > 0 and not any(t in {"без", "кроме", "except", "without", "excluding"} for t in before):
                if country not in sig.picked:
                    sig.picked.append(country)
                continue                                  # «нет покажи испанию также»: the guest PICKS Spain, it is not an exclusion
            if (neg_at is not None and i < neg_at) or any(t in _NEG_BEFORE for t in near_before) or (
                    "не" in before and "хочу" in before):
                if country not in sig.excluded:
                    sig.excluded.append(country)
        # «Испаниясыз», «Испаниясыз-ақ»: the Kazakh «-sız» suffix means «without»
        for tok in ctoks:
            for suf in _NEG_SUFFIXES:
                if tok.endswith(suf) and len(tok) > len(suf) + 3:
                    hit = geo.find_destination([tok[:-len(suf)]]) or (None, None, None)
                    if not hit[0] and tok[:-len(suf)] + "я" in geo._DEST_EXACT:
                        hit = geo.find_destination([tok[:-len(suf)] + "я"])
                    if hit[0] and hit[0] not in sig.excluded:
                        sig.excluded.append(hit[0])

    # «не, Дубай дорого, давай во Вьетнам», «Indonesia is too expensive, let's do Greece», «Индонезия емес, Грекияға барамыз»: the guest REPLACES a place —
    # every supported country named before the last one is dropped (the new one is always named last), unless this is a comparison.
    named = [c for _i, c, _ci, _u in _mentions(tokens) if c]
    distinct = list(dict.fromkeys(named))
    if (len(distinct) >= 2 and distinct[-1] not in sig.excluded and _SWITCH_RE.search(text) and not _COMPARE_RE.search(text)
            and not questions.is_comparison(text, len(distinct), asked=questions.is_question(text))):   # the last-named place is the new one, never a negated one
        for c in distinct[:-1]:
            if c not in sig.excluded and c != named[-1]:
                sig.excluded.append(c)

    # hubs, transfer questions and the destination without hubs / exclusions
    hub_idx: set[int] = set()
    in_through = False
    for i, tok in enumerate(tokens):
        if tok == "арқылы" and i > 0 and kb.HUB_ALIASES.get(tokens[i - 1]):      # Kazakh postposition: "Дубай арқылы"
            hub = kb.HUB_ALIASES[tokens[i - 1]]
            hub_idx.add(i - 1)
            if hub not in sig.hubs:
                sig.hubs.append(hub)
            in_through = False
            continue
        if tok in _THROUGH:
            in_through = True
            continue
        hub = kb.HUB_ALIASES.get(tok)
        if in_through and hub:
            hub_idx.add(i)
            if hub not in sig.hubs:
                sig.hubs.append(hub)
        elif in_through and tok not in _FILLER:
            in_through = False
    sig.hub_mentions = bool(hub_idx)
    sig.asks_transfer = bool(sig.hubs) or any(t in _TRANSFER_NOUNS for t in tokens)
    resolved: tuple[Optional[str], Optional[str], Optional[str]] = (None, None, None)
    for i, country, city, unsup in _mentions(tokens):
        if i in hub_idx or (i + 1) in hub_idx:
            continue
        if country and country in sig.excluded:
            continue
        resolved = (country, city, unsup)
        break
    sig.resolved = resolved
    for i, country, _city, _unsup in _mentions(tokens):
        if country and i not in hub_idx and (i + 1) not in hub_idx and country not in sig.excluded and country not in sig.countries:
            sig.countries.append(country)
            if _city:
                sig.cities[country] = _city
    for i, country, _city, unsup in _mentions(tokens):
        if unsup and not country and i not in hub_idx and unsup not in sig.unsupported_names:
            sig.unsupported_names.append(unsup)
    sig.budget_range = extract_budget_range(text, pe.usd_kzt())
    if _has_any(text, _BUDGET_ALL):
        sig.budget_scope = "all"
    elif _has_any(text, _BUDGET_EACH):
        sig.budget_scope = "each"
    sig.reset_destination = bool(_RESET_DEST.search(text)) and not any(c for _i, c, _ci, _u in _mentions(tokens) if c)
    sig.text = text
    if _ASIA_RE.search(text) and not sig.countries:
        sig.region = "asia"
    sig.question = questions.classify(text, n_countries=len(sig.countries), n_unsupported=len(sig.unsupported_names), n_tokens=len(tokens), focus=focus)
    framed = _QUESTION_FRAME.sub(" ", text)
    sig.advice_request = ((bool(_ADVICE_REQ.search(framed)) or (bool(_DESIRE.search(framed)) and not _INFO_VERBS.search(framed)) or bool(sig.region and not sig.asks_meal and sig.question in (None, questions.AVAILABILITY)))
                          and sig.question not in questions.GENERAL_TYPES)
    sig.planning = bool(_PLAN_DATA.search(text)) and not _ARITH.search(text)
    sig.info_question = (questions.is_strong_question(text) and not sig.advice_request and not sig.planning and not sig.any and not sig.countries and not sig.solo and not sig.one_child
                         and not sig.unsupported_names and not sig.budget_range and not sig.hubs and not sig.interest)
    if sig.question == questions.FLIGHT and not sig.hubs:
        sig.asks_transfer = False                  # «с пересадкой?» is a flight question: the flight answer covers the connection
    name = resolved[2]
    if name and name in kb.ADVICE_ONLY_BY_NAME:
        sig.interest = kb.ADVICE_ONLY_BY_NAME[name]

    # wishes
    if any(p in text for p in _WISH_WARM):
        sig.wishes.append("warm")
    if any(p in text for p in _WISH_CALM):
        sig.wishes.append("calm")
    if any(p in text for p in _WISH_SWIM):
        sig.wishes.append("swim")
    places = {_PLACES[t] for t in tokens if t in _PLACES}
    if {"city", "sea"} <= places:
        sig.wishes += ["city", "sea"]
    elif places == {"sea"}:
        sig.wishes.append("sea")

    # date ranges: "1–7 января" is a stay; "прилёт 11–12 апреля" is a flexible arrival
    for m in _DAY_MONTH.finditer(text):
        month = month_of(m.group(3))
        d1, d2 = int(m.group(1)), int(m.group(2))
        if not month or not (1 <= d1 < d2 <= 31):
            continue
        start = _roll_year(month, d1, today)
        end = _safe_date(start.year, month, d2) if start else None
        if not start or not end:
            continue
        before = text[max(0, m.start() - 18):m.start()]
        if (end - start).days <= 3 and any(c in before for c in _ARRIVAL_CUE):
            sig.arrival_window = (start, end)
        else:
            sig.date_range = (start, end)
        break
    else:
        m2 = _DAY_MONTH_X2.search(text)
        if m2:
            mo1, mo2 = month_of(m2.group(2)), month_of(m2.group(4))
            if mo1 and mo2:
                start = _roll_year(mo1, int(m2.group(1)), today)
                if start:
                    end = _safe_date(start.year + (1 if mo2 < mo1 else 0), mo2, int(m2.group(3)))
                    if end and 0 < (end - start).days <= 60:
                        sig.date_range = (start, end)
    latest = _LATEST.search(text)
    if latest:
        sig.latest_day = int(latest.group(1))
        sig.latest_month = month_of(latest.group(2)) if latest.group(2) else None
    explicit_day = sig.date_range is not None or sig.arrival_window is not None or bool(
        re.search(r"\d{1,2}[./]\d{1,2}", text) or re.search(r"\d{4}-\d{2}-\d{2}", text))
    for i, tok in enumerate(tokens):
        if month_of(tok) is None:
            continue
        for j in (i - 1, i + 1):
            if 0 <= j < len(tokens) and tokens[j].isdigit() and len(tokens[j]) <= 2:
                after = tokens[j + 1] if j > i and j + 1 < len(tokens) else ""
                if not (after and _starts(after, _NOT_A_DAY_AFTER)):
                    explicit_day = True
    sig.month_only = bool(sig.months) and not explicit_day and not sig.new_year

    # children's ages "12 и 8 лет"
    runs = child_age_runs(tokens)
    ages_match = _AGES_LIST.search(text)
    if runs:
        sig.child_ages = runs[0][0]                       # «3 ребенка 3 5 и 7 лет» -> [3, 5, 7]: an age equal to the count is still an age
    elif ages_match:
        found = [int(x) for x in re.findall(r"\d{1,2}", ages_match.group(0))]
        if all(0 <= a <= 17 for a in found):
            sig.child_ages = found

    # accommodation: villa / two rooms with a split party
    if _VILLA.search(text):
        sig.accommodation = "villa"
    if _TWO_ROOMS.search(text):
        sig.accommodation = "two_rooms"
    if sig.accommodation or "комнат" in text or "номер" in text:
        groups: list[RoomGroup] = []
        for m in _ROOM_GROUP.finditer(text):
            adults = _words_to_int(m.group(1))
            has_child = bool(re.search(r"(?:ребен|ребён|дет|child|kid)", m.group(0)))
            children = (_words_to_int(m.group(2)) or 1) if m.group(2) else (1 if has_child else 0)
            if adults and 1 <= adults <= 6 and children is not None and 0 <= children <= 5:
                groups.append(RoomGroup(adults=adults, children=children))
        if len(groups) >= 2 and sig.accommodation is None:
            sig.accommodation = "two_rooms"
        if len(groups) >= 2 or (groups and sig.accommodation):
            sig.rooms = groups[:4]

    # sightseeing questions: answered from the landmark table for the country that was named
    sig.asks_sights = sights.asks_sights(text)

    # meal questions
    sig.explicit_meal = any(w in text for w in ("пересчита", "посчита", "с питанием", "хочу all", "нужен all", "нужно all", "recalculate", "re-price", "reprice", "price it with"))
    if any(w in text for w in _MEAL_WORDS) and (focus or "?" in message or any(w in text for w in _QUESTION_WORDS) or questions.is_strong_question(text)
                                                          or re.search(r"\bкак\b|\bқалай\b|\bhow\b|\bwhat\b|\bчто\b|\bвходит\b|\bвходят\b|^\s*(?:is|are|does|do|can)\s+(?:it|that|this|the|there|they)\b", text)):
        sig.asks_meal = True
        for region, words in kb.MEAL_REGION_WORDS.items():
            if any(w in text for w in words):
                sig.meal_regions.append(region)
        for _i, country, city, unsup in _mentions(tokens):
            if country:
                for key in kb.COUNTRY_TO_KEYS.get(country, ()):
                    if city and city == kb.DESTINATIONS[key].city_name:
                        sig.meal_regions.append(key)
                        break
                else:
                    sig.meal_regions.extend(kb.COUNTRY_TO_KEYS.get(country, ())[:1])
            elif unsup in kb.ADVICE_ONLY_BY_NAME:
                sig.meal_regions.append(kb.ADVICE_ONLY_BY_NAME[unsup])
        sig.meal_regions = list(dict.fromkeys(sig.meal_regions))

    # departure flexibility: "из Астаны, но если из Алматы дешевле", "из Астаны или Алматы"
    cities = _cities(tokens)
    if cities:
        sig.departure_primary = cities[0]
        sig.departure_alts = cities[1:3]

    sig.solo = bool(_SOLO_RE.search(text))
    sig.one_child = bool(_ONE_CHILD.search(text))
    return sig


# ── repairing the slots ──────────────────────────────────────────────────────
def sanitize(slots: ExtractedTravelSlots, sig: Signals, today: date) -> ExtractedTravelSlots:
    upd: dict = {}
    country, city, unsup = sig.resolved
    ext_country = slots.destination_country
    clear_destination = False
    if sig.question == questions.COMPARISON and (sig.countries or sig.unsupported_names):
        # «Мальдивы или Бали, что лучше?»: the guest is comparing, nothing is chosen. NO destination is saved (not even the first one named,
        # not an earlier pick) until a later message names one country explicitly.
        upd["destination_country"], upd["destination_city"] = None, None
        clear_destination = True
    elif sig.question in questions.GENERAL_TYPES and not sig.countries:
        # «кто президент США», «как работает сайт»: a place named in passing is not a destination change, the slots stay as they are
        upd["destination_country"], upd["destination_city"] = None, None
    elif sig.interest:                                          # a place we only advise on: remember it, drop any stale pick
        upd["destination_country"], upd["destination_city"] = None, None
        clear_destination = True
    elif sig.hub_mentions or sig.excluded:
        if country and (ext_country in sig.excluded or sig.hub_mentions):
            upd["destination_country"], upd["destination_city"] = country, city
        elif ext_country in sig.excluded:
            upd["destination_country"], upd["destination_city"] = None, None
            clear_destination = True
        elif sig.hub_mentions and ext_country is not None and not country:
            upd["destination_country"], upd["destination_city"] = None, None   # the "country" was only the hub city
    if clear_destination:
        upd["reset_slots"] = [*slots.reset_slots, "destination_country", "destination_city"]
    if (slots.check_in is not None and slots.check_in == today and not re.search(r"\d|сегодня|today|бүгін", sig.text) and not sig.date_range and not sig.arrival_window and not sig.months
            and not sig.new_year):
        upd["check_in"] = None                               # an LLM «departure today» that the guest never said (seen on a bare «багаж кіре ме»): nobody flies today
    if sig.date_range:
        start, end = sig.date_range
        upd["check_in"], upd["nights"] = start, max(1, (end - start).days)
    elif sig.arrival_window:
        upd["check_in"] = sig.arrival_window[0]
    if sig.child_ages and len(sig.child_ages) <= 5:
        upd["children_ages"] = sig.child_ages
        upd["children"] = max(slots.children or 0, len(sig.child_ages))
    if sig.one_child and slots.children is None and not sig.child_ages and not slots.children_ages:
        upd["children"] = 1
    if sig.rooms:
        adults = sum(g.adults for g in sig.rooms)
        children = sum(g.children for g in sig.rooms)
        if adults + children <= 20:
            upd["adults"], upd["children"] = adults, children
            if children == 0:
                upd["children_ages"] = []
    elif sig.solo and slots.adults is None:
        upd["adults"] = 1
    if sig.asks_meal and not _explicit_meal_request(sig):
        upd["meal_plan"] = None                              # "только завтраки?" is a question, not a request for BB
    return slots.model_copy(update=upd) if upd else slots


def _explicit_meal_request(sig: Signals) -> bool:
    return sig.explicit_meal


def apply_signals(ctx: TravelContext, sig: Signals, *, ext_destination: Optional[str], ext_check_in: Optional[date],
                  today: date, ext_budget: Optional[int] = None) -> TravelContext:
    data = ctx.model_dump()
    if sig.reset_destination and not ext_destination:
        # "нет, давай 3 человека и посоветуй страны": the earlier destination is forgotten completely
        data["destination_country"] = None
        data["destination_city"] = None
        data["interest_destination"] = None
    if sig.budget_range and (ext_budget is None or ext_budget == sig.budget_range[1]):
        data["budget_min_kzt"], data["budget_kzt"] = sig.budget_range              # the corridor, even when an LLM kept only one bound
        data["budget_per_person"], data["budget_each_kzt"] = False, None
        ext_budget = sig.budget_range[1]
    if ext_budget is not None and sig.budget_scope == "each":
        data["budget_per_person"] = True                                           # "3 млн на человека": the party may not be known yet
    if data["budget_per_person"] and data["adults"] and data["budget_kzt"]:
        guests = data["adults"] + data["children"]
        data["budget_each_kzt"] = data["budget_kzt"]
        data["budget_kzt"] = min(data["budget_kzt"] * guests, 10**10)
        if data["budget_min_kzt"]:
            data["budget_min_kzt"] = min(data["budget_min_kzt"] * guests, 10**10)
        data["budget_per_person"] = False
    excluded = [c for c in data["excluded_countries"] if not (ext_destination == c and c not in sig.excluded) and c not in sig.picked]
    data["excluded_countries"] = list(dict.fromkeys([*excluded, *sig.excluded]))[:12]
    if data["destination_country"] in data["excluded_countries"]:
        data["destination_country"] = None
        data["destination_city"] = None
    data["wishes"] = list(dict.fromkeys([*data["wishes"], *sig.wishes]))[:5]
    if sig.months:
        data["travel_month"] = sig.months[0] if not sig.new_year else 12
    if sig.new_year:
        data["new_year"] = True
    if ext_check_in is not None:                          # this message set the date: exact unless only a month was named
        data["date_is_approx"] = bool(sig.month_only)
    if sig.accommodation:
        data["accommodation"] = sig.accommodation
    if sig.rooms:
        data["rooms"] = [g.model_dump() for g in sig.rooms]
    if sig.departure_alts:
        primary = data["departure_city"] or sig.departure_primary
        alts = [c for c in sig.departure_alts if c != primary]
        data["departure_alt_cities"] = list(dict.fromkeys([*data["departure_alt_cities"], *alts]))[:5]
        if data["departure_city"] is None and sig.departure_primary:
            data["departure_city"] = sig.departure_primary
    if data["departure_city"] in data["departure_alt_cities"]:
        data["departure_alt_cities"].remove(data["departure_city"])
    if sig.arrival_window:
        data["latest_check_in"] = sig.arrival_window[1]
    elif sig.latest_day and data["check_in"]:
        base: date = data["check_in"]
        month = sig.latest_month or base.month
        year = base.year + (1 if month < base.month else 0)
        latest = _safe_date(year, month, sig.latest_day)
        if latest and latest >= base:
            data["latest_check_in"] = latest
    if sig.hubs and len(sig.hubs) == 1:
        data["transfer_hub"] = sig.hubs[0]
    if sig.interest:
        data["interest_destination"] = sig.interest
    elif data["destination_country"]:
        data["interest_destination"] = None
    from pydantic import ValidationError
    try:
        return TravelContext.model_validate(data)
    except ValidationError:
        return ctx


# ── advice ───────────────────────────────────────────────────────────────────
@dataclass
class Advice:
    tags: list[str] = field(default_factory=list)
    before: list[str] = field(default_factory=list)          # paragraphs placed ahead of a search result
    after: list[str] = field(default_factory=list)           # notes after a search result
    incomplete: str = ""                                     # complete reply when no search ran (no template)
    handles_unsupported: bool = False                        # the advice already explains an unsupported destination
    suggested: list[str] = field(default_factory=list)       # catalogue countries shown this turn (recommended or compared): the focus of the next question


def budget_text(ctx: TravelContext, lang: str) -> str:
    """The budget as the guest should see it: «3 000 000 – 4 000 000 ₸» for a corridor, one figure otherwise,
    with a note when it was converted from a per-person amount."""
    if not ctx.budget_kzt:
        return ""
    core = f"{_money(ctx.budget_min_kzt)} – {_money(ctx.budget_kzt)} ₸" if ctx.budget_min_kzt else f"{_money(ctx.budget_kzt)} ₸"
    if ctx.budget_per_person:       # the party is not known yet: still per person
        return core + _pick(lang, " на человека", " per person", " бір адамға")
    if ctx.budget_each_kzt:
        return core + _pick(lang, f" на всех (до {_money(ctx.budget_each_kzt)} ₸ на человека)",
                            f" for everyone (up to {_money(ctx.budget_each_kzt)} ₸ per person)",
                            f" барлығына (бір адамға {_money(ctx.budget_each_kzt)} ₸ дейін)")
    return core


def _money(v: int) -> str:
    return msg.money(v)


def _names(lang: str, countries: list[str]) -> str:
    return ", ".join(msg.COUNTRY_NAMES[_lg(lang)].get(c, c) for c in countries)


def _summary_kk(ctx: TravelContext) -> str:
    parts: list[str] = []
    if ctx.destination_country:
        parts.append(msg.COUNTRY_NAMES["kk"][ctx.destination_country] + (f" ({ctx.destination_city})" if ctx.destination_city else ""))
    elif ctx.interest_destination:
        parts.append(kb.dest_name(kb.DESTINATIONS[ctx.interest_destination], "kk"))
    if ctx.new_year and ctx.check_in is None:
        parts.append("Жаңа жыл мерекесі")
    if ctx.check_in and ctx.nights:
        end = ctx.check_in + timedelta(days=ctx.nights)
        label = f"{msg.date_label('kk', ctx.check_in)} – {msg.date_label('kk', end)}"
        if ctx.date_is_approx and ctx.travel_month:
            label = f"{KK_IN_MONTH[ctx.travel_month - 1]} (бағдар — {msg.date_label('kk', ctx.check_in)})"
        parts.append(f"{label}, {msg.nights_label('kk', ctx.nights)}")
    elif ctx.check_in and ctx.date_is_approx and ctx.travel_month:
        parts.append(KK_IN_MONTH[ctx.travel_month - 1])
    elif ctx.check_in:
        parts.append(msg.date_label("kk", ctx.check_in))
    elif ctx.travel_month and not ctx.new_year:
        parts.append(KK_IN_MONTH[ctx.travel_month - 1])
    if ctx.nights and not ctx.check_in:
        parts.append(msg.nights_label("kk", ctx.nights))
    if ctx.adults:
        party = msg.party_line("kk", ctx.adults, ctx.children)
        if ctx.children_ages:
            party += f" ({', '.join(str(a) for a in ctx.children_ages)} жаста)"
        parts.append(party)
    if ctx.rooms and len(ctx.rooms) > 1:
        rooms = " + ".join(f"{g.adults}+{g.children}" if g.children else f"{g.adults}" for g in ctx.rooms)
        parts.append(f"{len(ctx.rooms)} бөлме ({rooms})")
    if ctx.departure_city:
        alts = [CITY_FROM_KK[c] for c in ctx.departure_alt_cities]
        parts.append(f"{CITY_FROM_KK[ctx.departure_city]} ұшу" + (f" ({', '.join(alts)} ұшумен де салыстырамын)" if alts else ""))
    if ctx.latest_check_in and ctx.check_in:
        parts.append(f"ең кеші {msg.date_label('kk', ctx.latest_check_in)} күні келу")
    if ctx.budget_kzt:
        parts.append(budget_text(ctx, "kk"))
    if ctx.excluded_countries:
        parts.append("қарастырылмайды: " + _names("kk", ctx.excluded_countries))
    wishes = {"warm": "жылы теңіз", "calm": "желсіз ауа райы", "swim": "теңізде жүзу", "city": "қалалық бағдарлама"}
    wish_text = [wishes[w] for w in ctx.wishes if w in wishes]
    if wish_text:
        parts.append(", ".join(wish_text))
    return f"{msg.T['kk']['understood']} " + "; ".join(parts) + "." if parts else ""


def summary(ctx: TravelContext, lang: str) -> str:
    if _lg(lang) == "kk":
        return _summary_kk(ctx)
    lg = _lg(lang)
    en = lg == "en"
    parts: list[str] = []
    if ctx.destination_country:
        parts.append(msg.COUNTRY_NAMES["en" if en else "ru"][ctx.destination_country] + (f" ({ctx.destination_city})" if ctx.destination_city else ""))
    elif ctx.interest_destination:
        parts.append(kb.DESTINATIONS[ctx.interest_destination].en if en else kb.DESTINATIONS[ctx.interest_destination].ru)
    if ctx.new_year and ctx.check_in is None:
        parts.append("New Year holidays" if en else "новогодние праздники")
    if ctx.check_in and ctx.nights:
        end = ctx.check_in + timedelta(days=ctx.nights)
        label = f"{msg.date_label('en' if en else 'ru', ctx.check_in)} – {msg.date_label('en' if en else 'ru', end)}"
        if ctx.date_is_approx and ctx.travel_month:
            label = (f"in {_EN_MONTH[ctx.travel_month - 1]} (about {msg.date_label('en', ctx.check_in)})" if en
                     else f"в {_RU_PREP[ctx.travel_month - 1]} (ориентир — {msg.date_label('ru', ctx.check_in)})")
        parts.append(label + (f", {ctx.nights} nights" if en else f", {msg.nights_label('ru', ctx.nights)}"))
    elif ctx.check_in and ctx.date_is_approx and ctx.travel_month:
        parts.append(f"in {_EN_MONTH[ctx.travel_month - 1]}" if en else f"в {_RU_PREP[ctx.travel_month - 1]}")
    elif ctx.check_in:
        parts.append(msg.date_label("en" if en else "ru", ctx.check_in))
    elif ctx.travel_month and not ctx.new_year:
        parts.append(f"in {_EN_MONTH[ctx.travel_month - 1]}" if en else f"в {_RU_PREP[ctx.travel_month - 1]}")
    if ctx.nights and not ctx.check_in:
        parts.append(f"{ctx.nights} nights" if en else msg.nights_label("ru", ctx.nights))
    if ctx.adults:
        party = msg.party_line("en" if en else "ru", ctx.adults, ctx.children)
        if ctx.children_ages:
            ages = ", ".join(str(a) for a in ctx.children_ages)
            party += f" (ages {ages})" if en else f" ({ages} лет)"
        parts.append(party)
    if ctx.rooms and len(ctx.rooms) > 1:
        rooms = " + ".join(f"{g.adults}+{g.children}" if g.children else f"{g.adults}" for g in ctx.rooms)
        parts.append(f"{len(ctx.rooms)} rooms ({rooms})" if en else f"{len(ctx.rooms)} номера ({rooms})")
    if ctx.departure_city:
        city = msg.CITY_NAMES["en"][ctx.departure_city] if en else msg.CITY_FROM_RU[ctx.departure_city]
        alts = [msg.CITY_NAMES["en"][c] if en else msg.CITY_FROM_RU[c] for c in ctx.departure_alt_cities]
        if en:
            parts.append(f"departing {city}" + (f" (also checking {', '.join(alts)})" if alts else ""))
        else:
            parts.append(f"вылет из {city}" + (f" (сравню с вылетом из {', '.join(alts)})" if alts else ""))
    if ctx.latest_check_in and ctx.check_in:
        parts.append(f"arrival no later than {msg.date_label('en', ctx.latest_check_in)}" if en
                     else f"прилёт не позже {msg.date_label('ru', ctx.latest_check_in)}")
    if ctx.budget_kzt:
        parts.append(budget_text(ctx, "en" if en else "ru"))
    if ctx.excluded_countries:
        parts.append(("not " if en else "без: ") + _names("en" if en else "ru", ctx.excluded_countries))
    wishes = {"warm": ("warm sea", "тёплое море"), "calm": ("no strong wind", "без сильного ветра"),
              "swim": ("swimming", "купание"), "city": ("city programme", "городская программа")}
    wish_text = [wishes[w][0 if en else 1] for w in ctx.wishes if w in wishes]
    if wish_text:
        parts.append(", ".join(wish_text))
    if not parts:
        return ""
    return ("Noted: " if en else "Принято: ") + "; ".join(parts) + "."


def has_period(ctx: TravelContext) -> bool:
    """True only when the guest actually named a date, a month or New Year. Never invent a season."""
    return bool(ctx.check_in or ctx.travel_month or ctx.new_year)


ALL_YEAR = list(range(1, 13))


def _months_of(ctx: TravelContext, today: date) -> list[int]:
    """Months used for scoring. Without any named period every month counts (a year-round view), not a guessed one."""
    if ctx.new_year and ctx.check_in is None:
        return [12, 1]
    if ctx.check_in:
        end = ctx.check_in + timedelta(days=max(0, (ctx.nights or 7) - 1))
        months = [ctx.check_in.month]
        if end.month != ctx.check_in.month:
            months.append(end.month)
        return months
    if ctx.travel_month:
        return [ctx.travel_month]
    return list(ALL_YEAR)


def _score(dest: kb.Dest, months: list[int], ctx: TravelContext) -> float:
    s = 2.0 * kb.month_score(dest, months)
    calm = kb.calm_score(dest, months)
    s += calm * (1.4 if "calm" in ctx.wishes else 0.4)
    if "city" in ctx.wishes:
        s += dest.city * (2.5 if "sea" in ctx.wishes else 1.3)
    if ctx.children:
        s += dest.family * 0.6
    if kb.month_score(dest, months) < 2 and ({"warm", "swim"} & set(ctx.wishes)):
        s -= 3.0
    s -= 0.15 * dest.tier
    return s


def recommend_destinations(ctx: TravelContext, today: date, *, limit: int = 3, region: Optional[str] = None) -> list[kb.Dest]:
    months = _months_of(ctx, today)
    excluded = set(ctx.excluded_countries)
    keys = [k for k in kb.RECOMMENDABLE if k in kb.ASIA_KEYS] if region == "asia" else list(kb.RECOMMENDABLE)
    pool = [kb.DESTINATIONS[k] for k in keys if kb.DESTINATIONS[k].country not in excluded]
    ranked = sorted(pool, key=lambda d: -_score(d, months, ctx))
    floor = 1 if "city" in ctx.wishes else 2                 # sea + city: a cool-sea city break still qualifies
    good = [d for d in ranked if kb.month_score(d, months) >= floor]
    chosen = good[:limit] if len(good) >= 2 else ranked[:limit]
    # keep the list varied: one entry per country
    seen: set[str] = set()
    unique = []
    for d in chosen + ranked:
        if d.country in seen:
            continue
        seen.add(d.country or d.key)
        unique.append(d)
        if len(unique) >= limit:
            break
    if ctx.budget_kzt and unique and not any(d.tier == 1 for d in unique):
        cheap = next((d for d in ranked if d.tier == 1 and kb.month_score(d, months) >= 1 and d not in unique), None)
        if cheap is not None:                                  # a budget was given: always offer one budget-friendly option
            unique = [*unique[:limit - 1], cheap]
    return unique


def _period_label(ctx: TravelContext, lang: str) -> str:
    """Empty string when the guest named no period: callers must then drop every season phrase."""
    en = _lg(lang) == "en"
    if not has_period(ctx):
        return ""
    if ctx.new_year and ctx.check_in is None:
        return _pick(lang, "на Новый год", "over New Year", "Жаңа жыл мерекесі кезінде")
    month = _months_of(ctx, date.today())[0]
    if _lg(lang) == "kk":
        return KK_IN_MONTH[month - 1]
    return f"in {_EN_MONTH[month - 1]}" if en else f"в {_RU_PREP[month - 1]}"


def _why_not_lines(ctx: TravelContext, today: date, lang: str) -> str:
    """Short expert confirmation for places the client doubted (excluded) when their season really is cool/windy."""
    lg = _lg(lang)
    if not has_period(ctx):
        return ""
    months = _months_of(ctx, today)
    lines = []
    for country in ctx.excluded_countries:
        for key in kb.COUNTRY_TO_KEYS.get(country, ())[:1]:
            d = kb.DESTINATIONS[key]
            if kb.month_score(d, months) < 2:
                note = kb.note_for(d, months[0], lg)
                lines.append(f"{kb.dest_name(d, lg)}: {note}" if note else kb.dest_name(d, lg))
    if not lines:
        return ""
    head = _pick(lang, "Ваши сомнения по этим направлениям оправданны: ", "You are right to doubt these for your dates — ",
                 "Бұл бағыттар бойынша күмәніңіз орынды: ")
    return head + "; ".join(lines) + "."


def _recommendation_block(ctx: TravelContext, today: date, lang: str, probe: Optional[Probe], region: Optional[str] = None) -> tuple[str, list[kb.Dest]]:
    en = _lg(lang) == "en"
    kk = _lg(lang) == "kk"
    lg = _lg(lang)
    recs = recommend_destinations(ctx, today, region=region)
    months = _months_of(ctx, today)
    period = _period_label(ctx, lang)
    wish_ru, wish_en, wish_kk = [], [], []
    if "warm" in ctx.wishes or "swim" in ctx.wishes:
        wish_ru.append("тёплое море для купания"); wish_en.append("a warm sea for swimming"); wish_kk.append("жүзуге жылы теңіз")
    if "calm" in ctx.wishes:
        wish_ru.append("без сильного ветра"); wish_en.append("no strong wind"); wish_kk.append("жел соқпайтын ауа райы")
    if "city" in ctx.wishes and "sea" in ctx.wishes:
        wish_ru.append("море и город"); wish_en.append("sea and city"); wish_kk.append("теңіз бен қала")
    if not period:                                   # no month named: popular all-year options, no season claims
        if kk:
            head = ("Айын әлі атамағандықтан, алдымен танымал бағыттарды көрсетейін" + (f" ({', '.join(wish_kk)})" if wish_kk else "") + " — айды айтсаңыз, қайсысы сол кезде ең жақсы екенін нақтылаймын:")
        elif en:
            head = "You have not named a month yet, so here are popular options" + (f" ({', '.join(wish_en)})" if wish_en else "") + " — tell me when you plan to fly and I will say which fits that month best:"
        else:
            head = "Месяц вы пока не называли, поэтому покажу популярные направления" + (f" ({', '.join(wish_ru)})" if wish_ru else "") + " — назовите, когда планируете лететь, и я подскажу, какое лучше в этот месяц:"
    elif kk:
        head = (f"Сапар мерзіміңізді ({period})" + (f" және тілектеріңізді — {', '.join(wish_kk)} —" if wish_kk else "")
                + " ескеріп, мына бағыттарды қарастырар едім:")
    elif en:
        head = f"For your dates ({period})" + (f" and wishes — {', '.join(wish_en)} —" if wish_en else "") + " I would look at:"
    else:
        head = f"С учётом сезона ({period})" + (f" и ваших пожеланий — {', '.join(wish_ru)} —" if wish_ru else "") + " я бы рассматривал:"
    lines = []
    for i, d in enumerate(recs, 1):
        note = kb.note_for(d, months[0], lg) if period else ""
        pitch = kb.dest_pitch(d, lg)
        price = ""
        if probe and d.priced and d.country:
            value = probe(d.country, ctx, d.city_name)
            if value:
                price = _pick(lang, f" Пакет от {_money(value)} ₸ на вашу компанию.", f" Package from {_money(value)} ₸ for your party.",
                              f" Сіздің құрамға пакет {_money(value)} ₸-ден басталады.")
        extra = ""
        if not d.priced:
            extra = _pick(lang, " Автоматический расчёт по этому курорту пока недоступен — отели подберёт менеджер.",
                          " Automatic pricing for this resort is not available yet — a manager will pick hotels by hand.",
                          " Бұл курорт бойынша автоматты есептеу әзірге қолжетімсіз — қонақ үйлерді менеджер қолмен таңдайды.")
        lines.append(f"{i}. {kb.dest_name(d, lg)} — {note + '; ' if note else ''}{pitch}.{price}{extra}")
    return head + "\n" + "\n".join(lines), recs


def _missing_after_choice(ctx: TravelContext) -> list[str]:
    return [m for m in ctx.blocking_missing_fields() if m not in ("destination_country", "children_ages")]


_ASK_ITEMS = {
    "ru": {"check_in": "даты вылета (хотя бы приблизительные)", "nights": "сколько ночей", "adults": "сколько взрослых летит"},
    "en": {"check_in": "departure dates (approximate is fine)", "nights": "how many nights", "adults": "how many adults are travelling"},
    "kk": {"check_in": "ұшу күндері (шамамен болса да)", "nights": "неше түнге", "adults": "неше ересек ұшады"},
}


def follow_up(ctx: TravelContext, lang: str, *, asking_destination: bool, budget_hint: bool = True, recs_shown: bool = True,
              soft: bool = False) -> str:
    """One natural question; never the old template. Mentions only what is still unknown, at most three things."""
    en = _lg(lang) == "en"
    lg = _lg(lang)
    asks = [_ASK_ITEMS[lg][m] for m in _missing_after_choice(ctx)]
    if "children_ages" in ctx.blocking_missing_fields():
        n = ctx.children - len(ctx.children_ages)
        asks.append(_pick(lang, "возраст каждого ребёнка" if n > 1 else "возраст ребёнка",
                          f"the age of {'each child' if n > 1 else 'the child'}",
                          "әр баланың жасы" if n > 1 else "баланың жасы"))
    pieces = []
    if asking_destination and not recs_shown and asks and soft:
        # one invitation instead of two: name the destination (or ask for advice) and the rest
        return _pick(lang, "Если хотите, подберу пакет — назовите направление (или попросите совет) и подскажите, пожалуйста: ",
                     "If you like, I can pick a package — name a destination (or ask for advice) and tell me: ",
                     "Қаласаңыз, пакетті таңдап беремін — бағытты атаңыз (немесе кеңес сұраңыз) және айтыңызшы: ") + "; ".join(asks) + "."
    if asking_destination and recs_shown:
        pieces.append(_pick(lang, "Какое из направлений вам ближе?", "Which of these appeals to you most?",
                            "Осы бағыттардың қайсысы сізге жақынырақ?"))
    elif asking_destination:
        pieces.append(_pick(lang, "В каком направлении посмотрим? Назовите — и я сразу посчитаю пакет.",
                            "Which destination should we look at? Tell me and I will price a package right away.",
                            "Қай бағытты қарастырамыз? Атаңыз — пакетті бірден есептеймін."))
    if asks and soft:
        # after a direct answer: an invitation, not a demand
        pieces.append(_pick(lang, "Если хотите, посчитаю точный пакет — подскажите, пожалуйста: ",
                            "If you like, I can price an exact package — just tell me: ",
                            "Қаласаңыз, нақты пакетті есептеймін — айтыңызшы: ") + "; ".join(asks) + ".")
    elif asks:
        pieces.append(_pick(lang, "Чтобы посчитать пакет, подскажите ещё: ", "To price a package, please also tell me: ",
                            "Пакетті есептеу үшін тағы мыналарды айтыңыз: ") + "; ".join(asks) + ".")
    elif asking_destination and recs_shown:
        pieces.append(_pick(lang, "Скажите — и я сразу посчитаю пакеты.", "Tell me and I will price the packages right away.",
                            "Айтсаңыз — пакеттерді бірден есептеймін."))
    if budget_hint and ctx.budget_kzt is None and not asks:
        pieces.append(_pick(lang, "Бюджет можно не называть — покажу варианты в разных ценовых сегментах, а потом сузим подборку.",
                            "You can skip the budget: I will show options in different price segments and then narrow them down.",
                            "Бюджетті атамауға да болады: әртүрлі баға сегменттеріндегі нұсқаларды көрсетемін, кейін таңдауды тарылтамыз."))
    return " ".join(pieces)


def destination_comment(ctx: TravelContext, today: date, lang: str) -> str:
    en = _lg(lang) == "en"
    if not ctx.destination_country:
        return ""
    keys = kb.COUNTRY_TO_KEYS.get(ctx.destination_country, ())
    if not keys:
        return ""
    d = kb.DESTINATIONS[keys[0]]
    if ctx.destination_city:
        for key in keys:
            if kb.DESTINATIONS[key].city_name == ctx.destination_city:
                d = kb.DESTINATIONS[key]
    months = _months_of(ctx, today)
    period = _period_label(ctx, lang)
    if not period:
        return ""
    note = kb.note_for(d, months[0], _lg(lang))
    if not note:
        return ""
    if _lg(lang) == "kk":
        return f"{kb.dest_name(d, 'kk').split(',')[0]}, {period} — {note}."
    return f"{kb.dest_name(d, _lg(lang))} {period}: {note}."


def transfer_block(ctx: TravelContext, sig: Signals, lang: str) -> str:
    en = _lg(lang) == "en"
    kk = _lg(lang) == "kk"
    lg = _lg(lang)
    hubs = sig.hubs or ([ctx.transfer_hub] if ctx.transfer_hub else ["istanbul", "dubai"])
    dest_key = ctx.interest_destination or sig.interest
    dest = kb.DESTINATIONS[dest_key] if dest_key else None
    if ctx.departure_city:
        origin = msg.CITY_NAMES["en"][ctx.departure_city] if en else msg.CITY_NAMES["kk"][ctx.departure_city] if kk else msg.CITY_FROM_RU[ctx.departure_city]
    else:
        origin = _pick(lang, "Астаны или Алматы", "Astana or Almaty", "Астана немесе Алматы")
    target = kb.dest_name(dest, lg) if dest else (
        _names(lang, [ctx.destination_country]) if ctx.destination_country else _pick(lang, "место назначения", "your destination", "бағытыңыз"))
    lines = []
    for key in hubs:
        h = kb.HUBS[key]
        lines.append(f"• {kb.hub_name(h, lg)}: {kb.hub_text(h, lg)}.")
    if kk:
        head = f"Ауысып ұшу ({origin} → {target}) былай ұйымдастырылады:"
        tail = ("Жалпы ереже: бір билетпен алған дұрыс (бірінші рейс кешіксе, багаж бен қорғаныс сақталады); билеттер бөлек болса, ауысуға кемінде 3 сағат қалдырыңыз. "
                "Кесте мен баға өзгеріп тұрады, сондықтан брондау алдында менеджер оларды тексереді.")
    elif en:
        head = f"A connection on the way from {origin} to {target} works like this:"
        tail = ("In general: book it as ONE ticket (through-checked baggage and protection if the first flight is late); allow 3+ hours if you must change "
                "tickets yourself. Exact timetables and fares change, so a manager will verify them before booking.")
    else:
        head = f"Как устроена стыковка по пути из {origin} в {target}:"
        tail = ("Общее правило: лучше брать единым билетом (сквозной багаж и защита, если первый рейс опоздает); если билеты раздельные — закладывайте от 3 часов. "
                "Расписание и цены меняются, поэтому менеджер проверит их перед бронированием.")
    pieces = [head, *lines, tail]
    if dest is not None and dest.country is None:
        pieces.append(_pick(
            lang,
            "Пакеты на это направление пока не входят в автоматический расчёт — менеджер посчитает вручную; для мгновенного расчёта могу показать похожие пляжные направления.",
            "Packages to this destination are not in the automatic search yet — a manager will price them by hand; "
            "for an instant calculation I can show similar beach destinations.",
            "Бұл бағыттағы пакеттер әзірге автоматты есепке кірмеген — менеджер қолмен есептейді; жылдам есеп үшін ұқсас жағажай бағыттарын көрсете аламын."))
    return "\n".join(pieces)


def transfer_question(ctx: TravelContext, sig: Signals, lang: str) -> str:
    lg = _lg(lang)
    if len(sig.hubs) >= 2 or not (sig.hubs or ctx.transfer_hub):
        pair = _pick(lang, " или ", " or ", " немесе ").join(kb.hub_name(kb.HUBS[h], lg) for h in (sig.hubs or ["istanbul", "dubai"])[:3])
        q = _pick(lang, f"Какой хаб вам ближе — {pair}? Важнее цена или скорость?", f"Which hub do you prefer — {pair}? Cheaper or faster?",
                  f"Қай хаб сізге ыңғайлы — {pair}? Баға маңыздырақ па, әлде жылдамдық па?")
    else:
        q = _pick(lang, "Скажите, когда планируете вылет, — проверю этот маршрут.", "Tell me when you plan to fly, and I will check that route.",
                  "Қашан ұшатыныңызды айтыңыз — осы бағытты тексеріп беремін.")
    asks = [_ASK_ITEMS[lg][m] for m in _missing_after_choice(ctx)]
    if asks:
        q += _pick(lang, " Также нужно: ", " Also: ", " Сондай-ақ керек: ") + "; ".join(asks) + "."
    return q


_BEACH_EUROPE = {"Greece", "Cyprus", "Spain", "Montenegro", "Italy"}


def _generic_meal(country: str, lg: str) -> str:
    """Meals for a catalogue country the knowledge base has no resort card for (Europe, Argentina): honest and short."""
    if country in _BEACH_EUROPE:
        return {"ru": "чаще завтраки (BB) или полупансион (HB); All Inclusive есть только у части курортных отелей",
                "en": "mostly breakfast (BB) or half board (HB); all-inclusive only at some resort hotels",
                "kk": "көбіне таңғы ас (BB) немесе жартылай пансион (HB); All Inclusive тек кейбір курорттық қонақүйлерде"}[lg]
    return {"ru": "обычно завтраки (BB); All Inclusive почти не встречается — обедают и ужинают в городе",
            "en": "usually breakfast (BB); all-inclusive is almost unheard of — you eat out in the city",
            "kk": "әдетте таңғы ас (BB); All Inclusive дерлік кездеспейді — түскі және кешкі асты қалада ішесіз"}[lg]


def meal_block(ctx: TravelContext, sig: Signals, lang: str, focus: Sequence[str] = ()) -> str:
    en = _lg(lang) == "en"
    lg = _lg(lang)
    keys: list[str] = []
    for r in sig.meal_regions:
        keys.extend(kb.ASIA_KEYS if r == "asia" else [r])
    if not keys and ctx.destination_country:
        keys = list(kb.COUNTRY_TO_KEYS.get(ctx.destination_country, ())[:1])
    if not keys and ctx.interest_destination:
        keys = [ctx.interest_destination]
    focused = False
    extra_lines: list[str] = []
    if not keys and focus:                                  # «а кормят как?» right after a recommendation: only the countries just suggested
        keys = [k for c in focus for k in kb.COUNTRY_TO_KEYS.get(c, ())[:1]]
        extra_lines = [f"• {msg.COUNTRY_NAMES[lg].get(c, c)}: {_generic_meal(c, lg)}." for c in focus if c not in kb.COUNTRY_TO_KEYS]
        focused = bool(keys or extra_lines)
    asked_region = "asia" in sig.meal_regions
    if not keys:
        keys = ["antalya", "sharm", "dubai", "phuket", "phu_quoc", "maldives"]
    seen: list[str] = []
    for k in keys:
        if k in kb.DESTINATIONS and k not in seen:
            seen.append(k)
    lines = [f"• {kb.dest_name(kb.DESTINATIONS[k], lg)}: {kb.dest_meal(kb.DESTINATIONS[k], lg)}." for k in seen]
    if focused:                                             # keep the order of the suggestion
        by_country = {kb.DESTINATIONS[k].country: ln for k, ln in zip(seen, lines)}
        extra = dict(zip([c for c in focus if c not in kb.COUNTRY_TO_KEYS], extra_lines))
        lines = [by_country.get(c) or extra[c] for c in focus if c in by_country or c in extra]
    if focused:
        head = _pick(lang, "Про питание в тех вариантах, что я предложил:", "About meals in the options I suggested:", "Мен ұсынған бағыттардағы тамақтану туралы:")
    elif asked_region:
        head = _pick(lang, "В Азии питание сильно отличается: чаще завтраки (BB) или полупансион (HB), а настоящий All Inclusive есть лишь в отдельных местах:",
                     "Meals in Asia vary a lot — mostly breakfast (BB) or half board (HB), with real all-inclusive only in a few places:",
                     "Азияда тамақтану айтарлықтай өзгешеленеді: көбіне таңғы ас (BB) немесе жартылай пансион (HB), ал нағыз All Inclusive тек жекелеген жерлерде бар:")
    else:
        head = _pick(lang, "Честно про питание:", "Honestly about meals:", "Тамақтану туралы шынын айтсам:")
    tail = _pick(lang, "Питание меняет итоговую цену, поэтому скажите, какое нужно, — и я пересчитаю пакет.",
                 "Meal plans change the total price, so tell me which one you want and I will re-price the package.",
                 "Тамақтану түрі жиынтық бағаға әсер етеді, сондықтан қайсысы керегін айтыңыз — пакетті қайта есептеймін.")
    return "\n".join([head, *lines, tail])


def _room_capacity(room) -> int:
    nums = [int(x) for x in re.findall(r"\d+", str(room.capacity))]
    return max(nums) if nums else 2


def accommodation_block(ctx: TravelContext, sig: Signals, lang: str, catalog: list[Hotel], recs: list[kb.Dest]) -> str:
    en = _lg(lang) == "en"
    kk = _lg(lang) == "kk"
    groups = ctx.rooms or []
    adults = sum(g.adults for g in groups) or ctx.adults or 0
    children = sum(g.children for g in groups) or ctx.children
    total = adults + children
    kind = ctx.accommodation or sig.accommodation or "two_rooms"
    if groups and len(groups) > 1:
        desc = " + ".join((f"{g.adults} adults" + (f" + {g.children} child" if g.children else "") if en else
                           f"{g.adults} ересек" + (f" + {g.children} бала" if g.children else "") if kk else
                           f"{g.adults} взр." + (f" + {g.children} реб." if g.children else "")) for g in groups)
        intro = _pick(lang, f"Состав: {total} гостей в {len(groups)} номерах ({desc}). ", f"Party of {total} in {len(groups)} rooms ({desc}). ",
                      f"Құрамы: {total} қонақ, {len(groups)} бөлмеде ({desc}). ")
    else:
        intro = _pick(lang, f"Состав: {total} гостей. ", f"Party of {total}. ", f"Құрамы: {total} қонақ. ") if total else ""
    countries = [ctx.destination_country] if ctx.destination_country else [d.country for d in recs if d.country]
    need = [g.adults + g.children for g in groups] or [total]
    picks: list[str] = []
    for country in countries[:3]:
        hotels = [h for h in catalog if h.country in country_set(country)]
        for h in hotels:
            fit = None
            if kind == "villa":
                fit = next((r for r in h.rooms if ("villa" in r.name.lower() or "suite" in r.name.lower() or "bungalow" in r.name.lower())
                            and _room_capacity(r) >= max(need)), None)
            else:
                rooms_sorted = sorted(h.rooms, key=_room_capacity)
                chosen = []
                for n in sorted(need, reverse=True):
                    r = next((x for x in rooms_sorted if _room_capacity(x) >= n), None)
                    if r is None:
                        chosen = []
                        break
                    chosen.append(r)
                fit = chosen[0] if chosen else None
                if chosen and len(chosen) > 1:
                    picks.append(f"{h.name} ({country}): " + " + ".join(r.name for r in chosen))
                    break
            if fit is not None and kind == "villa":
                picks.append(f"{h.name} ({country}): {fit.name}")
                break
        if len(picks) >= 3:
            break
    over = total > MAX_GUESTS
    if kk:
        text = intro + ("Вилла жекелікті және ортақ кеңістікті береді; екі бөлме арзанырақ әрі әр топтың тәртібі әртүрлі болса ыңғайлы. " if kind == "villa"
                        else "Екі жалғас бөлме екі топты қатар әрі жайлы орналастыруға мүмкіндік береді. ")
        text += ("Біздің таңдаудан мысалдар:\n" + "\n".join(f"• {p}" for p in picks)) if picks else "Мұндай құрамға виллалар мен жалғас бөлмелердің бар-жоғын менеджер растайды."
        if over:
            text += f"\nБір өтінімде {MAX_GUESTS} қонаққа дейін; үлкен топтарды менеджер қолмен рәсімдейді."
        text += "\nҚорытынды орналастыруды және жалғас бөлмелерді менеджер брондау кезінде растайды."
    elif en:
        text = intro + ("A villa gives you privacy and one shared space; two rooms are cheaper and flexible for different sleeping needs. " if kind == "villa"
                        else "Two adjoining rooms keep everyone close but let each group sleep comfortably. ")
        text += "Examples from our selection:\n" + "\n".join(f"• {p}" for p in picks) if picks else "A manager will confirm availability of villas and connecting rooms for this party."
        if over:
            text += f"\nOne request holds up to {MAX_GUESTS} guests; larger parties are arranged by a manager."
        text += "\nFinal room allocation and adjoining rooms are confirmed by a manager when booking."
    else:
        text = intro + ("Вилла даёт приватность и общую зону; два номера — дешевле и удобнее, если у групп разный режим. " if kind == "villa"
                        else "Два смежных номера позволяют разместить обе группы рядом и с комфортом. ")
        text += ("Примеры из нашей подборки:\n" + "\n".join(f"• {p}" for p in picks)) if picks else "Наличие вилл и смежных номеров для такого состава подтвердит менеджер."
        if over:
            text += f"\nВ одной заявке — до {MAX_GUESTS} гостей; большие компании менеджер оформляет вручную."
        text += "\nИтоговое размещение и смежные номера менеджер подтверждает при бронировании."
    return text


def flexibility_note(ctx: TravelContext, lang: str, compare: list[tuple[str, int]], date_compare: list[tuple[date, int]], base_price: int,
                     base_city: str) -> str:
    en = _lg(lang) == "en"
    kk = _lg(lang) == "kk"
    parts = []
    for city, price in compare:
        city_name = msg.CITY_NAMES["en"][city] if en else CITY_FROM_KK[city] if kk else msg.CITY_FROM_RU[city]
        delta = base_price - price
        if delta > 0:
            parts.append(_pick(lang, f"вылет из {city_name} дешевле на {_money(delta)} ₸", f"departing {city_name} is cheaper by {_money(delta)} ₸",
                               f"{city_name} ұшу {_money(delta)} ₸ арзанырақ"))
        elif delta < 0:
            parts.append(_pick(lang, f"вылет из {city_name} дороже на {_money(-delta)} ₸", f"departing {city_name} costs {_money(-delta)} ₸ more",
                               f"{city_name} ұшу {_money(-delta)} ₸ қымбатырақ"))
        else:
            parts.append(_pick(lang, f"из {city_name} стоимость такая же", f"{city_name} costs the same", f"{city_name} ұшудың бағасы бірдей"))
    for d, price in date_compare:
        delta = base_price - price
        label = msg.date_label(_lg(lang), d)
        if delta > 0:
            parts.append(_pick(lang, f"заезд {label} выгоднее на {_money(delta)} ₸", f"arriving on {label} saves {_money(delta)} ₸",
                               f"{label} күні келу {_money(delta)} ₸ тиімдірек"))
        elif delta < 0:
            parts.append(_pick(lang, f"заезд {label} дороже на {_money(-delta)} ₸", f"arriving on {label} costs {_money(-delta)} ₸ more",
                               f"{label} күні келу {_money(-delta)} ₸ қымбатырақ"))
        else:
            parts.append(_pick(lang, f"{label}: цена такая же", f"{label}: the same price", f"{label}: баға бірдей"))
    if not parts:
        return ""
    head = _pick(lang, "Сравнил гибкие варианты для главной рекомендации: ", "Flexibility check for the top option: ",
                 "Басты ұсыныс бойынша икемді нұсқаларды салыстырдым: ")
    return head + "; ".join(parts) + "."


def meal_reality_note(ctx: TravelContext, lang: str) -> str:
    """When the client wants all-inclusive in a place where it is not the norm, say so before they are surprised."""
    en = _lg(lang) == "en"
    if ctx.meal_plan not in ("AI", "UAI") or not ctx.destination_country:
        return ""
    keys = kb.COUNTRY_TO_KEYS.get(ctx.destination_country, ())
    if not keys:
        return ""
    d = kb.DESTINATIONS[keys[0]]
    if d.real_ai:
        return ""
    lg = _lg(lang)
    return _pick(lang, f"Про питание: {kb.dest_name(d, lg)} — {kb.dest_meal(d, lg)}.", f"A word on meals: {kb.dest_name(d, lg)} — {kb.dest_meal(d, lg)}.",
                 f"Тамақтану туралы: {kb.dest_name(d, lg)} — {kb.dest_meal(d, lg)}.")


def pivot_note(prev: TravelContext, ctx: TravelContext, sig: Signals, focus: Sequence[str], lang: str) -> str:
    """The guest picked a country that is NOT among the ones just suggested («посоветовал Азию — „ну давай в Грецию“»): react to the change of
    direction instead of silently accepting it. Empty when there is nothing to react to."""
    country = ctx.destination_country
    if not country or not focus or country in focus or country == prev.destination_country or sig.question:
        return ""
    if country not in sig.countries and sig.resolved[0] != country:
        return ""                                            # the country was assumed by the loop guard, not named by the guest
    lg = _lg(lang)
    name = msg.COUNTRY_NAMES[lg].get(country, country)
    shown = ", ".join(msg.COUNTRY_NAMES[lg].get(c, c) for c in focus[:3])
    return _pick(lang, f"{name} — это уже совсем другой формат, чем те варианты, что я предлагал ({shown}), отличный выбор!",
                 f"{name} is a very different kind of holiday from the options I suggested ({shown}) — a great choice!",
                 f"{name} — мен ұсынған бағыттардан ({shown}) мүлде басқа формат, тамаша таңдау!")


# ── orchestration helper ─────────────────────────────────────────────────────
def advise(
    ctx: TravelContext, sig: Signals, lang: str, today: date, *, catalog: list[Hotel], probe: Optional[Probe],
    searching: bool, focus: Sequence[str] = (), pivot: str = "",
) -> Optional[Advice]:
    """Reply parts for the turn, or None when the generic flow is enough (a plain fully-specified request).

    `searching` is True when a hotel search will run (destination, dates, nights and party are known)."""
    adv = Advice()
    asking_destination = ctx.destination_country is None and not searching
    lead: list[str] = []
    if pivot:                                                # the guest left the suggested options: say it first, softly
        adv.tags.append("pivot")
        (adv.before if searching else lead).append(pivot)

    alternatives_shown = False
    if sig.asks_transfer:
        adv.tags.append("transfer")
        adv.before.append(transfer_block(ctx, sig, lang))
        adv.handles_unsupported = True
        if (ctx.interest_destination and not ctx.destination_country and not _missing_after_choice(ctx)
                and "children_ages" not in ctx.blocking_missing_fields()):
            # everything but the (advice-only) destination is known: offer calculable alternatives instead of asking again
            text, recs = _recommendation_block(ctx, today, lang, probe, sig.region)
            adv.before.append(text)
            adv.suggested = [d.country for d in recs if d.country]
            alternatives_shown = True
    if sig.asks_sights:
        country = sig.resolved[0] or ctx.destination_country
        block = sights.sights_block(country, lang) if country else None
        if block:
            adv.tags.append("sights")
            adv.before.append(block)
    if sig.asks_meal and (focus or not (sig.question == questions.SITE and "meal_types" in service_info.site_topics(sig.text, question=True))):
        adv.tags.append("meal")
        adv.before.append(meal_block(ctx, sig, lang, focus))
    recs: list[kb.Dest] = []
    if ctx.accommodation or sig.accommodation:
        adv.tags.append("accommodation")
        _recs = recommend_destinations(ctx, today) if not ctx.destination_country else []
        recs = _recs
        adv.before.append(accommodation_block(ctx, sig, lang, catalog, recs))
        adv.suggested = [d.country for d in recs if d.country]
    # a direct question (availability / visa / price / flight / season / comparison): the answer comes first
    q_answered = False
    analogs: list[str] = []
    qtype = sig.question
    if qtype == questions.CATALOG and (sig.months or sig.new_year or sig.wishes or sig.budget_range or sig.date_range):
        qtype = None                                          # «куда в феврале с бюджетом 2 млн» is a request for advice, not for the list
    if qtype and not (set(adv.tags) & {"transfer", "meal", "sights", "accommodation"}) and (
            not searching or qtype in (questions.VISA, questions.FLIGHT, questions.COMPARISON, *questions.GENERAL_TYPES)):
        country = sig.resolved[0] or ctx.destination_country
        if qtype == questions.VISA and not sig.resolved[0] and not sig.countries and re.search(r"шенген|schengen", sig.text):
            country = None                                   # «нужна ли виза в шенгенскую зону» is about the zone, not about the country chosen earlier
        months = list(sig.months) or ([ctx.travel_month] if ctx.travel_month else [])
        got = questions.answer(
            qtype, country=country, city=sig.resolved[1] if sig.resolved[0] else ctx.destination_city, unsupported=sig.resolved[2],
            countries=list(sig.countries), ctx=ctx, months=months, lang=lang, today=today, catalog=catalog, probe=probe, text=sig.text,
            unsupported_names=list(sig.unsupported_names), cities=dict(sig.cities), focus=tuple(focus) if not ctx.destination_country else (),
            allow_general=not (sig.planning or sig.advice_request or sig.any or sig.budget_range or sig.months))
        if got and got[0]:
            adv.tags.append("question_" + qtype)
            adv.before.insert(0, got[0])
            analogs = got[1]
            adv.handles_unsupported = adv.handles_unsupported or (bool(sig.resolved[2]) and not country) or (
                qtype == questions.COMPARISON and bool(sig.unsupported_names))
            q_answered = True
            if qtype == questions.COMPARISON:
                adv.suggested = list(dict.fromkeys(sig.countries))[:3]
    if (not q_answered and (sig.interest or questions.is_reference_name(sig.resolved[2])) and sig.resolved[2] and not sig.resolved[0] and not searching
            and (sig.interest is None or not ctx.destination_country)
            and not (set(adv.tags) & {"transfer", "meal", "sights", "accommodation"})):
        # «хочу на Хайнань»: a place we only advise on is never «принято» as a booking — say it is not in the catalogue, with the nearest analogues
        text_u, analogs_u = questions.unsupported_answer(sig.resolved[2], qtype or "", ctx, list(sig.months) or ([ctx.travel_month] if ctx.travel_month else []), lang, today, probe, sig.text)
        adv.tags.append("question_availability")
        adv.before.insert(0, text_u)
        analogs = analogs_u
        adv.handles_unsupported = True
        q_answered = True
    if (not q_answered and sig.info_question and not sig.solo and not sig.one_child and not adv.tags and not searching):
        # a question about the service / the rules that no topic recognised: say what can be answered, never the default country list
        adv.tags.append("question_" + questions.SITE)
        adv.before.insert(0, service_info.clarify_answer(lang))
        qtype = questions.SITE
        q_answered = True
    if asking_destination and not q_answered and not sig.advice_request and not sig.planning and not sig.any and not sig.budget_range and not sig.asks_transfer \
            and not sig.asks_meal and not sig.countries and not sig.unsupported_names and not sig.hubs and not sig.interest and not (ctx.accommodation or sig.accommodation) \
            and not adv.tags and not ctx.interest_destination:
        return None                                                # nothing to recommend from: the generic flow asks what is needed
    if asking_destination and not q_answered and not sig.asks_transfer and not sig.asks_meal and not (ctx.accommodation or sig.accommodation):
        adv.tags.append("recommendation")
        text, recs = _recommendation_block(ctx, today, lang, probe, sig.region)
        why = _why_not_lines(ctx, today, lang)
        adv.before.append((why + "\n" if why else "") + text)
        adv.suggested = [d.country for d in recs if d.country]
    elif asking_destination and not sig.asks_transfer and (sig.asks_meal or ctx.accommodation or sig.accommodation) and not recs:
        pass
    if searching:
        comment = destination_comment(ctx, today, lang) if ctx.wishes or sig.months or sig.new_year else ""
        if comment and not adv.tags:
            adv.tags.append("season_note")
            adv.before.append(comment)

    if not adv.tags:
        return None
    adv.handles_unsupported = adv.handles_unsupported or bool(sig.interest)

    if not searching and q_answered:
        # answer first, then what was understood (only when it says more than the destination), then a soft invitation
        bare = ctx.model_copy(update={"destination_country": None, "destination_city": None, "interest_destination": None})
        understood = summary(ctx, lang) if summary(bare, lang) else ""
        multi = qtype == questions.COMPARISON or bool(analogs) or not ctx.destination_country
        if qtype in (questions.VISA, questions.FLIGHT, questions.PRICE, questions.SEASON) and not (sig.resolved[0] or ctx.destination_country) and not analogs:
            multi = False                                    # a general answer showed no destinations, so «какое из направлений» would point at nothing
        if qtype == questions.CATALOG:                       # the overview already ends with its own invitation
            understood = follow = ""
        else:
            follow = follow_up(ctx, lang, asking_destination=bool(analogs) or (not ctx.destination_country and qtype != questions.COMPARISON),
                               budget_hint=False, recs_shown=multi and qtype not in questions.GENERAL_TYPES, soft=True)
        adv.incomplete = "\n\n".join(p for p in [*lead, *adv.before, understood, follow] if p)
    elif not searching:
        info_first = bool(set(adv.tags) & {"meal", "sights"}) and not set(adv.tags) & {"recommendation", "transfer", "accommodation"}
        pieces = [*lead, *adv.before, summary(ctx, lang)] if info_first else [*lead, summary(ctx, lang), *adv.before]       # a meal / sights question is answered FIRST
        if alternatives_shown:
            pieces.append(follow_up(ctx, lang, asking_destination=True, budget_hint=False))
        elif sig.asks_transfer:
            pieces.append(transfer_question(ctx, sig, lang))
        elif asking_destination and "recommendation" in adv.tags:
            pieces.append(follow_up(ctx, lang, asking_destination=True))
        else:
            pieces.append(follow_up(ctx, lang, asking_destination=asking_destination, budget_hint=False, recs_shown=False))
        adv.incomplete = "\n\n".join(p for p in pieces if p)
    return adv


# ── what the client already said, for the booking form ───────────────────────
_WISH_RU = {"warm": "тёплое море", "calm": "спокойное море без ветра", "swim": "можно купаться", "city": "городская программа", "sea": "море"}
_PREF_RU = {"beachfront": "первая линия", "private_beach": "свой пляж", "sandy_beach": "песчаный пляж", "kids_club": "детский клуб", "aqua_park": "аквапарк"}
_MEAL_RU = {"RO": "без питания", "BB": "завтраки", "HB": "полупансион", "FB": "полный пансион", "AI": "всё включено", "UAI": "ультра всё включено"}
LEAD_COMMENT_MAX = 480          # LeadCreateRequest.comment allows 500


_WISH_L = {
    "en": {"warm": "warm sea", "calm": "calm sea without wind", "swim": "swimming possible", "city": "city programme", "sea": "sea"},
    "kk": {"warm": "жылы теңіз", "calm": "желсіз тыныш теңіз", "swim": "шомылуға болатын", "city": "қалалық бағдарлама", "sea": "теңіз"},
}
_PREF_L = {
    "en": {"beachfront": "beachfront", "private_beach": "private beach", "sandy_beach": "sandy beach", "kids_club": "kids club", "aqua_park": "water park"},
    "kk": {"beachfront": "бірінші жағалау сызығы", "private_beach": "жеке жағажай", "sandy_beach": "құмды жағажай", "kids_club": "балалар клубы", "aqua_park": "аквапарк"},
}
_MEAL_L = {
    "en": {"RO": "room only", "BB": "breakfast", "HB": "half board", "FB": "full board", "AI": "all inclusive", "UAI": "ultra all inclusive"},
    "kk": {"RO": "тамақсыз", "BB": "таңғы ас", "HB": "жартылай пансион", "FB": "толық пансион", "AI": "бәрі қосылған", "UAI": "ультра бәрі қосылған"},
}
_CITY_FROM_EN = {"Astana": "Astana", "Almaty": "Almaty", "Shymkent": "Shymkent", "Aktau": "Aktau", "Aktobe": "Aktobe", "Karaganda": "Karaganda"}
# Labels of the manager-facing line, per language (the guest sees it in the booking form and can edit it).
_LC = {
    "ru": {"head": "Из чата: ", "wishes": "пожелания: ", "hotel": "отель: ", "meal": "питание: ", "villa": "размещение: вилла",
           "two_rooms": "размещение: два номера", "rooms": "состав по номерам: ", "adults": "взр.", "kids": "дет.",
           "ages": "возраст детей: ", "dep": "вылет", "dep_from": " из ", "alts": "; рассмотреть также: ",
           "latest": "заезд не позднее ", "approx": "даты ориентировочные (месяц: {m}), уточнить", "ny": "поездка на Новый год",
           "hub": "пересадка через ", "budget": "бюджет: до ", "stars": "отель от ", "excl": "не рассматривать: ",
           "pass_yes": "загранпаспорта есть у всех", "pass_no": "загранпаспорта: нужна подготовка"},
    "kk": {"head": "Чаттан: ", "wishes": "тілектер: ", "hotel": "қонақүй: ", "meal": "тамақтану: ", "villa": "орналасу: вилла",
           "two_rooms": "орналасу: екі нөмір", "rooms": "нөмірлер бойынша құрам: ", "adults": "ересек", "kids": "бала",
           "ages": "балалардың жасы: ", "dep": "ұшу", "dep_from": ": ", "alts": "; мыналарды да қарастыру: ",
           "latest": "кіру күні ең кеші: ", "approx": "күндері шамалап ({m}), нақтылау керек", "ny": "Жаңа жылға сапар",
           "hub": "ауысу: ", "budget": "бюджет: ", "stars": "қонақүй: ", "excl": "қарастырмау: ",
           "pass_yes": "шетелдік паспорт бәріне бар", "pass_no": "шетелдік паспорт: дайындау керек"},
    "en": {"head": "From chat: ", "wishes": "wishes: ", "hotel": "hotel: ", "meal": "meals: ", "villa": "accommodation: villa",
           "two_rooms": "accommodation: two rooms", "rooms": "guests per room: ", "adults": "adults", "kids": "children",
           "ages": "children's ages: ", "dep": "departure", "dep_from": " from ", "alts": "; please also consider: ",
           "latest": "check-in no later than ", "approx": "dates are approximate ({m}), to be confirmed", "ny": "New Year trip",
           "hub": "connection via ", "budget": "budget: up to ", "stars": "hotel ", "excl": "do not consider: ",
           "pass_yes": "everyone has an international passport", "pass_no": "passports: need preparation"},
}


def lead_comment(ctx: TravelContext, lang: str = "ru") -> Optional[str]:
    """The clarifications the guest gave in the chat as one line for the manager, in the guest's language
    (None when there are none).

    Built only from the structured session context, never from raw messages, so nothing typed
    in the chat (phone numbers, names) can leak into the lead by accident. The guest can edit it before sending."""
    lg = _lg(lang)
    L = _LC[lg]
    wish = _WISH_RU if lg == "ru" else _WISH_L[lg]
    pref = _PREF_RU if lg == "ru" else _PREF_L[lg]
    meal = _MEAL_RU if lg == "ru" else _MEAL_L[lg]
    parts: list[str] = []
    if ctx.wishes:
        parts.append(L["wishes"] + ", ".join(wish[w] for w in ctx.wishes if w in wish))
    if ctx.preferences:
        parts.append(L["hotel"] + ", ".join(pref.get(p, p) for p in ctx.preferences))
    if ctx.meal_plan:
        parts.append(L["meal"] + meal.get(ctx.meal_plan, ctx.meal_plan))
    if ctx.accommodation == "villa":
        parts.append(L["villa"])
    elif ctx.accommodation == "two_rooms":
        parts.append(L["two_rooms"])
    if len(ctx.rooms) > 1:
        def _grp(g) -> str:
            return f"{g.adults} {L['adults']}" + (f" + {g.children} {L['kids']}" if g.children else "")
        parts.append(L["rooms"] + "; ".join(_grp(g) for g in ctx.rooms))
    if ctx.children_ages:
        parts.append(L["ages"] + ", ".join(str(a) for a in ctx.children_ages))
    if ctx.departure_alt_cities:
        table = {"ru": msg.CITY_FROM_RU, "kk": CITY_FROM_KK, "en": _CITY_FROM_EN}[lg]
        base = table.get(ctx.departure_city, "") if ctx.departure_city else ""
        alts = ", ".join(table.get(c, c) for c in ctx.departure_alt_cities)
        parts.append(f"{L['dep']}{L['dep_from'] + base if base else ''}{L['alts']}{alts}")
    if ctx.latest_check_in:
        parts.append(L["latest"] + ctx.latest_check_in.strftime("%d.%m.%Y"))
    if ctx.date_is_approx and ctx.travel_month:
        month = {"ru": "в " + _RU_PREP[ctx.travel_month - 1], "kk": KK_IN_MONTH[ctx.travel_month - 1],
                 "en": "in " + _EN_MONTH[ctx.travel_month - 1]}[lg]
        parts.append(L["approx"].format(m=month))
    if ctx.new_year:
        parts.append(L["ny"])
    if ctx.transfer_hub and ctx.transfer_hub in kb.HUBS:
        parts.append(L["hub"] + kb.hub_name(kb.HUBS[ctx.transfer_hub], lg))
    if ctx.budget_kzt:
        parts.append(f"{L['budget']}{_money(ctx.budget_min_kzt)} – {_money(ctx.budget_kzt)} ₸" if ctx.budget_min_kzt
                     else f"{L['budget']}{_money(ctx.budget_kzt)} ₸" + (" дейін" if lg == "kk" else ""))
    if ctx.stars_min:
        parts.append(f"{L['stars']}{ctx.stars_min}★" if lg != "kk" else f"{ctx.stars_min}★ және одан жоғары қонақүй")
    if ctx.excluded_countries:
        parts.append(L["excl"] + _names(lg, ctx.excluded_countries))
    if ctx.has_valid_passports is True:
        parts.append(L["pass_yes"])
    elif ctx.has_valid_passports is False:
        parts.append(L["pass_no"] + (f" ({ctx.passport_notes})" if ctx.passport_notes else ""))
    if not parts:
        return None
    text = L["head"] + "; ".join(parts) + "."
    return text if len(text) <= LEAD_COMMENT_MAX else text[: LEAD_COMMENT_MAX - 1].rstrip(" ;,") + "…"
