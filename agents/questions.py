"""Direct-question layer: answer first, clarify next.

A guest who asks «Аргентина есть?», «нужна ли виза в Черногорию?», «сколько стоит в Турцию?», «сколько лететь в Дубай?»,
«когда лучше ехать в Таиланд?» or «что лучше: Турция или Египет?» is asking a question — not filling in a form. This module

  * `classify`  — reads the question type from the wording (RU / KK / EN), never from a country list;
  * `answer`    — builds paragraph 1 of the reply from the live catalog, the knowledge base and the pricing engine
                   (hotel count, resorts, an indicative «from … ₸» price, flight time, visa rule, season), for ANY of the
                   catalogue countries, and an honest answer with close analogues for a country we do not sell.

Paragraph 2 (the soft question about dates / nights / party) stays in `advisor.follow_up`.
Prices are indicative and always come from `probe` (the optimizer); nothing here is invented.
"""

from __future__ import annotations

import re
from datetime import date, timedelta
from typing import Callable, Optional, Sequence

import pricing_engine as pe
from agents import knowledge as kb
from agents import knowledge_advisory as kba
from agents import messages as msg
from agents import service_info
from agents.knowledge_kk import CITY_FROM_KK, KK_IN_MONTH
from catalog import RESORT_KK, RESORT_RU
from schemas import (
    ARRIVAL_COUNTRIES,
    EUROPE_COUNTRIES,
    PASSPORT_MIN_VALIDITY_DAYS,
    REGION_COUNTRIES,
    SCHENGEN_COUNTRIES,
    SUPPORTED_COUNTRIES,
    VISA_FREE_COUNTRIES,
    Hotel,
    TravelContext,
    country_set,
)

Probe = Callable[..., Optional[int]]

AVAILABILITY, VISA, PRICE, FLIGHT, SEASON, COMPARISON = (
    "availability", "visa", "price_estimate", "flight_info", "season_advice", "comparison")
CATALOG, SITE, OFFTOPIC = service_info.CATALOG, service_info.SITE, service_info.OFFTOPIC
QUESTION_TYPES = (AVAILABILITY, VISA, PRICE, FLIGHT, SEASON, COMPARISON, CATALOG, SITE, OFFTOPIC)
# Types that are not about one destination: they are answered from the catalogue / the service itself and never touch the slots.
GENERAL_TYPES = (CATALOG, SITE, OFFTOPIC)

# ── classification ───────────────────────────────────────────────────────────
_IS_QUESTION = (
    "есть ли", "а есть", "делаете", "летаете", "возите", "работаете с", "продаете", "продаёте", "организуете", "отправляете",
    "нужна ли", "нужен ли", "нужно ли", "надо ли", "требуется ли", "сколько", "почём", "почем", "как погода", "какая погода",
    "какая там погода", "когда лучше", "когда ехать", "когда лететь", "что лучше", "лучше ли", "чем отличается", "в чём разница",
    "в чем разница", "как долетим", "как добраться", "правда ли", "можно ли", "можно ли без",
    "какой срок", "какой нужен", "срок действия", "бывают", "бывает", "включен", "включён", "включено", "входит", "входят", "реальн", "настоящ",
    "точные ли", "правда", "есть скидки", "скидки", "рассрочк",
    "у вас есть", "есть у вас", "что будет", "что происходит после", "не болады", "не істеймін", "нені білемін", "what happens", "шынайы",
    "қалай", "бар ма", "бола ма", "керек пе", "керек ме", "қанша", "қашан", "қайсысы", "қандай", "ұшасыздар ма", "ұшасыз ба", "жасайсыздар ма",
    "ұйымдастырасыздар ма", "ма?", "ба?", "ме?", "бе?", "па?", "пе?",
    "do you have", "do you fly", "do you offer", "do you do", "is there", "are there", "do i need", "is a visa", "is visa", "visa required",
    "how much", "how long", "how far", "how is the weather", "what's the weather", "whats the weather", "when is the best", "best time",
    "which is better", "what is better", "what's better", "can i", "is it", "does ",
)
_VISA_RE = re.compile(r"\bвиз(?!ит)\w*|\bбезвиз\w*|\bvisa\w*|\bшенген\w*|\bschengen\b|\bвиза\w*|\bвизасыз\w*", re.U)
_CHEAPEST_MARKS = (
    "самая дешёв", "самая дешев", "самая недорог", "самый дешёв", "самый дешев", "самый недорог", "дешевле всего", "подешевле всего",
    "самое дешёв", "самое дешев", "cheapest", "least expensive", "most affordable", "ең арзан", "ең тиімді баға",
)
_PRICE_MARKS = (
    "сколько стоит", "сколько будет стоить", "сколько стоят", "почём", "почем", "по чём", "от скольки", "какая цена", "какие цены",
    "цена на", "цены на", "стоимость", "сколько надо", "сколько нужно денег", "сколько денег", "в какую сумму",
    "how much", "price of", "prices for", "price for", " price", "prices ", "баға шынайы", "бағалар шынайы", "what does it cost", "cost of", "how expensive",
    "қанша тұрады", "бағасы қанша", "қанша болады", "қанша ақша", "баға",
)
_FLIGHT_MARKS = (
    "сколько лететь", "сколько лёту", "сколько лету", "сколько часов", "сколько времени лететь", "сколько в пути", "долго лететь",
    "прямой рейс", "прямые рейсы", "прямым рейсом", "прямой перелёт", "прямой перелет", "без пересадки", "есть прямой", "есть прямые",
    "время в пути", "как долетим", "как добраться", "длительность перелёта", "длительность перелета", "перелёт займёт", "перелет займет",
    "how long is the flight", "how long is the trip", "how long to fly", "how long does it take to fly", "flight time", "direct flight",
    "nonstop", "non-stop", "how far", "с пересадк", "без пересадк", "вылеты из", "вылет из", "вылеты в", "рейсы из", "рейсы в", "рейсы есть",
    "how many hours", "how many hrs", "layover", "with a stop", "with a connection", "flights from", "departures from", "fly from",
    "пересадкамен", "пересадка бар", "қайдан ұшасыз", "ұшақ бар ма", "қанша уақыт ұшамыз", "ұшу ұзақтығы",
    "қанша сағат", "ұшу қанша", "ұшу уақыты", "тікелей рейс", "тікелей ұшақ", "жолда қанша",
)
_SEASON_MARKS = (
    "как погода", "какая погода", "какая там погода", "погода", "когда лучше", "лучшее время", "лучшие месяцы", "в какое время",
    "когда ехать", "когда лететь", "когда там", "какой сезон", "сезон", "жарко ли", "холодно ли", "тепло ли", "купаться можно",
    "можно купаться", "дожд", "weather", "best time", "when is the best", "when to go", "season", "is it hot", "is it cold", "is it warm",
    "ауа райы", "қашан жақсы", "қай мезгіл", "маусым", "қашан барған", "қашан жақсырақ", "суық па", "ыстық па", "жылы ма",
)
_COMPARE_MARKS = (
    "что лучше", "что выбрать", "куда лучше", "лучше или", "сравни", "сравнить", "сравнение", "чем отличается", "чем отличаются",
    "в чём разница", "в чем разница", "разница между", "что интереснее", "что дешевле", "что дороже", " vs ", " versus ",
    "compare", "comparison", "which is better", "what is better", "what's better", "difference between", "which one", "or better",
    "қайсысы жақсы", "қайсысы тиімді", "салыстыр", "айырмашылығы", "қайсысы арзан", "қайсысын",
)
_AVAIL_MARKS = (
    "есть ли", "есть ", " есть", "делаете", "летаете", "возите", "работаете с", "продаете", "продаёте", "организуете", "отправляете",
    "бывают ли", "имеется", "доступн", "бар ма", "бола ма", "ұшасыздар ма", "ұшасыз ба", "жасайсыздар ма", "ұйымдастырасыздар ма",
    "do you have", "do you fly", "do you offer", "do you do", "do you sell", "is there", "are there", "available", "do you cover",
)


# Case forms / typos of the price, flight and season words («скока стоит», «стоимости перелёта», «погоды», «сезону»…).
_PRICE_RE = re.compile(
    r"ско[лк]\w*\s+(?:сто\w+|будет\s+сто\w+|денег|надо\s+денег|нужно\s+денег|выйдет|уйд[её]т|обойд[её]тся)|\bпоч[её]м\b|\bпо\s+ч[её]м\b|\bцен[аыуеойм]\w*|\bценник\w*|"
    r"\bцен\w*\s+(?:какие|каковы|какая)|ско[лк]\w*\s+(?:\w+\s+){1,2}?сто\w+|\bпо\s+деньг\w*|\bпо\s+д[еэ]н\w*|\bкакие\s+цены|\bқымбат\w*|\bшамамен\s+қанша|\broughly\s+how\s+much|\bhow\s+expensive|\bстоимост\w*|\bстои(?:т|ть|м)\b|\bстоят\b|\bпрайс\w*|\bдорого\b|\bдешев\w*|\bдорог[оа]\s+ли\b|\bбюджет\s+на\b|"
    r"қанша\s+тұр\w*|қанша\s+ақша|\bбағас\w*|\bhow\s+much\b|\bprice\w*|\bcost(?:s|ly|ing)?\b|\bexpensive\b|\bcheap\w*", re.I | re.U)
_FLIGHT_RE = re.compile(
    r"ско[лк]\w*\s+(?:лет\w+|л[её]т\w*|часов|времени\s+лет\w+|времени\s+в\s+пути|в\s+пути)|\bдолго\s+лет\w+|\bдолетим\b|\bдолетит\b|\bвремя\s+в\s+пути|\bпрям\w+\s+(?:рейс|перел[её]т)\w*|"
    r"\bпересадк\w*|\bрейс\w*\s+(?:из|в|есть|бывает)|\bpereletat?|\bflight\s+time\b|\bhow\s+(?:long|many\s+hours)\b.{0,25}\b(?:fly|flight)\b|\bқанша\s+(?:сағат|уақыт)\b|ұзақ\s+ұша\w*|қанша\s+ұша\w*|ұшу\s+ұзақтығ\w*|ұшақпен\s+қанша|ауыстырып\s+отыр\w*|тікелей\s+(?:рейс|ұшақ|ұш)\w*|рейс\w*\s+бола\s+ма", re.I | re.U)
_SEASON_RE = re.compile(
    r"\bкогда\s+(?:лучше|там|ехать|лететь|сезон|хорошо|теплее|жарче)|\bсезон\w*|\bпогод\w*|\bлучш\w+\s+(?:время|месяц\w*|сезон\w*)|\bв\s+как\w+\s+(?:месяц|врем)\w*|"
    r"\bжарк\w*|\bмезгіл\w*|\bқашан\s+(?:арзан|жақсы|барған|ұшқан)|\bwhen\s+is\s+it\s+(?:cheap|better|best)\w*|\bwhen\s+(?:to\s+go|should\s+we\s+go)|\bв\s+какое\s+врем\w*|\bхолодн\w*|\bтепл\w+\s+ли\b|\bкупальн\w*|\bдожд\w*|\bwhen\s+(?:is|to)\b.{0,20}\b(?:best|go)\b|\bweather\b|\bseason\b|\bауа\s+райы|\bмаусым\w*", re.I | re.U)


def _has(text: str, marks: Sequence[str]) -> bool:
    return any(m in text for m in marks)


_WH_START = ("когда ", "дорого", "дешево", "по деньгам", "в какое ", "қашан", "when ", "roughly", "как ", "почему", "зачем", "что ", "чем ", "кто ", "где ", "куда ", "какие ", "какой ", "какая ", "какое ", "откуда", "сколько",
             "how ", "why ", "what ", "who ", "where ", "which ", "does ", "do ", "is ", "are ", "can ",
             "қалай", "неге", "не ", "кім", "қайда", "қандай", "қай ", "қанша")


_OPENERS = re.compile(
    r"^(?:(?:привет|здравствуйте|здравствуй|добрый день|добрый вечер|доброе утро|ребят|ребята|скажите|подскажите|подскажи|слушайте|"
    r"эй|ну|слушай|слышь|короче|смотрите|смотри|ой|так|тогда|извините|простите|пожалуйста|плиз|а вот еще|а вот ещё|а еще|а ещё|а|и|кстати|вопрос|быстрый вопрос|такой вопрос|"
    r"сәлем|салем|сәлеметсіз бе|кешіріңіз|айтыңызшы|айтыңыз|ал|тағы|жылдам сұрақ|"
    r"hi|hello|hey|please|sorry|quick question|one more thing|and|also|btw|tell me)\b[\s,.!:;—-]*)+", re.I)
_ASK_WORDS = (" нужна", " нужен", " нужно", " надо", " требуется", " нужны", " керек", " нужна?", "что с ", "что по ", " is ", " do i ", " need")


def _strip_opener(text: str) -> str:
    return _OPENERS.sub("", text.strip(), count=1)


# A question without «?» (typed on a phone): the colloquial «от чего зависит…», «почему…», «а если…», «можно ли…», «расскажи про…» forms.
_COLLOQ_Q = re.compile(
    r"(?:^|[\s,.!;:—-])(?:"
    r"как\s+(?:это\s+|у\s+вас\s+)(?:\w+\s+){0,2}работа\w+|как\s+у\s+вас\s+(?:всё|все)\s+устроен\w*|от\s+чего|от\s+чего-то|почему|зачем|отчего|из-за\s+чего|как\s+(?:работает|работают|считается|считаются|считают|происходит|проходит|понять|узнать|определить|"
    r"рассчитывается|рассчитать|посчитать|выбрать|устроен\w*|это\s+работает|это\s+происходит|оформить|оформляется|оплатить|оплачивается|забронировать)|"
    r"что\s+(?:входит|включено|включает|значит|означает|если|будет|делать|за|такое|с|по)|а\s+если|что\s+если|а\s+правда|правда\s+что|правда\s+ли|"
    r"можно\s+ли|нужно\s+ли|надо\s+ли|обязательно\s+ли|реально\s+ли|возможно\s+ли|разрешено\s+ли|разрешают\s+ли|берут\s+ли|дают\s+ли|"
    r"расскажи\w*\s+(?:про|о|об|мне|как|что)|объясни\w*|поясни\w*|растолкуй\w*|подскажи\w*\s+(?:про|по|как|что|какой|какая|какие|сколько|нужно|можно)|"
    r"интересует\s+(?:вопрос|информаци|как|что)|хочу\s+(?:узнать|понять|выяснить|уточнить)|хотел\w*\s+(?:бы\s+)?(?:узнать|уточнить|понять|спросить)|"
    r"мне\s+(?:интересно|нужно\s+узнать|надо\s+узнать|непонятно)|не\s+(?:понимаю|понял\w*|пойму)|непонятно|в\s+чем|в\s+чём|от\s+чего\s+зависит|"
    r"сколько\s+(?:можно|разрешено|положено|весит|дают|берут)|какой\s+(?:вес|лимит|размер|максимум|минимум)|какая\s+норма|какие\s+нормы|какие\s+условия|какие\s+правила|"
    r"неден\s+байланысты|неге|қалай|қайда|не\s+үшін|не\s+істеу|түсіндір\w*|айтып\s+бер\w*|айтшы|айтыңызшы|бола\s+ма|болады\s+ма|керек\s+пе|керек\s+ме|қажет\s+пе|"
    r"мүмкін\s+бе|рұқсат\s+па|не\s+болады|не\s+кіреді|қанша|қандай|қалай\s+жұмыс|мынау|бұл\s+не|"
    r"what\s+does\s+.{1,40}\s+depend|what\s+(?:is|are|if|happens)|why|how\s+(?:does|do|is|are|can|much|many|long|to)|tell\s+me\s+(?:about|how|what)|explain|"
    r"what\s+if|can\s+i|do\s+i\s+need|is\s+it\s+(?:possible|true|ok|okay|allowed)|are\s+(?:they|we)\s+allowed|does\s+it|i\s+(?:want|need)\s+to\s+(?:know|understand)|"
    r"откуда|кто\s+(?:такой|такая|такие|это|вы|подтверждает|отвечает|решает|будет|звонит)|куда\s+(?:девается|уходят|уходит)|интересно\s+(?:как|что|почему|можно|а|ли)|(?<=\s)(?:ма|ба|бе|ме|па|пе)(?=$|[\s,.!?;:])|"
    r"i\s+wonder|wondering|curious\s+(?:about|how|what)|depends?\s+on|how\s+much|what\s+about"
    r")(?=$|[\s,.!?;:—-])", re.I | re.U)


_ENDS_WH = re.compile(r"\b(?:какие|какой|какая|какое|каков\w*|қандай)\s*[)?!.]*$", re.I | re.U)


def is_question(text: str) -> bool:
    core = _strip_opener(text)
    return (bool(_COLLOQ_Q.search(text)) or bool(_ENDS_WH.search(text.strip())) or "?" in text or _has(text, _IS_QUESTION) or text.rstrip().endswith((" ма", " ба", " бе", " ме", " па", " пе"))
            or core.startswith(_WH_START) or bool(re.search(r"\bли\b", text)) or (len(text.split()) <= 5 and bool(re.search(r"\bесть\b", text))) or _has(f" {core} ", _ASK_WORDS))


def is_strong_question(text: str) -> bool:
    """A real question: «?», an interrogative phrase, a «…ли» / «…ма» particle. Weaker than is_question: «не знаю…» does not count."""
    return "?" in text or bool(_COLLOQ_Q.search(text)) or bool(re.search(r"\bли\b", text)) or text.rstrip().endswith((" ма", " ба", " бе", " ме", " па", " пе"))


_OR_WORDS = (" или ", " or ", " немесе ", " әлде ", " vs ", " против ", " versus ", " мен ")


# «что лучше», «which resort is better», «қайсысы жақсы»: a request to choose between the places named
_COMPARE_RE = re.compile(
    r"что\s+лучше|что\s+выбрать|куда\s+лучше|какой\s+лучше|какая\s+лучше|какое\s+лучше|где\s+лучше|лучше\s+(?:для|выбрать|ехать|лететь)|что\s+посоветуе\w*|"
    r"что\s+(?:интереснее|дешевле|дороже|красивее)|какую\s+(?:страну|выбрать)|выбрать\s+(?:из|между)|между\s+\w+\s+и\s+\w+|"
    r"which\b.{0,30}\b(?:better|best|cheaper|nicer|choose|pick|prefer|recommend)|which\s+(?:one|resort|country|destination|place|of)|what'?s\s+(?:better|best)|better\s+(?:choice|option|for)|"
    r"\bchoose\s+between|\bpick\s+between|\bbetween\b.{1,30}\band\b|"
    r"қайсысы|қайсы\s+жақсы|қайсысын|қайсысы\s+дұрыс|қайсы\s+тиімді|қайсысына", re.I | re.U)


# «can you give me info from Japan to Italy», «расскажи про Японию и Италию», «Жапония мен Италия туралы айтып бер»: a short reference on every place named
_INFO_WORDS = re.compile(r"\binfo\b|information|\binformat|tell\s+me|\babout\b|details|\bgive\s+me\b|\bwhat\s+can\s+you\s+(?:say|tell)|\bany\s+advice|"
                         r"расскаж|расскаж|информац|подскаж|справк|что\s+(?:по|скажешь|скажете)|инфо\b|"
                         r"туралы|жайлы|айтып\s+бер|айтыңыз|ақпарат|мәлімет|нұсқа", re.I | re.U)
# «from X to Y», «из X в Y», «X-тан Y-ға»: two places named as a route, not a departure city
_FROM_TO = re.compile(r"\b(?:from|ex)\b.{1,60}?\b(?:to|into|and)\b|\b(?:из|со)\b.{1,60}?\b(?:в|во|на)\b|\b\w+(?:дан|ден|тан|тен|нан|нен)\b.{1,40}?\b\w+(?:ға|ге|қа|ке|на|не)\b", re.I | re.U)


def is_multi_info(text: str, places: int, n_unsupported: int) -> bool:
    """A neutral request for information about two or more places where at least one has no online calculation (or a from-to route of places)."""
    if places < 2:
        return False
    if _FROM_TO.search(text):
        return True
    return n_unsupported >= 1 and bool(_INFO_WORDS.search(text))


def is_comparison(text: str, n_countries: int, n_unsupported: int = 0, *, asked: bool = False) -> bool:
    """Two or more places joined by «или / or / vs / немесе / әлде / мен» (or a «what is better» mark): the guest compares, nothing is chosen yet.

    «мен» is also «and» / «I» in Kazakh, so it counts only inside a question or beside a comparison mark.
    A neutral request for information about two places («info from Japan to Italy») is answered the same way, side by side."""
    places = n_countries + n_unsupported
    if places < 2:
        return False
    padded = f" {text} "
    if n_countries >= 1 and (_has(padded, _COMPARE_MARKS) or _COMPARE_RE.search(text)):
        return True
    if n_countries >= 1 and _has(padded, _OR_WORDS[:6]):
        return True
    if n_countries >= 1 and asked and " мен " in padded:
        return True
    if n_countries == 0 and n_unsupported >= 2 and (_has(padded, _COMPARE_MARKS) or _COMPARE_RE.search(text) or _has(padded, _OR_WORDS[:6])):
        return True
    return is_multi_info(text, places, n_unsupported)


_FOCUS_NOUNS = (
    (VISA, re.compile(r"\bвиз\w*|\bvisa\w*|\bшенген|\bвиза", re.I | re.U)),
    (FLIGHT, re.compile(r"перел[её]т\w*|\bл[её]та\b|\bл[её]ту\b|\bрейс\w*|\bflight\w*|ұшу\b|ұшақ\w*|\bлететь\b|\bflying\b|\bfly\b", re.I | re.U)),
    (SEASON, re.compile(r"\bсезон\w*|\bпогод\w*|\bseason\w*|\bweather\b|маусым\w*|ауа\s+райы|\bwhen\b|\bкогда\b|\bқашан\b", re.I | re.U)),
    (PRICE, re.compile(r"\bцен\w*|\bстоим\w*|\bстоит\b|\bprice\w*|\bcost\w*|\bбаға\w*|\bденег\b|\bдорого\b|\bexpensive\b|\bbudget\b", re.I | re.U)),
)


def classify(text: str, *, n_countries: int = 0, n_unsupported: int = 0, n_tokens: int = 99, focus: bool = False) -> Optional[str]:
    """Question type of a message (lower-cased, whitespace-normalised) or None when it is not a question.

    `n_countries` is the number of distinct supported destinations the message names (a comparison needs two)."""
    if not text:
        return None
    asked = (is_question(text) or bool(_VISA_RE.search(text)) or _has(text, _FLIGHT_MARKS + _PRICE_MARKS + _CHEAPEST_MARKS)
             or bool(_FLIGHT_RE.search(text)) or bool(_PRICE_RE.search(text) and re.search(r"ско[лк]|поч[её]м|стои|how\s+much|қанша", text))
             or (n_countries == 0 and n_unsupported == 0 and service_info.is_topic_phrase(text)))
    if is_comparison(text, n_countries, n_unsupported, asked=asked):
        return COMPARISON
    general = service_info.classify(text, n_countries=n_countries, n_places=n_unsupported, question=asked)
    if general is None and focus and n_countries == 0 and n_unsupported == 0 and n_tokens <= 9 and not re.search(r"\d", text):
        # right after a recommendation a short «а перелёт сколько» / «цены какие» / «когда там лучше» is a question about the suggested options
        for qtype, rx in _FOCUS_NOUNS:
            if rx.search(text):
                return qtype
    if general == CATALOG:
        return CATALOG
    if not asked and general is None:
        return None
    if _VISA_RE.search(text):
        return VISA
    if general == SITE:
        topics = service_info.site_topics(text, question=asked)
        if topics == ["passport"] and n_countries >= 1:        # «срок паспорта для Турции» — the visa answer carries the passport rule
            return VISA
        return SITE
    if general == OFFTOPIC:
        return OFFTOPIC
    if not asked:
        return None
    if _has(text, _FLIGHT_MARKS) or _FLIGHT_RE.search(text):
        return FLIGHT
    if _has(text, _PRICE_MARKS + _CHEAPEST_MARKS) or _PRICE_RE.search(text):
        return PRICE
    if _has(text, _SEASON_MARKS) or _SEASON_RE.search(text):
        return SEASON
    if _has(text, _AVAIL_MARKS) or (n_tokens <= 5 and "?" in text):
        return AVAILABILITY
    return None


# ── copy helpers ─────────────────────────────────────────────────────────────
def _lg(lang: str) -> str:
    return lang if lang in ("en", "kk") else "ru"


def _p(lang: str, ru: str, en: str, kk: str) -> str:
    lg = _lg(lang)
    return en if lg == "en" else kk if lg == "kk" else ru


_MONTH_NOM = {
    "ru": ["январь", "февраль", "март", "апрель", "май", "июнь", "июль", "август", "сентябрь", "октябрь", "ноябрь", "декабрь"],
    "en": ["January", "February", "March", "April", "May", "June", "July", "August", "September", "October", "November", "December"],
    "kk": ["қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан"],
}
_MONTH_PREP_RU = ["январе", "феврале", "марте", "апреле", "мае", "июне", "июле", "августе", "сентябре", "октябре", "ноябре", "декабре"]


def _in_month(lang: str, month: int) -> str:
    lg = _lg(lang)
    return f"in {_MONTH_NOM['en'][month - 1]}" if lg == "en" else KK_IN_MONTH[month - 1] if lg == "kk" else f"в {_MONTH_PREP_RU[month - 1]}"


def _name(country: str, lang: str) -> str:
    return msg.COUNTRY_NAMES[_lg(lang)].get(country, country)


def _origin_from(ctx: TravelContext, lang: str) -> str:
    city = ctx.departure_city or "Astana"
    lg = _lg(lang)
    if lg == "en":
        return f"from {msg.CITY_NAMES['en'][city]}"
    return CITY_FROM_KK[city] if lg == "kk" else f"из {msg.CITY_FROM_RU[city]}"


def _hotels_label(lang: str, n: int) -> str:
    lg = _lg(lang)
    if lg == "ru":
        return f"{n} {msg._plural_ru(n, 'отель', 'отеля', 'отелей')}"
    if lg == "kk":
        return f"{n} қонақүй"
    return f"{n} hotel{'s' if n != 1 else ''}"


def _resort_label(resort: str, lang: str) -> str:
    lg = _lg(lang)
    return RESORT_RU.get(resort, resort) if lg == "ru" else RESORT_KK.get(resort, resort) if lg == "kk" else resort


def _money(v: int) -> str:
    return msg.money(int(round(v, -3)))


def _party_phrase(lang: str, adults: int, children: int) -> str:
    lg = _lg(lang)
    if lg == "ru":
        if not children:
            return {1: "на одного", 2: "за двоих"}.get(adults, f"на {adults} взр.")
        return f"на {adults} взр. + {children} дет."
    if lg == "kk":
        if not children:
            return {1: "бір адамға", 2: "екі адамға"}.get(adults, f"{adults} ересекке")
        return f"{adults} ересек + {children} бала үшін"
    if not children:
        return {1: "for one", 2: "for two"}.get(adults, f"for {adults} adults")
    return f"for {adults} adults + {children} children"


# ── data lookups ─────────────────────────────────────────────────────────────
def _hotels_of(catalog: Sequence[Hotel], country: str, city: Optional[str] = None) -> list[Hotel]:
    rows = [h for h in catalog if h.country in country_set(country)]
    if city:
        in_city = [h for h in rows if city.lower() in h.resort.lower()]
        if in_city:
            return in_city
    return rows


def _resorts(hotels: Sequence[Hotel], lang: str, limit: int = 3) -> str:
    counts: dict[str, int] = {}
    for h in hotels:
        counts[h.resort] = counts.get(h.resort, 0) + 1
    ordered = sorted(counts, key=lambda r: (-counts[r], r))
    shown = [_resort_label(r, lang) for r in ordered[:limit]]
    extra = len(ordered) - len(shown)
    text = ", ".join(shown)
    if extra > 0:
        text += _p(lang, f" и ещё {extra}", f" and {extra} more", f" және тағы {extra}")
    return text


def _reference_ctx(ctx: TravelContext, months: list[int], today: date) -> TravelContext:
    """The party and dates a reference price is quoted for: what the guest said, otherwise 2 adults / 7 nights in the month asked."""
    adults = ctx.adults or 2
    kids = ctx.children if (ctx.children and len(ctx.children_ages) >= ctx.children) else 0
    ages = list(ctx.children_ages[:kids]) if kids else []
    check_in = ctx.check_in
    if check_in is None:
        month = months[0] if months else ctx.travel_month
        if month:
            for year in (today.year, today.year + 1):
                cand = date(year, month, 15)
                if cand >= today + timedelta(days=3):
                    check_in = cand
                    break
        if check_in is None:
            check_in = today + timedelta(days=45)
    return ctx.model_copy(update={"adults": adults, "children": kids, "children_ages": ages, "check_in": check_in,
                                  "nights": ctx.nights or 7, "new_year": False})


def _price_for(country: str, ref: TravelContext, probe: Optional[Probe], city: Optional[str] = None) -> Optional[int]:
    if probe is None:
        return None
    try:
        return probe(country, ref, city)
    except Exception:       # a reference price is a nicety: never break the chat over it
        return None


def _price_phrase(lang: str, price: Optional[int], ref: TravelContext, ctx: TravelContext, *, with_origin: bool = True) -> str:
    if price is None:
        return ""
    party = _party_phrase(lang, ref.adults or 2, ref.children)
    nights = msg.nights_label(_lg(lang), ref.nights or 7)
    origin = (" " + _origin_from(ctx, lang)) if with_origin else ""
    return _p(
        lang,
        f"пакеты с перелётом{origin} от ~{_money(price)} ₸ {party} на {nights} (ориентир, зависит от отеля и даты)",
        f"packages with flights{origin} from ~{_money(price)} ₸ {party} for {nights} (indicative, depends on the hotel and date)",
        f"ұшақ билетін қоса пакеттер{origin} ~{_money(price)} ₸ бастап, {party}, {nights} (бағдарлық баға, қонақүй мен күнге байланысты)",
    )


# ── visa ─────────────────────────────────────────────────────────────────────
_VISA_DAYS = {"Argentina": 30, "Montenegro": 30}      # the stays stated in the catalogue; other visa-free rules are not quoted by days


def visa_kind(country: str) -> str:
    if country in ARRIVAL_COUNTRIES:
        return "arrival"
    if country in SCHENGEN_COUNTRIES:
        return "schengen"
    if country == "Cyprus":
        return "cyprus"
    if country in VISA_FREE_COUNTRIES:
        return "free"
    return "unknown"


def visa_short(country: str, lang: str) -> str:
    kind = visa_kind(country)
    days = _VISA_DAYS.get(country)
    if kind == "free":
        return _p(lang, "безвиз для граждан РК" + (f" до {days} дней" if days else ""),
                  "visa-free for Kazakhstan citizens" + (f" for up to {days} days" if days else ""),
                  "ҚР азаматтары үшін визасыз" + (f" ({days} күнге дейін)" if days else ""))
    if kind == "arrival":
        return _p(lang, "виза по прилёту (правила недавно менялись — менеджер уточнит)", "visa on arrival (the rules changed recently — a manager will confirm)",
                  "виза келген кезде рәсімделеді (ереже жақында өзгерді — менеджер нақтылайды)")
    if kind == "schengen":
        return _p(lang, "нужна шенгенская виза", "a Schengen visa is required", "Шенген визасы қажет")
    if kind == "cyprus":
        return _p(lang, "нужна виза (Pro-Visa)", "a visa (Pro-Visa) is required", "виза (Pro-Visa) қажет")
    return _p(lang, "визовые правила уточнит менеджер", "a manager will confirm the visa rules", "виза ережесін менеджер нақтылайды")


def _passport_months(country: str) -> int:
    return round(PASSPORT_MIN_VALIDITY_DAYS.get(country, 180) / 30)


_CHILD_MARKS = ("ребён", "ребен", "дет", "малыш", "child", "kid", "baby", "toddler", "бала", "нәресте", "сәби")


def visa_answer(country: str, lang: str, text: str = "") -> str:
    """The visa / passport answer; when the guest travels with a child, the child's own-passport rule is added."""
    base = _visa_core(country, lang)
    if text and _has(text, _CHILD_MARKS):
        base += " " + _p(
            lang,
            "Для ребёнка нужен собственный загранпаспорт (вписать его в паспорт родителя нельзя), срок действия — тот же.",
            "A child needs their own passport (they cannot be added to a parent's passport), with the same validity requirement.",
            "Балаға жеке шетелдік паспорт қажет (оны ата-ананың паспортына жазуға болмайды), жарамдылық мерзімі — сондай.")
    return base


def _visa_core(country: str, lang: str) -> str:
    if country in REGION_COUNTRIES:
        free = [c for c in country_set(country) if visa_kind(c) == "free"]
        names = ", ".join(_name(c, lang) for c in free)
        return _p(
            lang,
            f"Европа — виза зависит от страны: без визы для граждан РК — {names}; для остальных (Шенген и Кипр) нужна виза, "
            f"оформлять её лучше заранее. Загранпаспорт должен быть действителен не менее 6 месяцев на момент возвращения.",
            f"Europe — it depends on the country: visa-free for Kazakhstan citizens — {names}; the rest (Schengen and Cyprus) need a visa, "
            f"best arranged in advance. The passport must be valid for at least 6 months at the time of return.",
            f"Еуропа — елге байланысты: ҚР азаматтары үшін визасыз — {names}; қалғандарына (Шенген және Кипр) виза қажет, оны алдын ала рәсімдеген дұрыс. "
            f"Шетелдік паспорт қайтқан күні кемінде 6 ай жарамды болуы керек.")
    name = _name(country, lang)
    kind = visa_kind(country)
    months = _passport_months(country)
    passport = _p(lang, f"Загранпаспорт должен быть действителен не менее {months} месяцев на момент возвращения.",
                  f"The passport must be valid for at least {months} months at the time of return.",
                  f"Шетелдік паспорт қайтқан күні кемінде {months} ай жарамды болуы керек.")
    note = _p(lang, "Правила могут меняться — менеджер проверит условия перед бронированием.",
              "Rules can change — a manager will double-check them before booking.",
              "Ережелер өзгеруі мүмкін — брондау алдында менеджер тексереді.")
    days = _VISA_DAYS.get(country)
    if kind == "free":
        stay = _p(lang, f" (пребывание до {days} дней)", f" (stay up to {days} days)", f" ({days} күнге дейін болуға болады)") if days else ""
        return _p(lang, f"{name}: для граждан РК виза не нужна — безвиз{stay}. {passport} {note}",
                  f"{name}: Kazakhstan citizens do not need a visa — it is visa-free{stay}. {passport} {note}",
                  f"{name}: ҚР азаматтарына виза қажет емес — визасыз режим{stay}. {passport} {note}")
    if kind == "arrival":
        return _p(lang, f"{name}: для граждан РК виза оформляется по прилёту в аэропорту (виза по прилёту); правила недавно менялись для туристов, "
                        f"поэтому менеджер проверит актуальные условия перед бронированием. {passport}",
                  f"{name}: Kazakhstan citizens get a visa on arrival at the airport; the rules for tourists changed recently, "
                  f"so a manager will check the current conditions before booking. {passport}",
                  f"{name}: ҚР азаматтары үшін виза әуежайға келгенде рәсімделеді (виза келген кезде); туристерге арналған ереже жақында өзгерді, "
                  f"сондықтан менеджер брондау алдында ағымдағы шарттарды тексереді. {passport}")
    if kind == "schengen":
        return _p(lang, f"{name}: нужна шенгенская виза — подавайте документы заранее (обычно за 1–2 месяца до поездки). {passport} {note}",
                  f"{name}: a Schengen visa is required — apply in advance (usually 1–2 months before the trip). {passport} {note}",
                  f"{name}: Шенген визасы қажет — құжаттарды алдын ала тапсырыңыз (әдетте сапарға 1–2 ай қалғанда). {passport} {note}")
    if kind == "cyprus":
        return _p(lang, f"{name}: нужна виза — для Кипра оформляется Pro-Visa, лучше заранее. {passport} {note}",
                  f"{name}: a visa is required — Cyprus uses the Pro-Visa, best arranged in advance. {passport} {note}",
                  f"{name}: виза қажет — Кипр үшін Pro-Visa рәсімделеді, алдын ала жасаған дұрыс. {passport} {note}")
    return _p(lang, f"{name}: визовые правила для граждан РК уточнит менеджер. {passport}",
              f"{name}: a manager will confirm the visa rules for Kazakhstan citizens. {passport}",
              f"{name}: ҚР азаматтары үшін виза ережесін менеджер нақтылайды. {passport}")


# ── flight ───────────────────────────────────────────────────────────────────
def _flight(country: str, ctx: TravelContext, today: date, catalog: Sequence[Hotel], city: Optional[str]):
    origin = ctx.departure_city or "Astana"
    main = country if country in pe.FLIGHT_ROUTES else (country_set(country)[0] if country in REGION_COUNTRIES else country)
    airport = None
    if city:
        hotels = _hotels_of(catalog, main, city)
        airports = {h.airport_code for h in hotels if h.airport_code}
        if len(airports) == 1:
            airport = next(iter(airports))
    depart = ctx.check_in or today + timedelta(days=45)
    try:
        return pe.build_flight(origin, main, depart, depart + timedelta(days=(ctx.nights or 7)), 1, [], 500, airport=airport)
    except Exception:
        return None


def _duration_text(lang: str, duration: str) -> str:
    m = re.match(r"(\d+)h\s*(\d+)m", duration or "")
    if not m:
        return duration
    h, mi = int(m.group(1)), int(m.group(2))
    return _p(lang, f"{h} ч {mi:02d} мин", f"{h} h {mi:02d} min", f"{h} сағ {mi:02d} мин")


def flight_answer(country: str, ctx: TravelContext, lang: str, today: date, catalog: Sequence[Hotel], city: Optional[str]) -> str:
    if country in REGION_COUNTRIES:
        country = "Italy"
    fl = _flight(country, ctx, today, catalog, city)
    name = _name(country, lang) + (f" ({_resort_label(city, lang)})" if city else "")
    if fl is None:
        return ""
    origin = _origin_from(ctx, lang)
    dur = _duration_text(lang, fl.duration)
    if fl.stops == 0:
        way = _p(lang, f"прямой рейс, {fl.airline}", f"a direct flight, {fl.airline}", f"тікелей рейс, {fl.airline}")
    else:
        way = _p(lang, f"с пересадкой ({fl.stops}), {fl.airline}", f"with a connection ({fl.stops} stop{'s' if fl.stops > 1 else ''}), {fl.airline}",
                 f"ауысып ұшады ({fl.stops}), {fl.airline}")
    return _p(
        lang,
        f"{name}: {origin} лёта около {dur} в одну сторону — {way}. Время и расписание ориентировочные, точные рейсы подтвердит менеджер.",
        f"{name}: the flight {origin} takes about {dur} one way — {way}. Times are indicative; a manager will confirm the exact flights.",
        f"{name}: {origin} ұшу шамамен {dur} — {way}. Уақыт бағдарлық, нақты рейстерді менеджер растайды.",
    )


# ── season ───────────────────────────────────────────────────────────────────
def _ranges(months: list[int], lang: str) -> str:
    names = _MONTH_NOM[_lg(lang)]
    months = sorted(set(months))
    runs: list[list[int]] = []
    for m in months:
        if runs and m == runs[-1][-1] + 1:
            runs[-1].append(m)
        else:
            runs.append([m])
    if len(runs) > 1 and runs[0][0] == 1 and runs[-1][-1] == 12:       # December–March is one season, not two
        runs[0] = runs.pop() + runs[0]
    out = [names[r[0] - 1] if len(r) == 1 else f"{names[r[0] - 1]}–{names[r[-1] - 1]}" for r in runs]
    return ", ".join(out)


def _dest_for(country: str, city: Optional[str]) -> Optional[kb.Dest]:
    keys = kb.COUNTRY_TO_KEYS.get(country, ())
    if not keys:
        return None
    if city:
        for k in keys:
            resort = (kb.DESTINATIONS[k].city_name or "").lower()
            if resort and (resort in city.lower() or city.lower() in resort):
                return kb.DESTINATIONS[k]
    return kb.DESTINATIONS[keys[0]]


# Countries the knowledge base does not carry as a beach «destination» (city / mixed trips): best months and one honest line.
_SEASON_FALLBACK: dict[str, tuple[tuple[int, ...], str, str, str]] = {
    "Argentina": ((3, 4, 5, 9, 10, 11),
                  "в южном полушарии времена года обратные: весной и осенью (+18…26 °C) комфортнее всего; декабрь–февраль — лето, жарко и влажно (+30…35 °C), особенно в Игуасу",
                  "seasons are reversed in the southern hemisphere: spring and autumn (+18…26 °C) are the most comfortable; December–February is summer, hot and humid (+30…35 °C), especially at Iguazú",
                  "оңтүстік жарты шарда мезгілдер кері: көктем мен күзде (+18…26 °C) ең жайлы; желтоқсан–ақпан — жаз, ыстық әрі ылғалды (+30…35 °C), әсіресе Игуасуда"),
    "Italy": ((5, 6, 9, 10),
              "пляжи Римини работают с июня по сентябрь (море +23…26 °C в июле–августе); для Рима и экскурсий лучше апрель–июнь и сентябрь–октябрь, без жары",
              "the Rimini beaches work June to September (sea +23…26 °C in July–August); for Rome and sightseeing April–June and September–October are best, without the heat",
              "Римини жағажайлары маусымнан қыркүйекке дейін жұмыс істейді (шілде–тамызда теңіз +23…26 °C); Рим мен экскурсияларға сәуір–маусым және қыркүйек–қазан, ыстықсыз қолайлы"),
    "France": ((5, 6, 9, 10),
               "для Парижа лучше апрель–июнь и сентябрь–октябрь; на пляжах Ниццы купаются с июня по сентябрь; зимой прохладно, зато нет очередей",
               "Paris is best in April–June and September–October; Nice beaches are for swimming June to September; winter is cool but quiet",
               "Париж үшін сәуір–маусым және қыркүйек–қазан қолайлы; Ницца жағажайында маусымнан қыркүйекке дейін жүзуге болады; қыста салқын, бірақ тыныш"),
    "Greece": ((6, 7, 8, 9),
               "на Крите и Родосе вода +23…26 °C, май и октябрь — мягкое «бархатное» межсезонье; июль–август жарко (+33…36 °C)",
               "sea in Crete and Rhodes is +23…26 °C; May and October are a gentle shoulder season; July–August is hot (+33…36 °C)",
               "Крит пен Родоста су +23…26 °C; мамыр мен қазан — жұмсақ аралық кезең; шілде–тамыз ыстық (+33…36 °C)"),
    "Czechia": ((4, 5, 6, 9, 10),
                "Прага лучше всего весной и в начале осени (+15…24 °C); в декабре — рождественские ярмарки, но холодно (около 0 °C)",
                "Prague is best in spring and early autumn (+15…24 °C); December brings Christmas markets but it is cold (about 0 °C)",
                "Прага көктемде және күздің басында (+15…24 °C) ең жақсы; желтоқсанда Рождество жәрмеңкелері өтеді, бірақ суық (шамамен 0 °C)"),
    "Hungary": ((4, 5, 6, 9, 10),
                "Будапешт хорош в апреле–июне и сентябре–октябре (+15…25 °C); термальные бани работают круглый год, в декабре — ярмарки",
                "Budapest is lovely in April–June and September–October (+15…25 °C); the thermal baths work all year, December has Christmas markets",
                "Будапешт сәуір–маусым және қыркүйек–қазан айларында (+15…25 °C) тамаша; термалды моншалар жыл бойы жұмыс істейді, желтоқсанда жәрмеңкелер өтеді"),
    "Cyprus": ((5, 6, 9, 10),
               "купальный сезон — с мая по октябрь; в июле–августе жарко (+33…36 °C), самое приятное время — май–июнь и сентябрь–октябрь (вода +22…27 °C)",
               "the swimming season is May to October; July–August is hot (+33…36 °C), the nicest months are May–June and September–October (sea +22…27 °C)",
               "жүзу маусымы — мамырдан қазанға дейін; шілде–тамызда ыстық (+33…36 °C), ең жайлы кезең — мамыр–маусым және қыркүйек–қазан (су +22…27 °C)"),
    "Germany": ((5, 6, 7, 8, 9),
                "лучше всего с мая по сентябрь (+18…26 °C); в конце сентября — Октоберфест в Мюнхене, в декабре — рождественские ярмарки (холодно)",
                "best from May to September (+18…26 °C); Oktoberfest in Munich runs from late September, December has Christmas markets (cold)",
                "мамырдан қыркүйекке дейін (+18…26 °C) ең қолайлы; қыркүйектің соңында Мюнхенде Октоберфест, желтоқсанда Рождество жәрмеңкелері (суық)"),
    "Austria": ((5, 6, 9, 10),
                "Вена лучше всего в апреле–июне и сентябре–октябре (+15…25 °C); в декабре — рождественские ярмарки, но холодно",
                "Vienna is best in April–June and September–October (+15…25 °C); December has Christmas markets, but it is cold",
                "Вена сәуір–маусым және қыркүйек–қазан айларында (+15…25 °C) ең жақсы; желтоқсанда Рождество жәрмеңкелері өтеді, бірақ суық"),
}


def season_answer(country: str, city: Optional[str], months: list[int], lang: str) -> str:
    if country in REGION_COUNTRIES:
        return ""
    lg = _lg(lang)
    d = _dest_for(country, city)
    if d is None:
        fallback = _SEASON_FALLBACK.get(country)
        if not fallback:
            return ""
        best, ru, en, kk = fallback
        name = _name(country, lang)
        text = _p(lang, ru, en, kk)
        head = _p(lang, f"{name}: лучшее время — {_ranges(list(best), lang)}; ", f"{name}: the best time is {_ranges(list(best), lang)}; ",
                  f"{name}: ең қолайлы кезең — {_ranges(list(best), lang)}; ")
        return head + text + "."
    best_score = max(d.beach)
    best = [i + 1 for i, v in enumerate(d.beach) if v == best_score or v >= 3]
    title = _name(country, lang) + (f" ({_resort_label(d.city_name, lang)})" if d.city_name else "")
    parts = [_p(lang, f"{title}: лучшее время для пляжного отдыха — {_ranges(best, lang)}.",
                f"{title}: the best time for a beach holiday is {_ranges(best, lang)}.",
                f"{title}: жағажай демалысына ең қолайлы кезең — {_ranges(best, lang)}.")]
    if months:
        note = kb.note_for(d, months[0], lg)
        if note:
            parts.append(f"{_in_month(lang, months[0]).capitalize()}: {note}.")
    return " ".join(parts)


# ── unsupported countries ────────────────────────────────────────────────────
UNSUPPORTED_NAMES: dict[str, tuple[str, str]] = {
    "China": ("Китай", "Қытай"), "Hainan": ("Хайнань", "Хайнань"), "Taiwan": ("Тайвань", "Тайвань"), "Japan": ("Япония", "Жапония"),
    "Tunisia": ("Тунис", "Тунис"), "Morocco": ("Марокко", "Марокко"), "India": ("Индия", "Үндістан"), "Seychelles": ("Сейшелы", "Сейшел"),
    "Mauritius": ("Маврикий", "Маврикий"), "Dominican Republic": ("Доминикана", "Доминикана"), "Cuba": ("Куба", "Куба"),
    "Mexico": ("Мексика", "Мексика"), "USA": ("США", "АҚШ"), "UK": ("Великобритания", "Ұлыбритания"), "Bulgaria": ("Болгария", "Болгария"),
    "Croatia": ("Хорватия", "Хорватия"), "South Korea": ("Южная Корея", "Оңтүстік Корея"), "Philippines": ("Филиппины", "Филиппин"),
    "Malaysia": ("Малайзия", "Малайзия"), "Singapore": ("Сингапур", "Сингапур"), "Uzbekistan": ("Узбекистан", "Өзбекстан"),
    "Kyrgyzstan": ("Кыргызстан", "Қырғызстан"), "Russia": ("Россия", "Ресей"), "Azerbaijan": ("Азербайджан", "Әзірбайжан"),
    "Armenia": ("Армения", "Армения"), "Brazil": ("Бразилия", "Бразилия"), "Portugal": ("Португалия", "Португалия"),
    "Switzerland": ("Швейцария", "Швейцария"), "Poland": ("Польша", "Польша"), "Netherlands": ("Нидерланды", "Нидерланды"),
    "Chile": ("Чили", "Чили"), "Qatar": ("Катар", "Катар"), "Peru": ("Перу", "Перу"), "Australia": ("Австралия", "Аустралия"), "Canada": ("Канада", "Канада"),
}
_ANALOGS: dict[str, tuple[str, ...]] = {
    "China": ("Vietnam", "Thailand"), "Hainan": ("Vietnam", "Thailand"), "Taiwan": ("Vietnam", "Thailand"),
    "Japan": ("Thailand", "Vietnam"), "Tunisia": ("Egypt", "Turkey"), "Morocco": ("Egypt", "Spain"),
    "India": ("Sri Lanka", "Thailand"), "Seychelles": ("Maldives", "Sri Lanka"), "Mauritius": ("Maldives", "Sri Lanka"),
    "Dominican Republic": ("Maldives", "Thailand"), "Cuba": ("Maldives", "Argentina"), "Mexico": ("Argentina", "Maldives"),
    "USA": ("UAE", "Spain"), "UK": ("France", "Germany"), "Bulgaria": ("Turkey", "Georgia", "Greece"),
    "Croatia": ("Montenegro", "Greece", "Italy"), "South Korea": ("Vietnam", "Thailand"), "Philippines": ("Indonesia", "Thailand"),
    "Malaysia": ("Thailand", "Indonesia"), "Singapore": ("Thailand", "UAE"), "Uzbekistan": ("Georgia", "Turkey"),
    "Kyrgyzstan": ("Georgia", "Turkey"), "Russia": ("Georgia", "Turkey"), "Azerbaijan": ("Georgia", "Turkey"),
    "Armenia": ("Georgia", "Turkey"), "Brazil": ("Argentina", "Maldives"), "Portugal": ("Spain", "Italy"),
    "Switzerland": ("Austria", "Germany"), "Poland": ("Czechia", "Germany"), "Netherlands": ("Germany", "France"),
    "Chile": ("Argentina",), "Qatar": ("UAE", "Turkey"), "Peru": ("Argentina",), "Australia": ("Indonesia", "Thailand"), "Canada": ("Austria", "Germany"),
}
_DEFAULT_ANALOGS = ("Turkey", "UAE", "Thailand")


def is_unsafe(name: Optional[str]) -> bool:
    return bool(name) and name in kba.UNSAFE


def is_reference_name(name: Optional[str]) -> bool:
    """A name the consultant can answer about without a catalogue: one of the 64 advisory countries (and their sub-destinations) or a closed one."""
    return bool(name) and (kba.advisory_for(name) is not None or name in kba.UNSAFE)       # type: ignore[arg-type]


def unsupported_label(name: str, lang: str) -> str:
    lg = _lg(lang)
    ru_kk = UNSUPPORTED_NAMES.get(name)
    if not ru_kk and name in kba.UNSAFE:
        ru_kk = kba.UNSAFE[name][:2]
    if not ru_kk:
        adv = kba.advisory_for(name)
        ru_kk = (adv.ru, adv.kk) if adv else None
    if not ru_kk:
        return name
    return name if lg == "en" else ru_kk[1] if lg == "kk" else ru_kk[0]


def analogs_of(name: str) -> list[str]:
    """The catalogue countries closest to a place we only describe (2-3, all in the catalogue)."""
    if name in _ANALOGS:
        pool = _ANALOGS[name]
    elif name in kba.UNSAFE:
        pool = kba.UNSAFE[name][4]
    else:
        adv = kba.advisory_for(name)
        pool = adv.analogs if adv else _DEFAULT_ANALOGS
    return [c for c in pool if c in SUPPORTED_COUNTRIES]


# ── the reference: visa, flight, season, kind of holiday ────────────────────
_FMT_TEXT = {
    "beach": ("пляжный отдых", "a beach holiday", "жағажай демалысы"),
    "excursion": ("экскурсионные поездки", "sightseeing tours", "экскурсиялық сапарлар"),
    "islands": ("острова и курорты", "islands and resorts", "аралдар мен курорттар"),
    "exotic": ("экзотика и необычные впечатления", "exotic experiences", "экзотика және ерекше әсерлер"),
    "city": ("городской отдых и шопинг", "a city break and shopping", "қала демалысы және шопинг"),
    "nature": ("природа и пейзажи", "nature and scenery", "табиғат пен көрініс"),
}
_CHECK_TAIL = ("Правила для граждан РК меняются — менеджер сверит их на дату вашей поездки.",
               "The rules for Kazakhstan citizens change — a manager will check them for the date of your trip.",
               "ҚР азаматтарына арналған ережелер өзгереді — менеджер сапар күніне сәйкес тексереді.")


def advisory_visa(adv: "kba.AdvCountry", lang: str) -> str:
    """The entry regime for citizens of Kazakhstan, one sentence (no invented numbers: a term is shown only when the data holds it)."""
    kind, _, term = adv.visa.partition(":")
    days = int(term) if term.isdigit() else 0
    if kind == "free":
        return _p(lang, f"безвиз для граждан РК" + (f" до {days} дней" if days else " (срок пребывания уточнит менеджер)"),
                  "visa-free for Kazakhstan citizens" + (f" for up to {days} days" if days else " (a manager confirms the permitted stay)"),
                  "ҚР азаматтары үшін визасыз" + (f", {days} күнге дейін" if days else " (болу мерзімін менеджер нақтылайды)"))
    if kind == "free?":
        return _p(lang, "по имеющимся данным безвиз для граждан РК" + (f" до {days} дней" if days else "") + ", срок и условия менеджер подтвердит перед бронью",
                  "visa-free for Kazakhstan citizens by our data" + (f" for up to {days} days" if days else "") + "; a manager confirms the term and conditions before booking",
                  "бізде бар деректер бойынша ҚР азаматтары үшін визасыз" + (f", {days} күнге дейін" if days else "") + "; мерзімі мен шарттарын брондар алдында менеджер растайды")
    if kind == "arrival":
        return _p(lang, "виза по прилёту или электронная виза (e-Visa) — оформляется просто, правила менеджер сверит перед поездкой",
                  "a visa on arrival or an e-Visa — simple to get; a manager checks the rules before the trip",
                  "келген кезде виза немесе электрондық виза (e-Visa) — оңай рәсімделеді, ережені сапар алдында менеджер тексереді")
    if kind == "evisa":
        return _p(lang, "нужна электронная виза (e-Visa / eTA), её оформляют онлайн заранее", "an electronic visa (e-Visa / eTA) is needed, applied for online in advance",
                  "электрондық виза (e-Visa / eTA) қажет, оны алдын ала онлайн рәсімдейді")
    if kind == "visa":
        return _p(lang, "нужна национальная виза — оформляется заранее через консульство или визовый центр, закладывайте 3–4 недели и больше",
                  "a national visa is needed — apply in advance through the consulate or a visa centre and allow 3–4 weeks or more",
                  "ұлттық виза қажет — консулдық немесе визалық орталық арқылы алдын ала рәсімделеді, 3–4 апта немесе одан көп уақыт қалдырыңыз")
    if kind == "schengen":
        return _p(lang, "нужна шенгенская виза: страховка, подтверждение брони и паспорт, действительный не менее 3 месяцев после возвращения",
                  "a Schengen visa is needed: insurance, a booking confirmation and a passport valid at least 3 months after return",
                  "Шенген визасы қажет: сақтандыру, брондау растамасы және қайтқаннан кейін кемінде 3 ай жарамды паспорт")
    return _p(lang, "режим въезда для граждан РК зависит от цели и срока поездки — менеджер уточнит актуальные правила (виза или электронное разрешение)",
              "the entry regime for Kazakhstan citizens depends on the purpose and length of the trip — a manager confirms the current rules (a visa or an electronic permit)",
              "ҚР азаматтары үшін кіру режимі сапардың мақсаты мен мерзіміне байланысты — менеджер өзекті ережені нақтылайды (виза немесе электрондық рұқсат)")


def _hubs(codes: str, lang: str) -> str:
    idx = {"en": 0, "ru": 1, "kk": 2}[_lg(lang)]
    return ", ".join(kba.HUBS[c][idx] for c in codes.split(",") if c in kba.HUBS)


def advisory_flight(adv: "kba.AdvCountry", lang: str) -> str:
    """Flight time from Astana / Almaty: an orientation with the usual hubs."""
    h, route = adv.hours, adv.route
    if route == "D":
        how = _p(lang, "есть прямые рейсы из Астаны и Алматы (по расписанию и сезону)", "there are direct flights from Astana and Almaty (by timetable and season)",
                 "Астана мен Алматыдан тікелей рейстер бар (кесте мен маусымға қарай)")
    elif route == "DA":
        how = _p(lang, "прямые рейсы бывают из Алматы, из Астаны чаще с пересадкой", "direct flights run from Almaty, from Astana usually with a connection",
                 "тікелей рейстер Алматыдан бар, Астанадан жиі ауысумен")
    else:
        hubs = _hubs(route.partition(":")[2], lang)
        how = _p(lang, f"обычно одна пересадка — через {hubs}", f"usually one connection — through {hubs}", f"әдетте бір ауысу — {hubs} арқылы")
    return _p(lang, f"в пути около {h} ч, {how}", f"about {h} h on the way, {how}", f"жолда шамамен {h} сағ, {how}")


def advisory_season(adv: "kba.AdvCountry", months: list[int], lang: str) -> str:
    best = _ranges(list(adv.best), lang)
    out = _p(lang, f"лучшее время — {best}", f"the best time is {best}", f"ең қолайлы кезең — {best}")
    if months:
        ok = months[0] in adv.best
        m = _in_month(lang, months[0])
        out += _p(lang, f"; {m} — {'хороший выбор' if ok else 'не лучший сезон, лучше сверить погоду'}",
                  f"; going {m} is {'a good choice' if ok else 'not the best timing, better check the weather'}",
                  f"; {m} — {'жақсы таңдау' if ok else 'ең жақсы маусым емес, ауа райын тексерген жөн'}")
    return out


def advisory_format(adv: "kba.AdvCountry", lang: str) -> str:
    idx = {"en": 1, "ru": 0, "kk": 2}[_lg(lang)]
    kinds = ", ".join(_FMT_TEXT[f][idx] for f in adv.fmt if f in _FMT_TEXT)
    idx2 = {"en": 0, "ru": 1, "kk": 2}[_lg(lang)]
    places = ", ".join(pl[idx2] for pl in adv.places[:4])
    return _p(lang, f"{kinds}; популярные места — {places}", f"{kinds}; popular places — {places}", f"{kinds}; танымал жерлер — {places}")


def advisory_facts(adv: "kba.AdvCountry", qtype: Optional[str], months: list[int], lang: str, *, short: bool = False) -> list[str]:
    """Reference lines (the asked fact first). `short` keeps one line per fact for a side-by-side list."""
    lines = {
        "visa": (_p(lang, "Виза: ", "Visa: ", "Виза: "), advisory_visa(adv, lang)),
        "flight": (_p(lang, "Перелёт: ", "Flight: ", "Ұшу: "), advisory_flight(adv, lang)),
        "season": (_p(lang, "Сезон: ", "Season: ", "Маусым: "), advisory_season(adv, months, lang)),
        "format": (_p(lang, "Формат: ", "Kind of holiday: ", "Демалыс түрі: "), advisory_format(adv, lang)),
    }
    first = {VISA: "visa", FLIGHT: "flight", SEASON: "season"}.get(qtype or "")
    order = ([first] if first else []) + [k for k in ("visa", "flight", "season", "format") if k != first]
    if qtype == PRICE and not first:
        order = ["format", "flight", "season", "visa"]
    return [lines[k][0] + lines[k][1] + "." for k in order]


def unsafe_answer(name: str, ctx: TravelContext, months: list[int], lang: str, today: date, probe: Optional[Probe]) -> tuple[str, list[str]]:
    """A closed or unsafe direction: tours are not formed, safe analogues from the catalogue instead."""
    label = unsupported_label(name, lang)
    analogs = analogs_of(name)
    ref = _reference_ctx(ctx, months, today)
    bits = []
    for c in analogs:
        price = _price_for(c, ref, probe)
        bits.append(_name(c, lang) + (f" ({_p(lang, 'от', 'from', 'бастап')} ~{_money(price)} ₸)" if price else ""))
    head = _p(lang, f"По направлению «{label}» мы туры не формируем: оно закрыто для туризма или небезопасно, поэтому ни цену, ни наличие не обещаю.",
              f"We do not put together tours to “{label}”: the direction is closed to tourism or unsafe, so I will not promise a price or availability.",
              f"«{label}» бағыты бойынша тур құрастырмаймыз: ол туризмге жабық немесе қауіпті, сондықтан баға мен қолжетімділікке уәде бермеймін.")
    near = _p(lang, "Безопасные варианты из каталога, похожие по формату: ", "Safe alternatives from the catalogue: ", "Каталогтағы қауіпсіз баламалар: ") + "; ".join(bits) + "."
    tail = _p(lang, "Скажите, что вам ближе — расскажу про сезон, визу и цены.", "Tell me which one appeals to you and I will go through the season, the visa and prices.",
              "Қайсысы ұнайтынын айтыңыз — маусымы, визасы мен бағасын айтып беремін.")
    return f"{head}\n{near} {tail}", analogs


def _named_place(adv: "kba.AdvCountry", text: str, lang: str) -> str:
    """The resort / city the guest actually named («Занзибар», «Самарканд», «Cancún») — shown beside the country; empty when the country itself was named."""
    toks = set(re.findall(r"[^\W\d_]+", text.lower()))
    idx = {"en": 0, "ru": 1, "kk": 2}[_lg(lang)]
    for pl in adv.places:
        forms = {w for form in pl for w in re.findall(r"[^\W\d_]+", form.lower())[:1]}
        stem = lambda w: w[:max(5, len(w) - 2)]                     # noqa: E731  (a case ending or a Kazakh suffix)
        if any(t == f or (len(f) >= 5 and t.startswith(stem(f))) for f in forms for t in toks):
            if pl[0].lower() == adv.key.lower() or pl[idx].lower() == adv.ru.lower():
                return ""
            return pl[idx]
    return ""


def unsupported_answer(name: str, qtype: str, ctx: TravelContext, months: list[int], lang: str, today: date,
                       probe: Optional[Probe], text: str = "") -> tuple[str, list[str]]:
    """Honest «there is no online hotel calculation for it» + a real reference (visa, flight, season, format) + the closest catalogue analogues."""
    if name in kba.UNSAFE:
        return unsafe_answer(name, ctx, months, lang, today, probe)
    label = unsupported_label(name, lang)
    analogs = analogs_of(name)
    ref = _reference_ctx(ctx, months, today)
    bits: list[str] = []
    for c in analogs:
        price = _price_for(c, ref, probe)
        bits.append(_name(c, lang) + (f" ({_p(lang, 'от', 'from', 'бастап')} ~{_money(price)} ₸)" if price else ""))
    total = len(SUPPORTED_COUNTRIES)
    adv = kba.advisory_for(name)
    place = _named_place(adv, text, lang) if adv and text else ""
    if place and place.lower() != label.lower():
        label = f"{place} ({label})"
    head = _p(
        lang,
        f"Направления «{label}» пока нет в нашем онлайн-каталоге — сейчас в нём {total} направлений, автоматического расчёта отелей по нему нет, поэтому честно не буду обещать цену или наличие."
        + (" Зато по сути могу подсказать:" if adv else ""),
        f"“{label}” is not in our online catalogue yet — it currently has {total} destinations and no automatic hotel calculation, so I will not promise a price or availability."
        + (" What I can tell you in substance:" if adv else ""),
        f"«{label}» әзірге онлайн-каталогымызда жоқ — қазір онда {total} бағыт бар, қонақүйді автоматты есептеу жоқ, сондықтан баға мен қолжетімділікке уәде бермеймін."
        + (" Бірақ мәні бойынша мынаны айта аламын:" if adv else ""))
    facts = advisory_facts(adv, qtype, months, lang) if adv else []
    if not adv and qtype == VISA:
        facts = [_p(lang, f"Визовые правила по направлению «{label}» уточнит менеджер.", f"A manager will confirm the visa rules for {label}.",
                    f"«{label}» бойынша виза ережесін менеджер нақтылайды.")]
    near = _p(lang, "Ближайшие аналоги из каталога, которые можно посчитать сразу: ", "The closest alternatives in the catalogue that I can price right away: ",
              "Бірден есептей алатын каталогтағы ең жақын баламалар: ") + "; ".join(bits) + "."
    manager = _p(lang, "Если нужен именно этот вариант — оставьте заявку, и менеджер агентства посчитает его индивидуально, а сроки и условия въезда сверит перед бронью.",
                 "If you want exactly that one, leave a request and an agency manager will quote it individually and check the entry rules before booking.",
                 "Дәл осы бағыт керек болса — өтінім қалдырыңыз, агенттік менеджері оны жеке есептеп, кіру ережесін брондар алдында тексереді.")
    return "\n".join([head, *facts, f"{near} {manager}"]), analogs


# ── per-type answers for supported destinations ──────────────────────────────
def availability_answer(country: str, city: Optional[str], ctx: TravelContext, months: list[int], lang: str, today: date,
                        catalog: Sequence[Hotel], probe: Optional[Probe]) -> str:
    hotels = _hotels_of(catalog, country, city)
    name = _name(country, lang)
    where = _resort_label(city, lang) if city and any(city.lower() in h.resort.lower() for h in hotels) else ""
    label = f"{where} ({name})" if where else name
    ref = _reference_ctx(ctx, months, today)
    price = _price_phrase(lang, _price_for(country, ref, probe, city), ref, ctx)
    visa = visa_short(country, lang) if country not in REGION_COUNTRIES else ""
    if not hotels:
        return _p(lang, f"{label} в онлайн-каталоге пока без отелей — менеджер подберёт вариант вручную.",
                  f"{label} has no hotels in the online catalogue yet — a manager can pick one by hand.",
                  f"{label} бойынша онлайн-каталогта әзірге қонақүй жоқ — менеджер қолмен таңдайды.")
    resorts = "" if where else _resorts(hotels, lang)
    tail_ru, tail_en = (f": {resorts}" if resorts else ""), (f": {resorts}" if resorts else "")
    head = _p(lang, f"Да, {label} есть! В каталоге {_hotels_label(lang, len(hotels))}{tail_ru}.",
              f"Yes, {label} is in the catalogue! {_hotels_label(lang, len(hotels)).capitalize()}{tail_en}.",
              f"Иә, {label} бар! Каталогта {_hotels_label(lang, len(hotels))}{tail_en}.")
    parts = [head]
    if price:
        parts.append(price[0].upper() + price[1:] + ".")
    if visa:
        parts.append(_p(lang, f"Виза: {visa}.", f"Visa: {visa}.", f"Виза: {visa}."))
    return " ".join(parts)


def cheapest_answer(country: Optional[str], ctx: TravelContext, months: list[int], lang: str, today: date, probe: Optional[Probe]) -> Optional[str]:
    """«Which country is the cheapest (in Europe)?»: the three cheapest destinations of the pool by a reference package price."""
    pool = country_set(country) if country else tuple(SUPPORTED_COUNTRIES)
    ref = _reference_ctx(ctx, months, today)
    priced = sorted(((p, c) for c in pool if (p := _price_for(c, ref, probe)) is not None))
    if not priced:
        return None
    top = priced[:3]
    party = _party_phrase(lang, ref.adults or 2, ref.children)
    nights = msg.nights_label(_lg(lang), ref.nights or 7)
    where = _p(lang, " в Европе" if country in REGION_COUNTRIES else "", " in Europe" if country in REGION_COUNTRIES else "",
               " Еуропада" if country in REGION_COUNTRIES else "")
    items = "; ".join(f"{_name(c, lang)} — ~{_money(p)} ₸" for p, c in top)
    return _p(
        lang,
        f"Самые доступные направления{where} по каталогу ({party}, {nights}, с перелётом {_origin_from(ctx, lang)}): {items}. "
        f"Это индикативный расчёт — точную цену менеджер подтвердит после выбора отеля и дат.",
        f"The most affordable destinations{where} in the catalogue ({party}, {nights}, flights {_origin_from(ctx, lang)} included): {items}. "
        f"These are indicative prices — a manager confirms the exact price once the hotel and dates are chosen.",
        f"Каталог бойынша{where} ең қолжетімді бағыттар ({party}, {nights}, ұшақ билетімен {_origin_from(ctx, lang)}): {items}. "
        f"Бұл бағдарлық баға — нақты бағаны қонақүй мен күн таңдалғаннан кейін менеджер растайды.")


def price_answer(country: str, city: Optional[str], ctx: TravelContext, months: list[int], lang: str, today: date,
                 probe: Optional[Probe]) -> str:
    name = _name(country, lang) + (f" ({_resort_label(city, lang)})" if city else "")
    ref = _reference_ctx(ctx, months, today)
    price = _price_phrase(lang, _price_for(country, ref, probe, city), ref, ctx)
    if not price:
        return _p(lang, f"{name}: точную цену посчитаю, как только узнаю даты и состав группы.",
                  f"{name}: I will give an exact price once I know the dates and the party.",
                  f"{name}: күндер мен топ құрамын білісімен нақты бағаны есептеймін.")
    month_note = ""
    if months and ctx.check_in is None:
        month_note = " " + _p(lang, f"(расчёт на {_in_month(lang, months[0])})", f"(priced for {_in_month(lang, months[0])})",
                               f"({_in_month(lang, months[0])} есептелген)")
    return f"{name}: {price}.{month_note}"


def comparison_answer(countries: list[str], ctx: TravelContext, months: list[int], lang: str, today: date, catalog: Sequence[Hotel],
                      probe: Optional[Probe], unsupported: Sequence[str] = (), cities: Optional[dict[str, str]] = None, neutral: bool = False) -> str:
    """Side by side: the format of the holiday, visa, the best season (and the guest's month), the indicative price. Never picks for the guest."""
    lg = _lg(lang)
    ref = _reference_ctx(ctx, months, today)
    lines: list[str] = []
    prices: dict[str, int] = {}
    cities = cities or {}
    for c in countries[:3]:
        city = cities.get(c)
        d = _dest_for(c, city)
        price = _price_for(c, ref, probe, d.city_name if d and city else None)
        if price:
            prices[c] = price
        bits: list[str] = []
        hotels = _hotels_of(catalog, c, city) if neutral else []
        if hotels:                                              # a neutral information request: what the catalogue holds for this country
            res = _resorts(hotels, lang)
            bits.append(_p(lang, f"в онлайн-каталоге есть, {_hotels_label(lang, len(hotels))}" + (f" ({res})" if res else ""),
                           f"in the online catalogue: {_hotels_label(lang, len(hotels))}" + (f" ({res})" if res else ""),
                           f"онлайн-каталогта бар, {_hotels_label(lang, len(hotels))}" + (f" ({res})" if res else "")))
        if d:
            bits.append(_p(lang, "формат: ", "format: ", "түрі: ") + kb.dest_pitch(d, lg))
        bits.append(_p(lang, "виза: ", "visa: ", "виза: ") + visa_short(c, lang))
        if d:
            best = [i + 1 for i, v in enumerate(d.beach) if v >= 3] or [i + 1 for i, v in enumerate(d.beach) if v == max(d.beach)]
            bits.append(_p(lang, f"лучший сезон — {_ranges(best, lang)}", f"best season is {_ranges(best, lang)}", f"ең қолайлы маусым — {_ranges(best, lang)}"))
            if months:
                note = kb.note_for(d, months[0], lg)
                if note:
                    bits.append(f"{_in_month(lang, months[0])}: {note}")
        if price:
            bits.append(_p(lang, f"от ~{_money(price)} ₸ {_party_phrase(lang, ref.adults or 2, ref.children)}",
                           f"from ~{_money(price)} ₸ {_party_phrase(lang, ref.adults or 2, ref.children)}",
                           f"~{_money(price)} ₸ бастап, {_party_phrase(lang, ref.adults or 2, ref.children)}"))
        fl = _flight(c, ctx, today, catalog, None) if not d else None
        if fl is not None:
            bits.append(_p(lang, f"лёта около {_duration_text(lang, fl.duration)}" + ("" if fl.stops else ", прямой"),
                           f"about {_duration_text(lang, fl.duration)} in the air" + ("" if fl.stops else ", direct"),
                           f"ұшу шамамен {_duration_text(lang, fl.duration)}" + ("" if fl.stops else ", тікелей")))
        label = _name(c, lang) + (f" ({_resort_label(d.city_name, lang)})" if d and city and d.city_name else "")
        lines.append(f"• {label}: " + "; ".join(bits) + ".")
    for u in unsupported[:3]:
        alts = [_name(a, lang) for a in analogs_of(u)]
        adv = kba.advisory_for(u)
        if u in kba.UNSAFE:
            lines.append(_p(lang, f"• {unsupported_label(u, lang)}: туры по этому направлению не формируем (закрыто или небезопасно) — безопасные варианты: {', '.join(alts)}.",
                            f"• {unsupported_label(u, lang)}: we do not form tours there (closed or unsafe) — safe alternatives: {', '.join(alts)}.",
                            f"• {unsupported_label(u, lang)}: бұл бағытқа тур құрастырмаймыз (жабық немесе қауіпті) — қауіпсіз баламалар: {', '.join(alts)}."))
            continue
        if adv:
            facts = "; ".join([_p(lang, "виза: ", "visa: ", "виза: ") + advisory_visa(adv, lang), _p(lang, "перелёт: ", "flight: ", "ұшу: ") + advisory_flight(adv, lang),
                               advisory_season(adv, months, lang)])
            lines.append(_p(lang, f"• {unsupported_label(u, lang)}: онлайн-расчёта отелей пока нет — справка: {facts}. Ближайшие аналоги: {', '.join(alts)}; менеджер может посчитать отдельно.",
                            f"• {unsupported_label(u, lang)}: no online hotel calculation yet — reference: {facts}. Closest alternatives: {', '.join(alts)}; a manager can quote it separately.",
                            f"• {unsupported_label(u, lang)}: қонақүйді онлайн есептеу әзірге жоқ — анықтама: {facts}. Ең жақын баламалар: {', '.join(alts)}; менеджер бөлек есептей алады."))
            continue
        lines.append(_p(lang, f"• {unsupported_label(u, lang)}: нет в онлайн-каталоге — ближайшие аналоги: {', '.join(alts)}; менеджер может посчитать отдельно.",
                        f"• {unsupported_label(u, lang)}: not in the online catalogue — closest alternatives: {', '.join(alts)}; a manager can quote it separately.",
                        f"• {unsupported_label(u, lang)}: онлайн-каталогта жоқ — ең жақын баламалар: {', '.join(alts)}; менеджер бөлек есептей алады."))
    head = (_p(lang, "Сравню по каталогу и ориентировочным ценам:", "Here is a quick comparison from the catalogue and indicative prices:",
               "Каталог пен бағдарлық бағалар бойынша салыстырамын:") if not neutral else
            _p(lang, "Коротко по каждому направлению:", "A short reference on each destination:", "Әр бағыт бойынша қысқаша:"))
    verdict = ""
    if len(prices) >= 2:
        cheap = min(prices, key=prices.get)
        other = max(prices, key=prices.get)
        diff = prices[other] - prices[cheap]
        if diff >= 20_000:
            verdict = _p(lang, f"По цене {_name(cheap, lang)} выгоднее примерно на {_money(diff)} ₸; выбор зависит от сезона, формата отдыха и перелёта.",
                         f"{_name(cheap, lang)} is cheaper by about {_money(diff)} ₸; the choice depends on the season, the kind of holiday and the flight.",
                         f"Баға жағынан {_name(cheap, lang)} шамамен {_money(diff)} ₸ тиімді; таңдау маусымға, демалыс түріне және ұшуға байланысты.")
    return "\n".join([head, *lines] + ([verdict] if verdict else []))


FOCUS_TYPES = (VISA, FLIGHT, PRICE, SEASON)


def focus_answer(qtype: str, countries: Sequence[str], ctx: TravelContext, months: list[int], lang: str, today: date, catalog: Sequence[Hotel],
                 probe: Optional[Probe]) -> Optional[str]:
    """A follow-up question right after a recommendation («а виза нужна?», «сколько лёта?»): answered ONLY for the countries just suggested,
    never as a reference over the whole catalogue."""
    if qtype not in FOCUS_TYPES or not countries:
        return None
    lines: list[str] = []
    for c in countries[:3]:
        if qtype == VISA:
            lines.append(f"• {_name(c, lang)}: {visa_short(c, lang)}.")
        elif qtype == FLIGHT:
            text = flight_answer(c, ctx, lang, today, catalog, None)
            if text:
                lines.append(f"• {text}")
        elif qtype == SEASON:
            text = season_answer(c, None, months, lang)
            if text:
                lines.append(f"• {text}")
        else:
            lines.append(f"• {price_answer(c, None, ctx, months, lang, today, probe)}")
    if not lines:
        return None
    heads = {
        VISA: ("По вариантам, которые я предложил, визовые правила для граждан РК такие:", "For the options I suggested, the visa rules for Kazakhstan citizens are:",
               "Мен ұсынған бағыттар бойынша ҚР азаматтарына виза ережесі:"),
        FLIGHT: ("По предложенным вариантам время в пути такое:", "For the options I suggested, the flights look like this:", "Ұсынылған бағыттар бойынша жолда болатын уақыт:"),
        SEASON: ("По предложенным вариантам сезон такой:", "For the options I suggested, the season looks like this:", "Ұсынылған бағыттар бойынша маусым:"),
        PRICE: ("По предложенным вариантам ориентиры по цене такие:", "For the options I suggested, indicative prices are:", "Ұсынылған бағыттар бойынша бағдарлық баға:"),
    }
    return "\n".join([_p(lang, *heads[qtype]), *lines])


# ── entry point ──────────────────────────────────────────────────────────────
def answer(
    qtype: str, *, country: Optional[str], city: Optional[str], unsupported: Optional[str], countries: list[str],
    ctx: TravelContext, months: list[int], lang: str, today: date, catalog: Sequence[Hotel], probe: Optional[Probe],
    text: str = "", unsupported_names: Sequence[str] = (), allow_general: bool = True, cities: Optional[dict[str, str]] = None,
    focus: Sequence[str] = (),
) -> Optional[tuple[str, list[str]]]:
    """Paragraph 1 of the reply and the analogue countries it suggested (non-empty only for an unsupported destination).

    None when there is no destination to talk about (the generic recommendation flow takes over)."""
    if qtype in GENERAL_TYPES:
        general = service_info.answer(qtype, text, lang, catalog, question=True)
        return (general, []) if general else None
    if qtype == COMPARISON and len(countries) + len(unsupported_names) >= 2:
        padded = f" {text} "
        neutral = not (_has(padded, _COMPARE_MARKS) or _COMPARE_RE.search(text) or _has(padded, _OR_WORDS[:6]) or (" мен " in padded and "?" in text))
        return comparison_answer(countries, ctx, months, lang, today, catalog, probe, unsupported_names, cities, neutral=neutral), []
    if country is None and not unsupported and focus and qtype in FOCUS_TYPES and not (qtype == PRICE and _has(text, _CHEAPEST_MARKS)):
        focused = focus_answer(qtype, focus, ctx, months, lang, today, catalog, probe)
        if focused:
            return focused, []
    if country is None and unsupported:
        return unsupported_answer(unsupported, qtype, ctx, months, lang, today, probe, text)
    if qtype == PRICE and _has(text, _CHEAPEST_MARKS) and (country is None or country in REGION_COUNTRIES):
        cheap = cheapest_answer(country, ctx, months, lang, today, probe)
        return (cheap, []) if cheap else None
    if country is None:
        if qtype in (VISA, FLIGHT, PRICE, SEASON) and allow_general:
            general = service_info.general_question_answer(qtype, lang, catalog, text)
            return (general, []) if general else None
        return None
    if qtype == VISA:
        return visa_answer(country, lang, text), []
    if qtype == FLIGHT:
        text = flight_answer(country, ctx, lang, today, catalog, city)
        return (text, []) if text else None
    if qtype == SEASON:
        text = season_answer(country, city, months, lang)
        return (text, []) if text else None
    if qtype == PRICE:
        return price_answer(country, city, ctx, months, lang, today, probe), []
    return availability_answer(country, city, ctx, months, lang, today, catalog, probe), []
