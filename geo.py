"""Geography resolver: whole-word / whole-phrase matching only (no substring hits).

Free text is tokenized once; aliases are looked up as exact tokens or phrases
(max 3 tokens). Russian/Kazakh inflections are covered by exact forms plus a
small list of long stems (>= 5 letters) matched as token prefixes, so "Китай"
can never become Thailand and "side"/"male"/"cit" can never match inside words.
"""

from __future__ import annotations

import difflib
from functools import lru_cache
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
        "names": ["turkey", "turkiye", "турция", "турции", "турцию", "турцией", "турцыя", "турцыю", "турцыи", "турчия", "турцея", "туркия", "түркия", "түркияға"],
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
                  "тай", "тае", "тайға", "тайда", "тайдан", "тайланд", "тайланде", "тайланда", "тайланду", "тайландом", "тайская"],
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
        "names": ["egypt", "egipt", "египет", "египте", "египта", "египтом", "египетский", "египетские"],
        "cities": {
            "Sharm El Sheikh": ["sharm", "sharm el sheikh", "шарм", "шарм эль шейх", "шарме", "шарма"],
            "Hurghada": ["hurghada", "хургада", "хургаде", "хургаду", "хургады", "хургадой"],
        },
    },
    "Vietnam": {
        "names": ["vietnam", "viet nam", "вьет нам", "вьетнам", "вьетнаме", "вьетнама", "вьетнамом", "вьетнамский"],
        "cities": {
            "Da Nang": ["da nang", "danang", "дананг", "дананге", "дананга"],
            "Phu Quoc": ["phu quoc", "phuquoc", "фукуок", "фукуоке", "фукуока", "фукуоку", "фукуоком", "фукуокқа"],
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
        "names": ["spain", "испания", "испании", "испанию", "испанией", "испанский", "испанияға", "испанияда", "испаниядан"],
        "cities": {
            "Barcelona": ["barcelona", "барселона", "барселоне", "барселону", "барселоны", "барселонаға", "барселонада",
                          "барселонадан"],
            "Mallorca": ["mallorca", "majorca", "майорка", "майорке", "мальорка", "мальорке"],
            "Madrid": ["madrid", "мадрид", "мадриде", "мадрида"],
            "Costa Brava": ["costa brava", "коста брава", "коста браве", "коста браву", "коста бравы", "льорет де мар",
                            "ллорет де мар", "lloret de mar", "тосса де мар", "tossa de mar", "бегур", "begur"],
        },
    },
    "Argentina": {
        "names": ["argentina", "аргентина", "аргентине", "аргентину", "аргентины", "аргентиной", "аргентинский",
                  "аргентинаға", "аргентинада", "аргентинадан", "аргентинамен"],
        "cities": {
            "Buenos Aires": ["buenos aires", "буэнос айрес", "буэнос айресе", "буэнос айреса", "буэнос айресу",
                             "буэнос айресом", "буэнос айресте", "буэнос айреске", "буэнос айрестен"],
            "Iguazu": ["iguazu", "iguazú", "iguacu", "iguassu", "игуасу", "пуэрто игуасу", "игуасу фолс", "игуасуға",
                       "игуасуда", "игуасудан"],
        },
    },
    "Italy": {
        "names": ["italy", "италия", "италии", "италию", "италией", "итальянский", "италияға", "италияда", "италиядан"],
        "cities": {
            "Rome": ["rome", "roma", "рим", "риме", "рима", "риму", "римом", "римге", "римде", "римнен"],
            "Rimini": ["rimini", "римини"],
        },
    },
    "France": {
        "names": ["france", "франция", "франции", "францию", "францией", "французский", "францияға", "францияда",
                  "франциядан", "во франции", "во францию"],
        "cities": {
            "Paris": ["paris", "париж", "париже", "парижа", "парижу", "парижем", "парижға", "парижде", "париждан"],
            "Nice": ["nice", "ницца", "ницце", "ниццу", "ниццы", "ниццей", "ниццаға", "ниццада", "лазурный берег",
                     "лазурном берегу", "лазурного берега", "лазурному берегу", "лазурным берегом", "cote d azur",
                     "french riviera", "лазурлы жағалау"],
        },
    },
    "Greece": {
        "names": ["greece", "греция", "греции", "грецию", "грецией", "греческий", "грецияға", "грецияда", "грециядан", "грекия", "грекияға", "грекияда", "грекиядан"],
        "cities": {
            "Crete": ["crete", "крит", "крите", "крита", "криту", "критом", "критке", "критте", "критте", "ираклион",
                      "ираклионе", "ираклиона", "heraklion", "iraklion", "ханья", "chania", "элунда", "elounda"],
            "Rhodes": ["rhodes", "родос", "родосе", "родоса", "родосу", "родосом", "родоска", "родоста"],
        },
    },
    "Czechia": {
        "names": ["czechia", "czech republic", "czech", "чехия", "чехии", "чехию", "чехией", "чешский", "чехияға",
                  "чехияда", "чехиядан"],
        "cities": {
            "Prague": ["prague", "praha", "прага", "праге", "прагу", "прагой", "праги", "прагаға", "прагада",
                       "прагадан"],
        },
    },
    "Hungary": {
        "names": ["hungary", "венгрия", "венгрии", "венгрию", "венгрией", "венгерский", "венгрияға", "венгрияда",
                  "венгриядан"],
        "cities": {
            "Budapest": ["budapest", "будапешт", "будапеште", "будапешта", "будапешту", "будапештом", "будапештке",
                         "будапештте", "будапештен"],
        },
    },
    "Cyprus": {
        "names": ["cyprus", "кипр", "кипре", "кипра", "кипру", "кипром", "кипрский", "кипрге", "кипрде", "кипрден",
                  "кіпр", "кипрдан"],
        "cities": {
            "Ayia Napa": ["ayia napa", "agia napa", "айя напа", "айя напе", "айя напу", "айя напы", "айя напой",
                          "протарас", "протарасе", "protaras", "ларнака", "ларнаке", "ларнаку", "larnaca"],
            "Limassol": ["limassol", "лимассол", "лимассоле", "лимассола", "лимассолу", "лимассолом", "лимасол"],
        },
    },
    "Germany": {
        "names": ["germany", "германия", "германии", "германию", "германией", "немецкий", "германияға", "германияда",
                  "германиядан"],
        "cities": {
            "Munich": ["munich", "münchen", "munchen", "мюнхен", "мюнхене", "мюнхена", "мюнхену", "мюнхеном",
                       "мюнхенге", "мюнхенде", "мюнхеннен"],
            "Berlin": ["berlin", "берлин", "берлине", "берлина", "берлину", "берлином", "берлинге", "берлинде",
                       "берлиннен"],
        },
    },
    "Montenegro": {
        "names": ["montenegro", "черногория", "черногории", "черногорию", "черногорией", "черногорский", "черногорияға",
                  "черногорияда", "черногориядан", "черногориямен"],
        "cities": {
            "Budva": ["budva", "будва", "будве", "будву", "будвы", "будвой", "будваға", "будвада", "будвадан"],
            "Becici": ["becici", "bečići", "бечичи", "бечичах"],
            "Kotor": ["kotor", "котор", "которе", "котору", "которский", "которский залив", "kotor bay", "бока которска",
                      "которға", "котордан"],
        },
    },
    "Austria": {
        "names": ["austria", "австрия", "австрии", "австрию", "австрией", "австрийский", "австрияға", "австрияда",
                  "австриядан"],
        "cities": {
            "Vienna": ["vienna", "wien", "вена", "вене", "вену", "веной", "венаға", "венада", "венадан"],
        },
    },
}

# Region search: "Europe" is not a country but a request to compare the catalogue's European destinations.
REGIONS: dict[str, list[str]] = {
    "Europe": ["europe", "европа", "европы", "европе", "европу", "европой", "европейский", "европейские",
               "еуропа", "еуропаға", "еуропада", "еуропадан", "еуропамен", "еуропалық"],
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
    # Europe and Argentina (a stem also covers every Russian case ending and the Kazakh suffixes: -ға, -да, -дан, -мен)
    "аргентин": ("Argentina", None), "буэнос": ("Argentina", "Buenos Aires"), "игуасу": ("Argentina", "Iguazu"),
    "итали": ("Italy", None), "римини": ("Italy", "Rimini"),
    "франци": ("France", None), "париж": ("France", "Paris"),
    "греци": ("Greece", None), "грекия": ("Greece", None), "ираклион": ("Greece", "Crete"),
    "венгри": ("Hungary", None), "будапешт": ("Hungary", "Budapest"),
    "лимассол": ("Cyprus", "Limassol"), "протарас": ("Cyprus", "Ayia Napa"),
    "германи": ("Germany", None), "мюнхен": ("Germany", "Munich"), "берлин": ("Germany", "Berlin"),
    "австри": ("Austria", None),
    "черногори": ("Montenegro", None), "будв": ("Montenegro", "Budva"), "бечичи": ("Montenegro", "Becici"),
    "европ": ("Europe", None), "еуроп": ("Europe", None),
}

# Popular destinations we do NOT sell: alias -> canonical English name
_UNSUPPORTED: dict[str, str] = {}
_UNSUPPORTED_STEMS: dict[str, str] = {}
for _canon, _aliases, _stems in [
    ("China", ["china", "китай", "китае", "қытай"], ["китай", "китае", "қытай"]),
    ("Hainan", ["hainan", "хайнань", "хайнане", "санья", "sanya"], ["хайнан", "санья"]),
    ("Taiwan", ["taiwan", "тайвань", "тайване"], ["тайван"]),
    ("Japan", ["japan", "tokyo", "токио", "япония", "японии", "японию", "жапония"], ["япони", "токио", "жапони"]),
    ("Tunisia", ["tunisia", "тунис", "тунисе"], []),
    ("Morocco", ["morocco", "марокко"], []),
    ("India", ["india", "goa", "индия", "индии", "гоа", "үндістан"], ["индия", "индии", "үндіст"]),
    ("Seychelles", ["seychelles", "сейшелы", "сейшелах"], ["сейшел"]),
    ("Mauritius", ["mauritius", "маврикий", "маврикии"], ["маврик"]),
    ("Dominican Republic", ["dominican republic", "доминикана", "доминикане"], ["доминикан"]),
    ("Cuba", ["cuba", "куба", "кубе"], []),
    ("Mexico", ["mexico", "мексика", "мексике"], ["мексик"]),
    ("USA", ["usa", "сша", "америка", "америке", "ақш"], ["америк"]),
    ("UK", ["uk", "london", "лондон", "англия", "англии", "ұлыбритания"], ["лондон", "англи", "ұлыбрит"]),
    ("Bulgaria", ["bulgaria", "болгария", "болгарии"], ["болгари"]),
    ("Croatia", ["croatia", "хорватия", "хорватии"], ["хорват"]),
    ("South Korea", ["korea", "south korea", "корея", "корее"], ["коре"]),
    ("Philippines", ["philippines", "филиппины", "филиппинах"], ["филиппин"]),
    ("Malaysia", ["malaysia", "малайзия", "малайзии"], ["малайзи"]),
    ("Singapore", ["singapore", "сингапур", "сингапуре"], ["сингапур"]),
    ("Uzbekistan", ["uzbekistan", "узбекистан", "узбекистане", "өзбекстан"], ["узбекистан", "өзбекст"]),
    ("Kyrgyzstan", ["kyrgyzstan", "issyk kul", "кыргызстан", "иссык куль", "қырғызстан"], ["кыргызстан", "қырғыз"]),
    ("Russia", ["russia", "россия", "россии", "сочи", "ресей"], ["росси", "ресей"]),
    ("Azerbaijan", ["azerbaijan", "баку", "азербайджан", "әзірбайжан"], ["азербайджан", "әзірбай"]),
    ("Armenia", ["armenia", "армения", "армении"], ["армени"]),
    ("Brazil", ["brazil", "brasil", "бразилия", "бразилии", "бразилию", "рио де жанейро", "rio de janeiro"], ["бразили"]),
    ("Portugal", ["portugal", "португалия", "португалии", "португалию", "лиссабон", "lisbon"], ["португали", "лиссабон"]),
    ("Switzerland", ["switzerland", "швейцария", "швейцарии", "швейцарию"], ["швейцари"]),
    ("Poland", ["poland", "польша", "польше", "польшу", "варшава", "warsaw"], ["польш", "варшав"]),
    ("Netherlands", ["netherlands", "holland", "нидерланды", "нидерландах", "голландия", "голландии", "амстердам",
                     "amsterdam"], ["нидерланд", "голланди", "амстердам"]),
    ("Chile", ["chile", "чили"], []),
    ("Qatar", ["qatar", "doha", "катар", "катаре", "доха", "дохе", "қатар", "доха қаласы"], ["катар", "қатар"]),
    ("Peru", ["peru", "перу"], []),
    ("Australia", ["australia", "австралия", "австралии", "австралию", "аустралия"], ["австрали", "аустрал"]),
    ("Canada", ["canada", "канада", "канаде", "канаду"], []),
]:
    for _a in _aliases:
        _UNSUPPORTED[_norm(_a)] = _canon
    for _s in _stems:
        _UNSUPPORTED_STEMS[_s] = _canon

# The advisory layer (64 more tourist countries) and the closed / unsafe ones: reference-only names. `setdefault` keeps what the table above says.
from agents.knowledge_advisory import ADVISORY_COUNTRIES, UNSAFE  # noqa: E402  (pure data, no project imports)

for _adv in ADVISORY_COUNTRIES.values():
    for _a in _adv.aliases:
        _UNSUPPORTED.setdefault(_norm(_a), _adv.key)
    for _s in _adv.stems:
        _UNSUPPORTED_STEMS.setdefault(_s, _adv.key)
for _name, (_ru, _kk, _unsafe_aliases, _unsafe_stems, _an) in UNSAFE.items():
    for _a in (_name.lower(), _ru.lower(), _kk.lower(), *_unsafe_aliases):
        _UNSUPPORTED.setdefault(_norm(_a), _name)
    for _s in _unsafe_stems:
        _UNSUPPORTED_STEMS.setdefault(_s, _name)

_DEST_EXACT: dict[str, tuple[str, Optional[str]]] = {}
for _country, _spec in _SUPPORTED.items():
    for _a in _spec["names"]:
        _DEST_EXACT[_norm(_a)] = (_country, None)
    for _city, _forms in _spec["cities"].items():
        for _a in _forms:
            _DEST_EXACT[_norm(_a)] = (_country, _city)

for _region, _aliases in REGIONS.items():
    for _a in _aliases:
        _DEST_EXACT[_norm(_a)] = (_region, None)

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
    if len(token) < 5 or not ("\u0400" <= token[0] <= "\u04ff"):     # Russian and Kazakh Cyrillic
        return None
    for k in range(min(len(token), 12), 4, -1):
        hit = table.get(token[:k])
        if hit is not None:
            return hit
    return None


@lru_cache(maxsize=4096)
def _fuzzy_destination(token: str) -> Optional[tuple[str, Optional[str]]]:
    """A one-letter typo of a destination name («thailnd», «maldivs», «egipt») — only for words of 6+ letters sharing the first letter."""
    if len(token) < 6 or not token.isalpha() or token in _COMMON_WORDS:
        return None
    pool = [k for k in _DEST_EXACT if len(k) >= 6 and k[0] == token[0] and abs(len(k) - len(token)) <= 1 and k.isascii() == token.isascii()]
    hit = difflib.get_close_matches(token, pool, n=1, cutoff=0.85)
    return _DEST_EXACT[hit[0]] if hit else None


# words that look like a destination name but are not one
_COMMON_WORDS = frozenset({"trip", "tour", "tours", "hotel", "hotels", "italic", "spine", "grease", "greek", "turkey's", "island", "islands"})


# Kazakh case endings: «Мароккоға», «Тунистен», «Перуда», «Сауд Арабиясына»: the name of a reference country keeps its alias once the ending is cut
_KK_SUFFIXES = tuple(sorted({"ның", "нің", "дың", "дің", "тың", "тің", "нда", "нде", "дан", "ден", "тан", "тен", "нан", "нен", "ға", "ге", "қа", "ке", "на", "не",
                             "да", "де", "та", "те", "мен", "бен", "пен", "ны", "ні", "ды", "ді", "ты", "ті", "ын", "ін"}, key=len, reverse=True))


def unsupported_lookup(phrase: str) -> Optional[str]:
    """The canonical name of a country we only describe, for an exact alias or an alias with a Kazakh case ending on its last word."""
    hit = _UNSUPPORTED.get(phrase)
    if hit is not None:
        return hit
    head, _, last = phrase.rpartition(" ")
    if not last or not ("\u0400" <= last[0] <= "\u04ff" or last[0] in "әіңғүұқөһ"):
        return None
    for suf in _KK_SUFFIXES:
        if last.endswith(suf) and len(last) - len(suf) >= 3:
            hit = _UNSUPPORTED.get((head + " " if head else "") + last[:-len(suf)])
            if hit is not None:
                return hit
    return None


def find_destination(tokens: list[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
    """Return (supported_country, city, unsupported_name) for the first geographic hit."""
    for i, n, phrase in _phrases(tokens):
        if phrase in _DEST_EXACT:
            country, city = _DEST_EXACT[phrase]
            return country, city, None
        hit = unsupported_lookup(phrase)
        if hit is not None:
            return None, None, hit
        if n == 1:
            stem = _stem_hit(phrase, _STEMS)
            if stem:
                return stem[0], stem[1], None  # type: ignore[index]
            unsupported = _stem_hit(phrase, _UNSUPPORTED_STEMS)
            if unsupported:
                return None, None, str(unsupported)
    for tok in tokens:                                         # last resort: a typo of a destination name
        fuzzy = _fuzzy_destination(tok)
        if fuzzy:
            return fuzzy[0], fuzzy[1], None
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


def is_country_phrase(value: str) -> bool:
    """True when the text IS the name of a country or a region (catalogue or reference, any alias): such a name is a place to travel to, never a departure city."""
    tokens = tokenize(value)
    if not tokens or len(tokens) > 4:
        return False
    phrase = " ".join(tokens)
    hit = _DEST_EXACT.get(phrase)
    if hit is not None:
        return hit[1] is None
    if unsupported_lookup(phrase) is not None:
        return True
    for tok in tokens:                                          # «Japan», «из Японии», «Жапониядан»: inflected forms and the Kazakh suffixes
        if _DEST_EXACT.get(tok, (None, "city"))[1] is None and tok in _DEST_EXACT:
            return True
        if tok in _UNSUPPORTED or _stem_hit(tok, _UNSUPPORTED_STEMS) or (_stem_hit(tok, _STEMS) and _stem_hit(tok, _STEMS)[1] is None):  # type: ignore[index]
            return True
    return False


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
    if hit:
        return hit
    if is_country_phrase(value):
        return None                                             # «from Japan to Italy»: a country is never where the guest flies from
    return phrase.title()[:60]
