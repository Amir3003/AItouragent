"""Typo repair for the rule layer: «пааспорта», «Груию», «октяябре», «addults», «балаларыз», «tetsing».

Guests type on a phone, so slot-bearing and topic words arrive with a dropped / doubled / swapped letter. The rule parsers match
exact forms and stems, so ONE conservative repair step runs before all of them (parser, advisor signals, question classifier):

  * only an alphabetic token of >= 5 letters that is NOT a known word is touched;
  * it is replaced only when exactly ONE known word is one typo away (a dropped / doubled letter or an adjacent swap) and
    starts with the same letter, so a real word can never be dragged to a different slot value;
  * the vocabulary is closed: months, countries / cities / airports (geo), numerals, unit words (ночей / недели / взрослых / детей),
    party words and the topic words of the service answers (багаж, виза, страховка, паспорт, пересадка, рассрочка …) in RU / KK / EN.

The original message is never changed in the stored history; only the text handed to the parsers.
"""

from __future__ import annotations

import re
from functools import lru_cache

_WORD = re.compile(r"[^\W\d_]+", re.U)

_RU_MONTH_STEMS = ("январ", "феврал", "март", "апрел", "июн", "июл", "август", "сентябр", "октябр", "ноябр", "декабр")
_RU_MONTH_ENDS = ("а", "я", "е", "ь", "у", "ом", "ю", "ем", "ей")      # the bare stem («апрел») is no word: it would make «апрле» ambiguous
_KK_MONTHS = ("қаңтар", "ақпан", "наурыз", "сәуір", "мамыр", "маусым", "шілде", "тамыз", "қыркүйек", "қазан", "қараша", "желтоқсан")
_KK_ENDS = ("", "да", "де", "ға", "ге", "та", "те", "дан", "ден", "нан", "нен", "ның", "ның", "ын", "ін", "ында", "інде", "ға дейін")
_EN_MONTHS = ("january", "february", "march", "april", "june", "july", "august", "september", "october", "november", "december")

_WORDS = """
ночей ночи ночь ночами ночью суток сутки неделя недели неделю недель недельку неделька неделе недельки дней дня день
взрослых взрослый взрослые взрослого взрослыми взрослому человек человека людей чел
ребенок ребёнок ребенка ребёнка ребенку ребёнку ребенком ребёнком детей дети детьми детям детей сын сына сыном дочь дочка дочкой дочку дочери
вдвоем вдвоём втроем втроём вчетвером двоих троих четверых двое трое четверо пятеро шестеро
жена жену женой мужем муж мужа подруга подругой другом мамой папой сестрой братом
итого всего теперь сейчас осталось плюс
один одна одну два две три четыре пять шесть семь восемь девять десять
багаж багажа багаже багажом чемодан чемодана чемоданы чемоданом кладь клади ручная ручной ручную
виза визы визу визой визе визовый безвиз безвизовый
страховка страховку страховки страховкой страхование страхования медстраховка медстраховку трансфер трансфера
паспорт паспорта паспортом паспортов загранпаспорт загранпаспорта загран
питание питания питанием питанию кормят всё включено
пересадка пересадки пересадку пересадкой прямой прямые рейс рейсы рейса перелёт перелет лететь летит самолёт самолет
рассрочка рассрочку рассрочки рассрочкой скидки скидка скидку акции акция горящие горящий
бета сайт сайта сервис сервиса работает работают устроено
цены цена цену цен точные точная точный окончательная окончательные стоимость стоит дорого дешево дорогой
сезон сезона сезоне
выборы выборов голосовать голосовать политика политики погода погоду погоде погоды анекдот анекдоты шутить шутка
turkey egypt thailand vietnam georgia spain italy france greece cyprus montenegro germany austria hungary czechia argentina maldives indonesia
adults adult children child kids kid nights night weeks week days people persons couple alone solo
baggage luggage suitcase visa insurance passport validity layover direct flight flights transfer meals meal included
installment installments instalment discounts discount expensive testing beta exact final price prices season weather joke jokes
election politics hello again total together without
москве москва москвы питере питер питера питере лондоне лондон погодой привет привета добрый вечер здравствуйте здравствуй деньгам деньги денег inclusive
қандай қанша сколько тестовый тестовая тестовое рабочий рабочая реальные реальный реальная примерные примерный примерная реальные точные лететь
мәскеуде мәскеу мәскеуге ауа райы сайлау сайлауға ойлайсың ойлайсыз визамен визасыз визасы мезгілде мезгіл мезгілі барлығы барлығы төртеу жастағы жасында жаста қонақүй нұсқа
москва москвы москву москвой питер питере санкт
coming going cheaper cheapest cheap expensive between million millions thousand thousands
грузия грузию грузии грузией грузияға
қосылған қосылады сәлеметсіз сәлемет сәлем сәлемдесу
бағасы бағасын бағалар тұрады тамағы тамақ food feed
сравните сравни сравнить сравнение выбрать подскажите помогите разница между лучше
салыстырып салыстыр салыстыру айырмашылығы қайсысы жақсы тиімді таңдаған немесе
compare comparison better choose difference recommend versus which
долларов доллара доллар долларах баксов баксы доллары тенге миллион миллиона миллионов тысяч тысячи тысяча
dollars dollar million thousand tenge
доллар доллармен миллион тысяч теңге
входит входят включено включена включен кормят кормит
балалар баламен баласы бала балаларсыз бармайды бармады барамыз барамын барайық барсақ
екеуміз үшеуміз төртеуміз бесеуміз жалғыз жалғызбын ересек ересектер
бір екі үш төрт бес алты жеті сегіз тоғыз он
түн түнге түнді апта аптаға аптада тәулік
жұбайыммен
виза керек қажет багаж салмағы қол жүгі сақтандыру тамақтану ауыстырып отыру тікелей қанша сағат ұшады бөліп төлеу жеңілдік жеңілдіктер
баға бағалар нақты арзан қымбат мезгіл сынақ нұсқа паспорт мерзімі қалай жұмыс істейді
""".split()


_AMBIGUOUS = {"дубаем"}


@lru_cache(maxsize=1)
def _vocab() -> dict[tuple[str, int], tuple[str, ...]]:
    words: set[str] = set(_WORDS)
    for stem in _RU_MONTH_STEMS:
        words.update(stem + e for e in _RU_MONTH_ENDS)
    for stem in _KK_MONTHS:
        words.update(stem + e for e in _KK_ENDS if " " not in e)
    words.update(_EN_MONTHS)
    words.update({"май", "мая", "мае", "маю", "may", "март", "август"})
    try:                                                              # every known geography form (countries, cities, airports, departure cities)
        import geo
        for table in (getattr(geo, "_DEST_EXACT", {}), getattr(geo, "_DEPARTURE_EXACT", {}), getattr(geo, "_UNSUPPORTED", {}), getattr(geo, "_OTHER_DEPARTURES", {})):
            for key in table:
                words.update(_WORD.findall(str(key).lower()))
    except Exception:                                                 # geography is optional for the repair
        pass
    words -= _AMBIGUOUS                                               # «дуаем» is as much «думаем» as «дубаем»: such a form is never a repair target
    index: dict[tuple[str, int], list[str]] = {}
    for w in words:
        if len(w) >= 3:
            index.setdefault((w[0], len(w)), []).append(w)
    return {k: tuple(v) for k, v in index.items()}


@lru_cache(maxsize=1)
def _known() -> frozenset[str]:
    return frozenset(w for ws in _vocab().values() for w in ws)


def _typo_of(tok: str, word: str) -> bool:
    """True when `tok` is `word` with ONE letter dropped, doubled or two neighbours swapped.

    Substitutions are deliberately NOT repaired: «думаем» is one substitution away from «дубаем» (Dubai), a real word must never become a slot value.
    """
    lt, lw = len(tok), len(word)
    if tok == word:
        return False
    if lt == lw:                                                      # adjacent swap
        diff = [i for i in range(lt) if tok[i] != word[i]]
        return len(diff) == 2 and diff[1] == diff[0] + 1 and tok[diff[0]] == word[diff[1]] and tok[diff[1]] == word[diff[0]]
    if lt == lw - 1:                                                  # a letter dropped
        i = 0
        while i < lt and tok[i] == word[i]:
            i += 1
        return tok[i:] == word[i + 1:]
    if lt == lw + 1:                                                  # a letter doubled («октяябре», «addults»)
        for i in range(1, lt):
            if tok[i] == tok[i - 1] and tok[:i] + tok[i + 1:] == word:
                return True
    return False


@lru_cache(maxsize=1)
def _stems() -> dict[str, tuple[str, ...]]:
    """Geography stems («мальдив», «вьетнам», «египет»): the Kazakh / Russian case endings hang on them, so a typo is repaired in the stem only."""
    out: dict[str, set[str]] = {}
    try:
        import geo
        for table in (getattr(geo, "_STEMS", {}), getattr(geo, "_UNSUPPORTED_STEMS", {})):
            for stem in table:
                if len(stem) >= 5 and stem.isalpha():
                    out.setdefault(stem[0], set()).add(stem)
    except Exception:
        pass
    return {k: tuple(v) for k, v in out.items()}


_CASE_ENDS = ("", "а", "я", "у", "ю", "е", "ы", "и", "ей", "ой", "ом", "ию", "ия", "ии", "ие",
              "яға", "яда", "ядан", "яның", "яны", "ямен", "ияға", "ияда", "иядан", "ияны", "иямен", "иядағы", "ияның", "ия", "ию", "ией", "иям", "ға", "ге", "қа", "ке", "да", "де", "та", "те", "дан", "ден", "тан", "тен", "мен", "бен", "пен", "ның", "нің", "ды", "ді", "ны", "ні")


def fix_token(tok: str) -> str:
    """The known word one typo away from `tok` (unique), or `tok` itself."""
    low = tok.lower()
    if len(low) < 5 or low in _known():
        return tok
    index = _vocab()
    found: set[str] = set()
    for n in (len(low) - 1, len(low), len(low) + 1):
        for cand in index.get((low[0], n), ()):
            if _typo_of(low, cand):
                found.add(cand)
    if len(found) == 1:
        return next(iter(found))
    if found or len(low) < 6:
        return tok
    stems = _stems().get(low[0], ())
    if any(low.startswith(s) for s in stems):                    # a well-formed case form of a known place
        return tok
    fixed: set[str] = set()
    for stem in stems:
        for end in _CASE_ENDS:
            if _typo_of(low, stem + end):                          # the typo may sit across the stem / ending border («мысығра» ← «мысырға»)
                fixed.add(stem + end)
    return next(iter(fixed)) if len(fixed) == 1 else tok


def fix_typos(text: str) -> str:
    """Repair typos of known words, keep everything else byte for byte."""
    if not text:
        return text
    return _WORD.sub(lambda m: fix_token(m.group(0)), text)
