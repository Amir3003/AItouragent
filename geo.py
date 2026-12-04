"""Geography resolver: whole-word / whole-phrase matching only (no substring hits).

Free text is tokenized once; aliases are looked up as exact tokens or phrases
(max 3 tokens). Russian/Kazakh inflections are covered by exact forms plus a
small list of long stems (>= 5 letters) matched as token prefixes, so "Китай"
can never become Thailand and "side"/"male"/"cit" can never match inside words.
"""

from __future__ import annotations

import re
from typing import Iterable, Optional

_TOKEN_RE = re.compile(r"[^\W\d_]+|\d+")
MAX_TEXT = 1000


def tokenize(text: str) -> list[str]:
    return _TOKEN_RE.findall(text[:MAX_TEXT].lower())


def _norm(alias: str) -> str:
    return " ".join(tokenize(alias))


# country -> {"names": [aliases], "cities": {City: [aliases]}}
_SUPPORTED: dict[str, dict] = {
    "Turkey": {
        "names": ["turkey", "turkiye", "турция", "турции", "турцию", "турцией", "түркия", "түркияға"],
        "cities": {
            "Antalya": ["antalya", "анталья", "анталье", "анталью", "анталии", "анталию", "антальи", "антальей", "анталия"],
            "Belek": ["belek", "белек", "белеке", "белека", "белеком"],
            "Kemer": ["kemer", "кемер", "кемере", "кемера", "кемером"],
            "Bodrum": ["bodrum", "бодрум", "бодруме", "бодрума", "бодрумом"],
            "Marmaris": ["marmaris", "мармарис", "мармарисе", "мармариса"],
            "Alanya": ["alanya", "аланья", "аланье", "аланью", "алании", "аланию"],
            "Istanbul": ["istanbul", "стамбул", "стамбуле", "стамбула", "стамбулом"],
        },
    },
    "UAE": {
        "names": ["uae", "emirates", "united arab emirates", "оаэ", "эмираты", "эмиратах", "эмиратов", "эмиратам",
                  "баә", "баәге", "баәде", "баәдан", "бәә"],
        "cities": {
            "Dubai": ["dubai", "дубай", "дубае", "дубая", "дубаи", "дубаем", "дубаях", "дубайский"],
            "Abu Dhabi": ["abu dhabi", "абу даби"],
            "Sharjah": ["sharjah", "шарджа", "шардже", "шарджи", "шарджу"],
            "Ras Al Khaimah": ["ras al khaimah", "рас эль хайм", "рас аль хайм"],
        },
    },
    "Thailand": {
        "names": ["thailand", "thai", "таиланд", "таиланде", "таиланда", "таиланду", "таиландом", "тайский",
                  "тайланд", "тайланде", "тайланда", "тайланду", "тайландом", "тайская"],
        "cities": {
            "Phuket": ["phuket", "пхукет", "пхукете", "пхукета", "пхукетом", "пхукетский"],
            "Pattaya": ["pattaya", "паттайя", "паттайе", "паттайю", "паттайи"],
            "Samui": ["samui", "самуи", "самуй"],
            "Bangkok": ["bangkok", "бангкок", "бангкоке", "бангкока", "бангкокқа", "бангкокта", "бангкоктан"],
            "Krabi": ["krabi", "краби"],
        },
    },
    "Maldives": {
        "names": ["maldives", "maldive", "мальдивы", "мальдивах", "мальдивам", "мальдив", "мальдивами",
                  "мальдивский", "мальдивские"],
        "cities": {},
    },
    "Egypt": {
        "names": ["egypt", "египет", "египте", "египта", "египтом", "египетский", "египетские"],
        "cities": {
            "Sharm El Sheikh": ["sharm", "sharm el sheikh", "шарм", "шарм эль шейх", "шарме", "шарма"],
            "Hurghada": ["hurghada", "хургада", "хургаде", "хургаду", "хургады", "хургадой"],
        },
    },
    "Vietnam": {
        "names": ["vietnam", "вьетнам", "вьетнаме", "вьетнама", "вьетнамом", "вьетнамский"],
        "cities": {
            "Da Nang": ["da nang", "danang", "дананг", "дананге", "дананга"],
            "Phu Quoc": ["phu quoc", "фукуок", "фукуоке", "фукуока"],
            "Nha Trang": ["nha trang", "нячанг", "нячанге", "нячанга"],
        },
    },
    "Georgia": {
        "names": ["georgia", "грузия", "грузии", "грузию", "грузией", "грузинский"],
        "cities": {
            "Batumi": ["batumi", "батуми"],
            "Tbilisi": ["tbilisi", "тбилиси"],
            "Kobuleti": ["kobuleti", "кобулети"],
        },
    },
    "Sri Lanka": {
        "names": ["sri lanka", "шри ланка", "шри ланке", "шри ланку", "шри ланки", "шри ланкой", "шриланка", "шриланке",
                  "шри ланкаға", "шри ланкада", "шри ланкадан", "шри ланкамен"],
        "cities": {
            "Colombo": ["colombo", "коломбо"],
            "Bentota": ["bentota", "бентота", "бентоте"],
            "Galle": ["galle", "галле"],
        },
    },
    "Indonesia": {
        "names": ["indonesia", "индонезия", "индонезии", "индонезию", "индонезией", "индонезийский"],
        "cities": {
            "Bali": ["bali", "бали", "балийский", "балиге", "балиде", "балиден"],
            "Denpasar": ["denpasar", "денпасар"],
            "Ubud": ["ubud", "убуд", "убуде"],
        },
    },
    "Spain": {
        "names": ["spain", "испания", "испании", "испанию", "испанией", "испанский"],
        "cities": {
            "Barcelona": ["barcelona", "барселона", "барселоне", "барселону", "барселоны"],
            "Mallorca": ["mallorca", "majorca", "майорка", "майорке", "мальорка", "мальорке"],
            "Madrid": ["madrid", "мадрид", "мадриде", "мадрида"],
        },
    },
}

# Long Cyrillic stems (>= 5 letters) matched as token prefixes: stem -> (country, city)
_STEMS: dict[str, tuple[str, Optional[str]]] = {
    "турци": ("Turkey", None), "турецк": ("Turkey", None), "анталь": ("Turkey", "Antalya"), "антали": ("Turkey", "Antalya"), "анталии": ("Turkey", "Antalya"),
    "белек": ("Turkey", "Belek"), "бодрум": ("Turkey", "Bodrum"), "мармарис": ("Turkey", "Marmaris"),
    "дубай": ("UAE", "Dubai"), "эмират": ("UAE", None), "таиланд": ("Thailand", None), "тайланд": ("Thailand", None),
    "пхукет": ("Thailand", "Phuket"), "паттай": ("Thailand", "Pattaya"), "мальдив": ("Maldives", None),
    "египет": ("Egypt", None), "египт": ("Egypt", None), "хургад": ("Egypt", "Hurghada"),
    "вьетнам": ("Vietnam", None), "дананг": ("Vietnam", "Da Nang"), "нячанг": ("Vietnam", "Nha Trang"),
    "грузи": ("Georgia", None), "батуми": ("Georgia", "Batumi"), "тбилис": ("Georgia", "Tbilisi"),
    "шриланк": ("Sri Lanka", None), "индонез": ("Indonesia", None), "испани": ("Spain", None),
    "барселон": ("Spain", "Barcelona"), "майорк": ("Spain", "Mallorca"),
    # Kazakh forms
    "түрки": ("Turkey", None), "мысыр": ("Egypt", None), "фукуок": ("Vietnam", "Phu Quoc"),
}

# Popular destinations we do NOT sell: alias -> canonical English name
_UNSUPPORTED: dict[str, str] = {}
_UNSUPPORTED_STEMS: dict[str, str] = {}
for _canon, _aliases, _stems in [
    ("China", ["china", "китай", "китае"], ["китай", "китае"]),
    ("Hainan", ["hainan", "хайнань", "хайнане", "санья", "sanya"], ["хайнан", "санья"]),
    ("Taiwan", ["taiwan", "тайвань", "тайване"], ["тайван"]),
    ("Japan", ["japan", "япония", "японии"], ["япони"]),
    ("France", ["france", "paris", "франция", "франции", "париж", "париже"], ["франци", "париж"]),
    ("Italy", ["italy", "rome", "италия", "италии", "рим", "риме"], ["итали"]),
    ("Greece", ["greece", "греция", "греции"], ["греци"]),
    ("Cyprus", ["cyprus", "кипр", "кипре"], ["кипр"]),
    ("Montenegro", ["montenegro", "черногория", "черногории"], ["черногори"]),
    ("Tunisia", ["tunisia", "тунис", "тунисе"], []),
    ("Morocco", ["morocco", "марокко"], []),
    ("India", ["india", "goa", "индия", "индии", "гоа"], ["индия", "индии"]),
    ("Seychelles", ["seychelles", "сейшелы", "сейшелах"], ["сейшел"]),
    ("Mauritius", ["mauritius", "маврикий", "маврикии"], ["маврик"]),
    ("Dominican Republic", ["dominican republic", "доминикана", "доминикане"], ["доминикан"]),
    ("Cuba", ["cuba", "куба", "кубе"], []),
    ("Mexico", ["mexico", "мексика", "мексике"], ["мексик"]),
    ("USA", ["usa", "сша", "америка", "америке"], ["америк"]),
    ("UK", ["uk", "london", "лондон", "англия", "англии"], ["лондон", "англи"]),
    ("Germany", ["germany", "германия", "германии"], ["германи"]),
    ("Czechia", ["czechia", "prague", "чехия", "прага", "праге"], ["чехи", "праг"]),
    ("Bulgaria", ["bulgaria", "болгария", "болгарии"], ["болгари"]),
    ("Croatia", ["croatia", "хорватия", "хорватии"], ["хорват"]),
    ("South Korea", ["korea", "south korea", "корея", "корее"], ["коре"]),
    ("Philippines", ["philippines", "филиппины", "филиппинах"], ["филиппин"]),
    ("Malaysia", ["malaysia", "малайзия", "малайзии"], ["малайзи"]),
    ("Singapore", ["singapore", "сингапур", "сингапуре"], ["сингапур"]),
    ("Uzbekistan", ["uzbekistan", "узбекистан", "узбекистане"], ["узбекистан"]),
    ("Kyrgyzstan", ["kyrgyzstan", "issyk kul", "кыргызстан", "иссык куль"], ["кыргызстан"]),
    ("Russia", ["russia", "россия", "россии", "сочи"], ["росси"]),
    ("Azerbaijan", ["azerbaijan", "баку", "азербайджан"], ["азербайджан"]),
    ("Armenia", ["armenia", "армения", "армении"], ["армени"]),
]:
    for _a in _aliases:
        _UNSUPPORTED[_norm(_a)] = _canon
    for _s in _stems:
        _UNSUPPORTED_STEMS[_s] = _canon

_DEST_EXACT: dict[str, tuple[str, Optional[str]]] = {}
for _country, _spec in _SUPPORTED.items():
    for _a in _spec["names"]:
        _DEST_EXACT[_norm(_a)] = (_country, None)
    for _city, _forms in _spec["cities"].items():
        for _a in _forms:
            _DEST_EXACT[_norm(_a)] = (_country, _city)

_CITY_FORMS: dict[str, list[str]] = {
    "Astana": ["astana", "астана", "астаны", "астане", "астану", "астаной", "нур султан", "нурсултан", "nur sultan", "астанадан"],
    "Almaty": ["almaty", "алматы", "алмате", "алмату", "алма ата", "алмаата", "алматыдан"],
    "Shymkent": ["shymkent", "шымкент", "шымкента", "шымкенте", "шымкенту", "шымкенттен"],
    "Aktau": ["aktau", "актау", "ақтау", "актаудан", "ақтаудан"],
    "Aktobe": ["aktobe", "aktyubinsk", "актобе", "актобеден", "ақтөбе", "ақтөбеден", "актюбинск", "актюбинска",
               "актюбинске"],
    "Karaganda": ["karaganda", "qaraghandy", "караганда", "караганды", "караганде", "караганду", "карагандой",
                  "қарағанды", "қарағандыдан", "карагандыдан"],
}
_CITY_IATA: dict[str, str] = {
    "nqz": "Astana", "ala": "Almaty", "cit": "Shymkent", "sco": "Aktau", "akx": "Aktobe", "kgf": "Karaganda",
}
_DEPARTURE_EXACT: dict[str, str] = {}
for _city, _forms in _CITY_FORMS.items():
    for _a in _forms:
        _DEPARTURE_EXACT[_norm(_a)] = _city

# Other departure cities users may name; recognised only to explain they are unsupported.
_OTHER_DEPARTURES: dict[str, str] = {
    "москва": "Moscow", "москвы": "Moscow", "moscow": "Moscow", "ташкент": "Tashkent", "tashkent": "Tashkent",
    "бишкек": "Bishkek", "bishkek": "Bishkek", "павлодар": "Pavlodar",
    "костанай": "Kostanay", "атырау": "Atyrau", "семей": "Semey", "петербург": "Saint Petersburg",
}

_FROM_WORDS = {"из", "from", "вылет", "вылетаем", "вылетать", "вылетом", "departing", "ex", "dan"}


# ── lookups ──────────────────────────────────────────────────────────────────


def _phrases(tokens: list[str], max_n: int = 3) -> Iterable[tuple[int, int, str]]:
    n_tokens = len(tokens)
    for i in range(n_tokens):
        for n in range(min(max_n, n_tokens - i), 0, -1):
            yield i, n, " ".join(tokens[i:i + n])


def _stem_hit(token: str, table: dict) -> Optional[object]:
    if len(token) < 5 or not ("а" <= token[0] <= "я" or token[0] == "ё"):
        return None
    for k in range(min(len(token), 12), 4, -1):
        hit = table.get(token[:k])
        if hit is not None:
            return hit
    return None


def find_destination(tokens: list[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Return (supported_country, city, unsupported_name) for the first geographic hit."""
    for i, n, phrase in _phrases(tokens):
        if phrase in _DEST_EXACT:
            country, city = _DEST_EXACT[phrase]
            return country, city, None
        if phrase in _UNSUPPORTED:
            return None, None, _UNSUPPORTED[phrase]
        if n == 1:
            stem = _stem_hit(phrase, _STEMS)
            if stem:
                return stem[0], stem[1], None  # type: ignore[index]
            unsupported = _stem_hit(phrase, _UNSUPPORTED_STEMS)
            if unsupported:
                return None, None, str(unsupported)
    return None, None, None


def find_departure(tokens: list[str]) -> Optional[str]:
    """Departure city: prefer "from <city>" constructions, then a bare city mention."""
    for i, tok in enumerate(tokens):
        if tok in _FROM_WORDS:
            window = tokens[i + 1:i + 5]
            for _, _, phrase in _phrases(window):
                if phrase in _DEPARTURE_EXACT:
                    return _DEPARTURE_EXACT[phrase]
                if phrase in _CITY_IATA:
                    return _CITY_IATA[phrase]
                if phrase in _OTHER_DEPARTURES:
                    return _OTHER_DEPARTURES[phrase]
    for i, n, phrase in _phrases(tokens):
        if phrase in _DEPARTURE_EXACT:
            before = tokens[i - 1] if i else ""
            if before in {"в", "во", "на", "to", "in", "at"}:
                continue  # looks like a destination mention, not an origin
            return _DEPARTURE_EXACT[phrase]
    return None


def resolve_country(value: str) -> Optional[str]:
    """Normalize an LLM/user supplied country string. Unknown names keep a clean title."""
    tokens = tokenize(value)
    if not tokens:
        return None
    country, _city, unsupported = find_destination(tokens)
    if country:
        return country
    if unsupported:
        return unsupported
    return " ".join(tokens).title()[:60]


def resolve_city(value: str) -> Optional[str]:
    tokens = tokenize(value)
    if not tokens:
        return None
    phrase = " ".join(tokens)
    if phrase in _DEPARTURE_EXACT:
        return _DEPARTURE_EXACT[phrase]
    if phrase in _CITY_IATA:
        return _CITY_IATA[phrase]
    hit = find_departure(["из"] + tokens)
    return hit or phrase.title()[:60]
