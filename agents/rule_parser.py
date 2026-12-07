"""Deterministic, ReDoS-safe slot extractor (RU / EN / KK).

Design rules that keep it fast and predictable:
  * input is truncated to 1000 characters and whitespace-normalized first;
  * words are matched as whole tokens (no substring hits, see `geo.py`);
  * every regular expression uses bounded quantifiers and no nested
    repetition (digit groups are `\\d{1,12}` / `(?: \\d{3}){1,3}`).
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from functools import lru_cache
from datetime import date, timedelta
from typing import Any, Optional, Sequence, get_args

from pydantic import ValidationError

import geo
from schemas import ExtractedTravelSlots, Issue, SlotName

MAX_LEN = 1000

# ── numbers & money ──────────────────────────────────────────────────────────
_N = r"(?<![\d.,])(\d{1,3}(?:[ ,]\d{3}){1,3}|\d{1,12})(?:[.,](\d{1,2}))?(?!\d)"
_USD_PRE = re.compile(r"\$ ?" + _N)
_USD_POST = re.compile(_N + r" ?(?:\$|usd\b|dollars?\b|долл\w{0,8}|бакс\w{0,4}|доллар\w{0,4})")
_MLN = re.compile(_N + r" ?(?:млн|миллион\w{0,4}|mln\b|million\b|m(?![a-z]))")
_THOUSAND = re.compile(_N + r"(?:к|k)(?![a-zа-яё])")
_THOUSAND_WORD = re.compile(_N + r" ?(?:тыс\w{0,6}|мың\w{0,3}|thousand\b)")
_KZT = re.compile(_N + r" ?(?:₸|тг\b|тенге|теңге\w{0,4}|kzt\b|tenge\b)")
_CUE = re.compile(
    r"(?:бюджет\w{0,3}|budget|до|up to|under|within|around|about|около|порядка|ориентировочно|на сумму)[ :=\-–]{0,3}" + _N
)
_BARE = re.compile(_N)
_PLUS = re.compile(r"(?<!\d)(\d)\s?\+\s?(\d)(?!\d)")
# «2+1» is a party (2 adults + 1 child) only with a travel / family context; «сколько будет 2+2», «2+2=?» are arithmetic
_PLUS_ARITHMETIC = re.compile(
    r"сколько\s+будет|чему\s+равн\w*|равно|посчита\w*|вычисл\w*|реши\w*|пример|задач\w*|плюс|=|\bwhat\s+is\b|what's|equals?|calculate|solve|math|\bplus\b|"
    r"неше\s+болады|қанша\s+болады|есепте\w*|шығар\w*", re.I | re.U)
_PLUS_TRAVEL = re.compile(
    r"взросл\w*|\bдет\w*|реб[её]н\w*|малыш\w*|человек\w*|чел\b|\bсем[ьеёи]\w*|\bнас\b|\bнам\b|\bмы\b|\bлетим\b|\bед[еи]м\b|\bполетим\b|\bпоедем\b|\bтур\w*|"
    r"\bотел\w*|\bноч\w*|\bнедел\w*|вылет\w*|\bлететь\b|\bехать\b|\bна\s+\d+\s*(?:дн|ноч)|"
    r"\badult\w*|\bchild\w*|\bkids?\b|\bpeople\b|\bpax\b|\bwe\b|\bfamily\b|\bguests?\b|\btravel\w*|\btrip\b|\bhotel\b|\bnights?\b|"
    r"ересек\w*|бала\w*|адам\b|\bбіз\b|отбасы\w*|\bсапар\w*|қонақүй\w*|"
    r"\b(?:турци|египет|таиланд|оаэ|эмират|вьетнам|греци|испани|итали|франци|кипр|мальдив|шри|индонез|бали|грузи|черногори|чехи|венгри|герман|австри)\w*|"
    r"\b(?:turkey|egypt|thailand|uae|dubai|vietnam|greece|spain|italy|france|cyprus|maldives|bali|georgia)\b", re.I | re.U)


def _plus_is_party(text: str) -> bool:
    """«2+1» counts as adults + children only when the message is about a trip, never in arithmetic."""
    if _PLUS_ARITHMETIC.search(text):
        return False
    return bool(_PLUS_TRAVEL.search(text))
_DOT_YEAR = re.compile(r"(?<![\d.,/])(\d{1,2})[./](\d{1,2})[./](\d{4}|\d{2})(?!\d)")
_DOT_SHORT = re.compile(r"(?<![\d.,/])(\d{1,2})[./](\d{1,2})(?![./,]?\d)")
_ISO = re.compile(r"(?<!\d)(\d{4})-(\d{2})-(\d{2})(?!\d)")
_STARS = re.compile(r"(?<!\d)([345]) ?-?(?:★|\*|звезд\w{0,6}|star\w{0,2}|жұлдыз\w{0,4})")
_PAREN_AGE = re.compile(r"\((\d{1,2})\)")
_AGE_CUE = re.compile(
    r"(?:\bages?\b|\baged\b|возраст\w{0,4}|жас\w{0,4}) ?:? ?(\d{1,2})(?!\d| \d{3})(?: ?(?:,|и|and|&|мен|бен|пен) ?(\d{1,2})(?!\d| \d{3}))?(?: ?(?:,|и|and|&|мен|бен|пен) ?(\d{1,2})(?!\d| \d{3}))?"
)
_UNIT_AFTER_SHORT_DATE = re.compile(
    r"^ ?(?:млн|mln|million|тыс|мың|k\b|к\b|%|\$|usd|₸|тг|тенге|теңге|kzt|ноч|night|взросл|adult|дет|реб|child)"
)
_DATE_CUES = ("вылет", "выезд", "заезд", "числа", "дата", "date", "depart", "from", "starting", "check", "с ", "on ", "от ")

_NIGHT_UNITS = ("ноч", "night", "сут", "дн", "день", "day", "түн", "тәулік", "күн")
_WEEK_UNITS = ("недел", "week", "апта")
_ADULT_UNITS = ("взр", "взросл", "adult", "ересек", "человек", "чел", "person", "people", "guest", "пассажир", "travel", "адам")
_CHILD_UNITS = ("дет", "ребён", "ребен", "child", "kid", "бала")
_AGE_UNITS = ("лет", "года", "год", "yo", "year", "yrs", "жас")
_COLLECTIVE = {"двое", "трое", "четверо", "пятеро", "шестеро", "двоих", "троих", "четверых"}
_NOT_AGE = ("летим", "летит", "летом", "летишь", "лететь", "летаем", "летает", "летели", "летел", "летать", "летите")      # «9 летим» is not «9 лет»
_MONTH_UNITS = ("мес", "month")
_NOT_A_DAY_AFTER = _NIGHT_UNITS + _ADULT_UNITS + _CHILD_UNITS + ("star", "звезд", "year", "лет", "год", "гост")

_WORDNUM = {
    "one": 1, "two": 2, "three": 3, "four": 4, "five": 5, "six": 6, "seven": 7, "eight": 8, "nine": 9, "ten": 10,
    "eleven": 11, "twelve": 12, "fourteen": 14,
    "один": 1, "одна": 1, "одну": 1, "два": 2, "две": 2, "двух": 2, "двое": 2, "двумя": 2, "три": 3, "трех": 3,
    "трёх": 3, "трое": 3, "тремя": 3, "четыре": 4, "четырех": 4, "четырёх": 4, "пять": 5, "пяти": 5, "шесть": 6,
    "шести": 6, "семь": 7, "семи": 7, "восемь": 8, "восьми": 8, "девять": 9, "девяти": 9, "десять": 10,
    "десяти": 10, "одиннадцать": 11, "двенадцать": 12, "четырнадцать": 14, "четверо": 4, "пятеро": 5, "шестеро": 6,
    "екеу": 2, "үшеу": 3, "төртеу": 4, "бесеу": 5, "бір": 1, "екі": 2, "үш": 3, "төрт": 4, "бес": 5, "алты": 6, "жеті": 7, "сегіз": 8, "тоғыз": 9, "он": 10,
}
# «1500$ на одного», «по 2000 долларов на человека», «бір адамға 1500$», «1500$ per person»: a PRICE per head, never the size of the party
_PER_PERSON_RE = re.compile(
    r"(?:(?<![\d.,])\d{1,9}(?:[\s.,]\d{1,3}){0,3}\s?(?:\$|usd|долл\w*|dollars?|тыс\w*|млн|mln|million|k|к|₸|тенге|тг|теңге)\s?)(?:на\s+(?:одного|человека|каждого|чел\w*|персону|душу)|с\s+человека|per\s+(?:person|head|adult)|each|на\s+нос)"
    r"|(?:бір|әр)\s+адамға\s+\d{1,9}(?:[\s.,]\d{1,3}){0,3}\s?(?:\$|usd|доллар\w*|мың|млн|₸|тг|тенге|теңге)?|(?:по|на)\s+\d{1,9}(?:[\s.,]\d{1,3}){0,3}\s?(?:\$|usd|долл\w*)\s?(?:на\s+)?(?:одного|человека|каждого)?", re.U | re.I)
_KK_PARTY = {"жалғыз": 1, "екеу": 2, "үшеу": 3, "төртеу": 4, "бесеу": 5}
_NUMW = "|".join(sorted((re.escape(w) for w in _WORDNUM), key=len, reverse=True))
_NUM_RX = r"(\d{1,2}|%s)" % _NUMW
_TOTAL_RE = re.compile(r"(?:итого|всего|total|барлығы|жалпы|altogether)\W{0,3}" + _NUM_RX + r"(?![\w])|" + _NUM_RX + r"\s+(?:in total|total|altogether|всего)", re.U)
_NOW_RE = re.compile(r"(?:теперь|уже|стало|now|енді)\W+(?:нас\W+)?(?:it is |there are |it's )?(?:just |only )?" + _NUM_RX + r"(?![\w])", re.U)
_OF_US_RE = re.compile(_NUM_RX + r"\s+of\s+us\b|\b(?:group|party)\s+of\s+" + _NUM_RX, re.U)
_NOT_BUT_RE = re.compile(r"(?:не|not)\s+" + _NUM_RX + r"\s*,?\s*(?:а|but)\s+" + _NUM_RX, re.U)
_KK_NOT_RE = re.compile(r"\b(\w{1,20})\s+емес\W+(\w{1,20})\s+бол", re.U)
_PAIR_RE = re.compile(
    r"\b(?:я\s+и|мы\s+с|я\s+с)\s+(?:мужем|женой|женою|супруг\w*|мамой|папой|подруг\w*|друг\w*|сестр\w*|брат\w*|парнем|девушкой|любим\w*|муж|жена|партн[её]р\w*)"
    r"|\bme\s+and\s+my\s+\w+|\bmy\s+(?:wife|husband|partner|girlfriend|boyfriend|friend)\s+and\s+(?:i|me)\b|\bжұбайым\w*|\bмен\s+және\s+(?:әйелім|күйеуім)", re.U)
_SOLO_KID_RE = re.compile(r"\bя\s+с\s+(?:ребен|ребён|сын|дочк|дочер|малыш|внук)|\bмен\s+(?:және|жэне)\s+\d+\s+жастағы|\bme\s+and\s+a\s+\d+|\bone\s+adult\s+and\s+a\s+child", re.U)
_NO_KIDS_RE = re.compile(
    r"\bдет\w*\s+не\s+(?:едут|будет|поедут|летят|летит|с\s+нами)|\bбез\s+дет\w*|\bбез\s+реб[её]н\w*|\bбалалар(?:сыз|\s+бармайды|\s+жоқ|\s+бармады|\s+болмайды)|"
    r"\b(?:kids?|children)\s+(?:are\s+|is\s+)?(?:not\s+coming|aren'?t\s+coming|won'?t\s+(?:come|go|be)|not\s+going)|\bno\s+(?:kids?|children)\b|\bwithout\s+(?:the\s+)?(?:kids?|children)\b|"
    r"\bдетей\s+(?:не\s+будет|нет)|\bбез\s+малыш\w*", re.U)


def _num_word(tok: str) -> Optional[int]:
    tok = tok.lower()
    if tok.isdigit():
        return int(tok)
    return _WORDNUM.get(tok)


def _party_override(text: str) -> Optional[int]:
    """The number of ADULTS stated by a construction that the token rules cannot see: totals («итого трое»), corrections («не двое, а трое»),
    «three of us», «я и жена», «мен жалғызбын», «я с ребёнком» (1 adult). None when nothing of the kind is in the message."""
    has_kid = bool(re.search(r"реб[её]н|\bдет|child|\bkid|бала\b|баламен", text))
    for rx, pick_last in ((_NOT_BUT_RE, True),):
        m = rx.search(text)
        if m:
            return _num_word(m.group(2))
    m = _KK_NOT_RE.search(text)
    if m and m.group(2) in _KK_PARTY:
        return _KK_PARTY[m.group(2)]
    m = _TOTAL_RE.search(text)
    if m and not has_kid:
        n = _num_word(m.group(1) or m.group(2))
        if n:
            return n
    m = _NOW_RE.search(text)
    if m and not has_kid:
        n = _num_word(m.group(1))
        if n:
            return n
    m = _OF_US_RE.search(text)
    if m:
        n = _num_word(m.group(1) or m.group(2))
        if n:
            return n
    if _PAIR_RE.search(text):
        return 2
    if _SOLO_KID_RE.search(text) or re.search(r"\bжалғыз", text):
        return 1
    return None
_PARTY_WORDS = {
    "двоих": 2, "вдвоем": 2, "вдвоём": 2, "couple": 2, "пара": 2, "паре": 2, "двоем": 2,
    "втроем": 3, "втроём": 3, "троих": 3, "вчетвером": 4, "четверо": 4, "четверых": 4,
    "екеуміз": 2, "екеуіміз": 2, "үшеуміз": 3, "үшеуіміз": 3, "төртеуміз": 4, "төртеуіміз": 4, "бесеуміз": 5, "алтауымыз": 6,
}
_PARTY_AFTER_NAS = {"двое": 2, "трое": 3, "четверо": 4, "пятеро": 5, "шестеро": 6}
_SOLO_PHRASES = (
    "соло", "solo", "alone", "just me", "я один", "я одна", "один взрослый", "для одного", "на одного",
    "только я", "тек өзім", "single traveler", "single traveller", "for one person",
)
_NO_KIDS = (
    "без детей", "без ребенка", "без ребёнка", "no children", "no kids", "without kids", "without children",
    "балаларсыз", "детей нет", "нет детей", "we have no kids",
)
_RESET_ALL = ("заново", "новый поиск", "start over", "reset", "сначала", "жаңадан бастау")

_MEALS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("UAI", ("ultra all inclusive", "ультра все включено", "ультра всё включено", "ультра")),
    ("AI", ("all inclusive", "все включено", "всё включено", "олл инклюзив", "барлығы қосылған")),
    ("FB", ("full board", "полный пансион")),
    ("HB", ("half board", "полупансион", "завтрак и ужин", "завтрак ужин")),
    ("BB", ("bed and breakfast", "bed & breakfast", "breakfast", "завтраки", "завтрак", "таңғы ас")),
    ("RO", ("room only", "без питания", "тамақсыз")),
)
_MEAL_TOKENS = {"uai": "UAI", "ai": "AI", "fb": "FB", "hb": "HB", "bb": "BB", "ro": "RO"}
_PREFS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("beachfront", ("первая линия", "первой линии", "1 линия", "1 линии", "beachfront", "first line", "у моря", "на море", "на побережье", "теңіз жағасында", "теңізге", "on the beach", "by the sea", "seaside")),
    ("private_beach", ("private beach", "собственный пляж", "свой пляж", "жеке жағажай")),
    ("sandy_beach", ("песчаный пляж", "песчаным пляжем", "sandy beach")),
    ("kids_club", ("детский клуб", "kids club", "kid's club", "мини клуб", "мини-клуб", "балалар клубы")),
    ("aqua_park", ("аквапарк", "aqua park", "aquapark", "water park", "waterpark", "водные горки")),
)

# ── months ───────────────────────────────────────────────────────────────────
_RU_STEMS = {
    "январ": 1, "феврал": 2, "март": 3, "апрел": 4, "июн": 6, "июл": 7, "август": 8,
    "сентябр": 9, "октябр": 10, "ноябр": 11, "декабр": 12,
}
_RU_ENDINGS = {"", "а", "я", "е", "ь", "у", "ом", "ю", "ем"}
_MONTH_EXACT = {
    "май": 5, "мая": 5, "мае": 5, "маю": 5,
    "янв": 1, "фев": 2, "мар": 3, "апр": 4, "авг": 8, "сент": 9, "окт": 10, "ноя": 11, "нояб": 11, "дек": 12,
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7, "august": 8,
    "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9, "oct": 10,
    "nov": 11, "dec": 12,
}
_KK_STEMS = {
    "қаңтар": 1, "ақпан": 2, "наурыз": 3, "сәуір": 4, "мамыр": 5, "маусым": 6, "шілде": 7, "тамыз": 8,
    "қыркүйек": 9, "қазан": 10, "қараша": 11, "желтоқсан": 12,
}
_MONTH_PREPS = {"в", "во", "на", "in", "during", "for", "next", "this", "для", "within"}
_SUFFIX_TOKENS = {"th", "st", "nd", "rd", "of", "числа", "го", "ое"}


_RU_HEADS = frozenset(stem[:3] for stem in _RU_STEMS)
_KK_HEADS = frozenset(stem[:3] for stem in _KK_STEMS)


@lru_cache(maxsize=8192)
def month_of(token: str) -> Optional[int]:
    if len(token) < 3 or token.isdigit():
        return None
    if token in _MONTH_EXACT:
        return _MONTH_EXACT[token]
    head = token[:3]
    if head in _RU_HEADS:
        for stem, num in _RU_STEMS.items():
            if token.startswith(stem) and token[len(stem):] in _RU_ENDINGS:
                return num
    if head in _KK_HEADS:
        for stem, num in _KK_STEMS.items():
            if token.startswith(stem) and len(token) <= len(stem) + 3:
                return num
    return None


def _starts(token: str, prefixes: Sequence[str]) -> bool:
    return token.startswith(tuple(prefixes))


_AGE_JOIN = {"и", "and", "және", "мен", "бен", "пен", "&"}
_MAX_AGE_RUN = 6


def child_age_runs(tokens: list[str]) -> list[tuple[list[int], list[int]]]:
    """Several ages listed right after the child noun: «3 ребенка 3 5 и 7 лет» -> [3, 5, 7], «2 детей 2 и 6 лет» -> [2, 6].

    The count stands BEFORE the noun and the ages AFTER it, so an age equal to the count («3 ребенка 3 …») is an age, not a second
    count. A run counts only when it ends in an age unit (лет / years / жас) — a bare «3 ребенка 3 5 7» stays a question for the guest.
    Returns (ages, token indexes) per run; a single age («ребенок 5 лет») is left to the ordinary scan."""
    runs: list[tuple[list[int], list[int]]] = []
    for j, tok in enumerate(tokens):
        if not _starts(tok, _CHILD_UNITS):
            continue
        k, ages, idx = j + 1, [], []
        while k < len(tokens):
            t = tokens[k]
            if t.isdigit() and len(t) <= 2:
                ages.append(int(t))
                idx.append(k)
                k += 1
            elif ages and t in _AGE_JOIN and k + 1 < len(tokens) and tokens[k + 1].isdigit() and len(tokens[k + 1]) <= 2:
                k += 1
            else:
                break
        if (2 <= len(ages) <= _MAX_AGE_RUN and k < len(tokens) and _starts(tokens[k], _AGE_UNITS)
                and tokens[k] not in _NOT_AGE and all(a <= 17 for a in ages)):
            runs.append((ages, idx + [k]))
    return runs


def _safe_date(y: int, m: int, d: int) -> Optional[date]:
    try:
        return date(y, m, d)
    except ValueError:
        return None


def _roll_year(month: int, day: int, today: date) -> Optional[date]:
    """Day+month without a year: this year, or next year when already past."""
    for year in (today.year, today.year + 1, today.year + 2):  # +2 only matters for Feb 29
        candidate = _safe_date(year, month, day)
        if candidate is not None and candidate >= today:
            return candidate
    return None


def _num(int_part: str, dec_part: Optional[str]) -> float:
    value = float(int_part.replace(" ", "").replace(",", ""))
    if dec_part:
        value += int(dec_part) / (10 ** len(dec_part))
    return value


# ── result containers ────────────────────────────────────────────────────────


@dataclass
class ParseResult:
    slots: ExtractedTravelSlots
    issues: list[Issue] = field(default_factory=list)
    raw: dict[str, Any] = field(default_factory=dict)


def build_slots_tolerant(raw: dict[str, Any]) -> tuple[ExtractedTravelSlots, list[Issue]]:
    """Validate field by field so one bad value never discards the others."""
    data = dict(raw)
    issues: list[Issue] = []
    for _ in range(len(raw) + 1):
        try:
            return ExtractedTravelSlots.model_validate(data), issues
        except ValidationError as exc:
            bad = {str(err["loc"][0]) for err in exc.errors() if err["loc"]} & set(data)
            if not bad:  # model-level error: drop the child-related fields and retry once
                bad = {k for k in ("children", "children_ages") if k in data}
                if not bad:
                    break
            for key in bad:
                issues.append(Issue(code=f"invalid_{key}", field=key, params={"value": str(data[key])[:40]}))
                data.pop(key)
    return ExtractedTravelSlots(), issues


# ── passport answers ─────────────────────────────────────────────────────────

PASSPORT_KEY = "has_valid_passports"
_PASSPORT_WORDS = ("паспорт", "загран", "passport", "төлқұжат", "паспорт")
_PASSPORT_UNSURE = ("не знаю", "не уверен", "не уверена", "пока не знаю", "не проверял", "не проверяла", "not sure",
                    "don't know", "dont know", "unsure", "білмеймін", "белгісіз")
_PASSPORT_NO_PHRASES = ("не у всех", "не все", "оформля", "оформим", "оформит", "оформлен", "истека", "истёк", "просроч",
                        "обменя", "замен", "not all", "don't have", "dont have", "do not have", "doesn't have",
                        "expire", "expir", "applying", "renew", "no passport", "жоқ", "бәрінде емес", "рәсімде", "мерзімі өт")
_PASSPORT_NO_TOKENS = {"нет", "нету", "no", "nope", "нет,"}
_PASSPORT_YES_PHRASES = ("у всех есть", "у всех", "действующ", "в порядке", "всё есть", "все есть", "всё готово",
                         "все готово", "есть паспорта", "all have", "everyone has", "everybody has", "all valid",
                         "all of us", "барлығында бар", "бәрінде бар", "дайын", "жарамды")
_PASSPORT_YES_TOKENS = {"да", "есть", "yes", "yep", "yeah", "иә", "ия", "бар", "ок", "ok", "конечно"}
_PASSPORT_MAX_REPLY_TOKENS = 12


def _extract_passports(message: str, text: str, tokens: list[str], expecting: Sequence[str]) -> dict[str, Any]:
    """Recognise the answer to the passport question (RU / EN / KK).

    A passport word in the message always counts; without one, only a short reply to the
    pending question does, so an unrelated "нет" elsewhere can never flip the flag.
    """
    mentions = any(w in text for w in _PASSPORT_WORDS)
    awaited = PASSPORT_KEY in expecting
    if not mentions and not (awaited and 0 < len(tokens) <= _PASSPORT_MAX_REPLY_TOKENS):
        return {}
    if any(p in text for p in _PASSPORT_UNSURE):
        return {}
    token_set = set(tokens)
    negative = any(p in text for p in _PASSPORT_NO_PHRASES) or bool(token_set & _PASSPORT_NO_TOKENS)
    positive = any(p in text for p in _PASSPORT_YES_PHRASES) or bool(token_set & _PASSPORT_YES_TOKENS)
    if not negative and not positive:
        return {}
    value = not negative  # any caveat ("у ребёнка нет", "оформляем") outweighs a general "да"
    out: dict[str, Any] = {PASSPORT_KEY: value}
    detail = " ".join(message.split())
    if not value or len(tokens) > 4:
        out["passport_notes"] = detail[:300]
    return out


# ── extractors ───────────────────────────────────────────────────────────────


def _extract_budget(text: str, kzt_per_usd: int) -> Optional[int]:
    m = _USD_PRE.search(text) or _USD_POST.search(text)
    if m:
        return int(_num(m.group(1), m.group(2)) * kzt_per_usd) or None
    m = _MLN.search(text)
    if m:
        return int(_num(m.group(1), m.group(2)) * 1_000_000) or None
    m = _THOUSAND.search(text) or _THOUSAND_WORD.search(text)
    if m:
        value = int(_num(m.group(1), m.group(2)) * 1000)
        if value >= 30_000:
            return value
    m = _KZT.search(text)
    if m:
        return int(_num(m.group(1), m.group(2))) or None
    m = _CUE.search(text)
    if m:
        value = int(_num(m.group(1), m.group(2)))
        if value >= 30_000:
            return value
    for m in _BARE.finditer(text):
        value = int(_num(m.group(1), m.group(2)))
        if 100_000 <= value <= 10**10:
            return value
    return None


# ── budget range: "3-4млн", "3,5–4 млн", "от 3 до 4 млн", "$2000-3000" ───────────────────────────────────────
_RN = r"(\d{1,3}(?:[ ,]\d{3}){1,3}|\d{1,12})(?:[.,](\d{1,2}))?"
_RANGE_DASH = re.compile(r"(?<![\d.,])(\$ ?)?" + _RN + r" ?[-–—] ?(?:\$ ?)?" + _RN + r"(?![\d])")
_RANGE_FROM_TO = re.compile(
    r"(?:\bот|\bfrom|\bbetween)\s{0,2}(\$ ?)?" + _RN + r"\s{0,2}(?:млн|миллион\w{0,4}|mln|million|тыс\w{0,6}|k|к)?\s{0,2}(?:до|to|and|по|и)\s{0,2}(?:\$ ?)?" + _RN)
_RANGE_UNIT = re.compile(
    r"^ ?(?:(млн|миллион\w{0,4}|mln\b|million\b|m(?![a-z]))|(тыс\w{0,6}|мың\w{0,3}|thousand\b|k(?![a-zа-яё])|к(?![a-zа-яё])))?"
    r"(?: ?(?:\.|,)?(?: ?(?:в )?)?(\$|usd\b|долл\w{0,8}|бакс\w{0,4}|dollars?\b|₸|тг\b|тенге|теңге\w{0,4}|kzt\b|tenge\b))?")


def extract_budget_range(text: str, kzt_per_usd: int) -> Optional[tuple[int, int]]:
    """(low, high) in KZT when the text gives a budget corridor, else None.

    The unit after the second number applies to both ("3-4 млн" = 3–4 million). Bare numbers need to look like money
    (both at least 100 000), so dates ("10-17 июня") and nights ("7-10 ночей") are never read as a budget."""
    for pattern in (_RANGE_FROM_TO, _RANGE_DASH):
        for m in pattern.finditer(text):
            dollar_first = bool(m.group(1))
            a = _num(m.group(2), m.group(3))
            b = _num(m.group(4), m.group(5))
            tail = _RANGE_UNIT.match(text[m.end(): m.end() + 24])
            mln, thousand, currency = (tail.group(1), tail.group(2), tail.group(3)) if tail else (None, None, None)
            mult = 1_000_000 if mln else 1000 if thousand else 1
            usd = bool(dollar_first) or bool(currency and (currency == "$" or currency.startswith(("usd", "долл", "бакс", "dollar"))))
            if usd:
                lo, hi = a * mult * kzt_per_usd, b * mult * kzt_per_usd
            elif mult > 1 or currency:
                lo, hi = a * mult, b * mult
            elif a >= 100_000 and b >= 100_000:
                lo, hi = a, b
            else:
                continue
            lo, hi = sorted((int(lo), int(hi)))
            if lo > 0 and hi > lo and hi <= 10**10 and (lo >= 30_000 or usd and lo >= 100):
                return lo, hi
    return None


def _short_date_has_cue(text: str, start: int) -> bool:
    before = text[max(0, start - 25):start]
    return any(cue in before for cue in _DATE_CUES)


def _extract_date(text: str, tokens: list[str], today: date) -> tuple[Optional[date], Optional[int], list[Issue]]:
    """Return (check_in, nights_from_range, issues)."""
    issues: list[Issue] = []

    m = _ISO.search(text)
    if m:
        d = _safe_date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        if d is None:
            issues.append(Issue(code="invalid_date", field="check_in", params={"value": m.group(0)}))
            return None, None, issues
        return d, None, issues

    m = _DOT_YEAR.search(text)
    if m:
        year = int(m.group(3))
        year = year + 2000 if year < 100 else year
        d = _safe_date(year, int(m.group(2)), int(m.group(1)))
        if d is None:
            issues.append(Issue(code="invalid_date", field="check_in", params={"value": m.group(0)}))
            return None, None, issues
        return d, None, issues

    # "с 10 по 17 июня" -> check-in + nights
    for i in range(len(tokens) - 4):
        if tokens[i] == "с" and tokens[i + 1].isdigit() and tokens[i + 2] == "по" and tokens[i + 3].isdigit():
            month = month_of(tokens[i + 4])
            d1, d2 = int(tokens[i + 1]), int(tokens[i + 3])
            if month and 1 <= d1 < d2 <= 31:
                start = _roll_year(month, d1, today)
                if start is None:
                    issues.append(Issue(code="invalid_date", field="check_in", params={"value": f"{d1}.{month:02d}"}))
                    return None, None, issues
                return start, d2 - d1, issues

    # day + month name ("20 октября", "14th of October 2027")
    for i, tok in enumerate(tokens):
        if tok.isdigit() and 1 <= len(tok) <= 2:
            j = i + 1
            while j < len(tokens) and tokens[j] in _SUFFIX_TOKENS:
                j += 1
            month = month_of(tokens[j]) if j < len(tokens) else None
            if month:
                day = int(tok)
                year_tok = tokens[j + 1] if j + 1 < len(tokens) else ""
                if year_tok.isdigit() and len(year_tok) == 4 and year_tok.startswith("20"):
                    d = _safe_date(int(year_tok), month, day)
                else:
                    d = _roll_year(month, day, today)
                if d is None:
                    issues.append(Issue(code="invalid_date", field="check_in", params={"value": f"{day} {tokens[j]}"}))
                    return None, None, issues
                return d, None, issues

    # month name + day ("oct 20", "october 14th")
    for i, tok in enumerate(tokens[:-1]):
        month = month_of(tok)
        nxt = tokens[i + 1]
        if month and nxt.isdigit() and 1 <= len(nxt) <= 2:
            after = tokens[i + 2] if i + 2 < len(tokens) else ""
            if after and _starts(after, _NOT_A_DAY_AFTER):
                continue  # "may 7 nights"
            day = int(nxt)
            d = _roll_year(month, day, today)
            if d is None:
                issues.append(Issue(code="invalid_date", field="check_in", params={"value": f"{tok} {day}"}))
                return None, None, issues
            return d, None, issues

    # DD.MM without year: only with a date cue and never next to money/guest units
    for m in _DOT_SHORT.finditer(text):
        if _UNIT_AFTER_SHORT_DATE.match(text[m.end():m.end() + 12]):
            continue
        if not _short_date_has_cue(text, m.start()):
            continue
        d = _roll_year(int(m.group(2)), int(m.group(1)), today)
        if d is None:
            issues.append(Issue(code="invalid_date", field="check_in", params={"value": m.group(0)}))
            return None, None, issues
        return d, None, issues

    # month only ("в октябре", "in october")
    for i, tok in enumerate(tokens):
        month = month_of(tok)
        if month and i > 0 and tokens[i - 1] in _MONTH_PREPS:
            d = _roll_year(month, 15, today)
            if d is not None:
                return d, None, issues

    # relative
    if "послезавтра" in tokens:
        return today + timedelta(days=2), None, issues
    if "завтра" in tokens or "tomorrow" in tokens:
        return today + timedelta(days=1), None, issues
    for i, tok in enumerate(tokens[:-1]):
        if tok in {"через", "in"}:
            nxt = tokens[i + 1]
            if _starts(nxt, _WEEK_UNITS):
                return today + timedelta(days=7), None, issues
            if nxt.isdigit() and i + 2 < len(tokens):
                unit = tokens[i + 2]
                if _starts(unit, ("дн", "day")):
                    return today + timedelta(days=min(int(nxt), 400)), None, issues
                if _starts(unit, _WEEK_UNITS):
                    return today + timedelta(days=min(int(nxt), 50) * 7), None, issues
    if "next" in tokens and "week" in tokens:
        return today + timedelta(days=7), None, issues
    flexible = ("ближайш", "гибк", "любая", "любые", "любую", "asap", "flexible", "anytime", "any date", "any dates")
    if any(_starts(t, flexible) for t in tokens) or "без разницы" in text or "не важно" in text:
        return today + timedelta(days=21), None, issues
    return None, None, issues


def _number_before_unit(tokens: list[str], i: int) -> Optional[int]:
    tok = tokens[i]
    if tok.isdigit() and len(tok) <= 3:
        return int(tok)
    return _WORDNUM.get(tok)


def parse_message(
    message: str,
    *,
    today: Optional[date] = None,
    kzt_per_usd: int = 500,
    expecting: Sequence[str] = (),
) -> ParseResult:
    today = today or date.today()
    text = " ".join(message[:MAX_LEN].lower().split())
    tokens = geo.tokenize(text)
    raw: dict[str, Any] = {}
    issues: list[Issue] = []
    consumed: set[int] = set()
    resets: list[str] = []

    # geography
    country, city, unsupported = geo.find_destination(tokens)
    if country:
        raw["destination_country"] = country
        if city:
            raw["destination_city"] = city
    elif unsupported:
        raw["destination_country"] = unsupported
    dep = geo.find_departure(tokens)
    if dep and not geo.is_country_phrase(dep):                  # hard guard: the name of a country is never a departure city, even after «from / из / dan»
        raw["departure_city"] = dep

    # explicit resets
    if any(p in text for p in _RESET_ALL):
        resets.extend(["destination_country", "destination_city", "check_in", "nights", "adults",
                       "children", "children_ages", "budget_kzt", "meal_plan", "stars_min", "preferences"])
    no_kids = any(p in text for p in _NO_KIDS) or bool(_NO_KIDS_RE.search(text))
    if no_kids:
        raw["children"] = 0
        resets.append("children_ages")

    # "2+1" party shorthand
    m = _PLUS.search(text)
    if m and _plus_is_party(text):
        raw["adults"], raw["children"] = int(m.group(1)), int(m.group(2))

    # children / ages
    ages: list[int] = []
    for run_ages, run_idx in child_age_runs(tokens):
        ages.extend(run_ages)                                   # «3 ребенка 3 5 и 7 лет»: the first 3 is the count, the rest are all ages
        consumed.update(run_idx)
    for i, tok in enumerate(tokens[:-1]):
        if i in consumed:
            continue
        nxt = tokens[i + 1]
        value = _number_before_unit(tokens, i)
        if value is not None and value != 1 and nxt in ("ребёнок", "ребенок"):
            continue                                            # «трое + ребёнок 5 лет» is three adults and ONE child, not three children
        if value is not None and _starts(nxt, _CHILD_UNITS) and "children" not in raw:
            raw["children"] = value
            consumed.update({i, i + 1})
        elif value is not None and tok.isdigit() and _starts(nxt, _MONTH_UNITS) and value <= 24:
            ages.append(0)
            consumed.update({i, i + 1})
        elif value is not None and tok.isdigit() and _starts(nxt, _AGE_UNITS) and nxt not in _NOT_AGE and value <= 17:
            ages.append(value)
            consumed.update({i, i + 1})
    for group in _AGE_CUE.findall(text):
        ages.extend(int(a) for a in group if a and int(a) <= 17)
    if not ages and ("children" in raw and raw["children"] not in (None, 0) or "ребен" in text or "ребён" in text or "child" in text):
        ages = [int(a) for a in _PAREN_AGE.findall(text) if int(a) <= 17]
    if ages:
        raw["children_ages"] = ages
        raw.setdefault("children", len(ages))
    if "children" not in raw:
        if re.search(r"\bс (?:ребенком|ребёнком)\b|\bwith a child\b|\bwith my child\b|\bбаламен\b|\bбір\s+бала\b|\bбала\s+бар\b|\b(?:және|жэне)\s+бала\b", text):
            raw["children"] = 1

    # nights
    nights: Optional[int] = None
    for i, tok in enumerate(tokens[:-1]):
        if i in consumed:
            continue
        value = _number_before_unit(tokens, i)
        nxt = tokens[i + 1]
        if value is None:
            continue
        if i > 0 and tokens[i - 1] in {"через", "in", "за"} and _starts(nxt, _NIGHT_UNITS + _WEEK_UNITS):
            continue  # relative date, not a stay length
        if _starts(nxt, _NIGHT_UNITS):
            if nxt in ("ночей", "ночи") and (tok in _COLLECTIVE or tok in {"один", "одна", "одну"}):
                continue                                      # «нас четверо, ночей 9»: «четверо» are people, «ночей» belongs to the next number
            nights = value
            consumed.update({i, i + 1})
            break
        if _starts(nxt, _WEEK_UNITS):
            if tok in {"один", "одна", "одну"} and nxt in ("недели", "недель"):
                continue                                      # «я один, недели на две»: «один» is the party, «недели на две» is the stay
            nights = value * 7
            consumed.update({i, i + 1})
            break
    if nights is None:                                   # «ночей 8», «недели на две»
        for i, tok in enumerate(tokens[:-1]):
            nxt = tokens[i + 1]
            if i in consumed:
                continue
            plural = tok in ("ночей", "суток", "nights", "сутки") or not (i + 2 < len(tokens) and month_of(tokens[i + 2]))      # «ночей 8 мае» ≠ «в ночь 8 мая»
            if _starts(tok, ("ноч", "сут", "nights")) and nxt.isdigit() and 1 <= int(nxt) <= 60 and plural:
                nights = int(nxt)
                break
            if _starts(tok, _WEEK_UNITS) and nxt in {"на", "for"} and i + 2 < len(tokens) and _num_word(tokens[i + 2]):
                nights = _num_word(tokens[i + 2]) * 7
                break
    if nights is None:
        for i, tok in enumerate(tokens):
            if _starts(tok, _WEEK_UNITS) and i not in consumed and not (i > 0 and tokens[i - 1] in {"через", "next", "in"}):
                if i > 0 and tokens[i - 1] in {"на", "a", "one", "одну", "for"} or tok.startswith("недел") and tok.endswith(("ю", "я")):
                    nights = 7
                    break

    # dates
    check_in, range_nights, date_issues = _extract_date(text, tokens, today)
    issues.extend(date_issues)
    if check_in is not None:
        raw["check_in"] = check_in
    if nights is None and range_nights:
        nights = range_nights
    if nights is not None:
        raw["nights"] = nights

    # adults
    text_p = _PER_PERSON_RE.sub(" ", text)                       # a per-head price is not a party («1500$ на одного» keeps the 2 adults)
    tokens_p = tokens if text_p == text else geo.tokenize(text_p)
    if "adults" not in raw:
        adults: Optional[int] = _party_override(text_p)
        if adults is not None:
            raw["adults"] = adults
    if "adults" not in raw:
        adults = None
        consumed_p = consumed if tokens_p is tokens else set()
        for i, tok in enumerate(tokens_p[:-1]):
            if i in consumed_p:
                continue
            value = _number_before_unit(tokens_p, i)
            if value is not None and _starts(tokens_p[i + 1], _ADULT_UNITS):
                adults = value
                consumed.update({i, i + 1})
                break
        if adults is None:
            if any(p in text_p for p in _SOLO_PHRASES):
                adults = 1
            else:
                for i, tok in enumerate(tokens_p):
                    if tok in _PARTY_WORDS:
                        adults = _PARTY_WORDS[tok]
                        break
                    if tok in _PARTY_AFTER_NAS and i > 0 and tokens[i - 1] == "нас":       # "нас двое" (but not "двое детей")
                        adults = _PARTY_AFTER_NAS[tok]
                        break
                if adults is None and (re.search(r"\bfor\s+two\b(?!\s+(?:weeks?|nights?|days?|months?|hours?))", text) or "two adults" in text):
                    adults = 2
        if adults is not None:
            raw["adults"] = adults

    # budget
    corridor = extract_budget_range(text, kzt_per_usd)
    if corridor:
        raw["budget_min_kzt"], raw["budget_kzt"] = corridor
    else:
        budget = _extract_budget(text, kzt_per_usd)
        if budget is not None:
            raw["budget_kzt"] = budget

    # meal plan, stars, preferences
    for plan, phrases in _MEALS:
        if any(p in text for p in phrases):
            raw["meal_plan"] = plan
            break
    else:
        for tok in tokens:
            if tok in _MEAL_TOKENS:
                raw["meal_plan"] = _MEAL_TOKENS[tok]
                break
    m = _STARS.search(text)
    if m:
        raw["stars_min"] = int(m.group(1))
    prefs = [tag for tag, phrases in _PREFS if any(p in text for p in phrases)]
    if prefs:
        raw["preferences"] = prefs

    # bare-number replies ("7", "6 и 8") answered to a single pending question
    numeric_only = tokens and all(t.isdigit() or t in {"и", "and"} for t in tokens)
    if numeric_only and not any(k in raw for k in ("nights", "adults", "budget_kzt", "children_ages", "check_in")):
        pending = [s for s in expecting if s in ("nights", "adults", "children_ages", "budget_kzt")]
        numbers = [int(t) for t in tokens if t.isdigit()]
        if len(pending) == 1:
            slot = pending[0]
            if slot == "children_ages" and all(0 <= n <= 17 for n in numbers):
                raw["children_ages"] = numbers
            elif slot in ("nights", "adults") and len(numbers) == 1:
                raw[slot] = numbers[0]
            elif slot == "budget_kzt" and len(numbers) == 1:
                raw[slot] = numbers[0] * (1_000_000 if numbers[0] < 1000 else 1)

    passport = _extract_passports(message, text, tokens, expecting)
    if passport:
        # A short, passport-only reply must not leak into other slots (e.g. "до 2030" read as a budget or date).
        if PASSPORT_KEY in expecting and len(tokens) <= _PASSPORT_MAX_REPLY_TOKENS:
            raw, issues, resets = {}, [], []
        raw.update(passport)

    if resets:
        raw["reset_slots"] = [r for r in dict.fromkeys(resets) if r in get_args(SlotName)]

    slots, build_issues = build_slots_tolerant(raw)
    return ParseResult(slots=slots, issues=issues + build_issues, raw=raw)
