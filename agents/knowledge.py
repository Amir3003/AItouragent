"""Travel knowledge base for the consultant: seasons, weather, meals, transfer hubs.

The numbers are deliberately coarse and honest ("typically", "about"): this is expert guidance used to steer a
conversation, never a price or availability promise. Concrete package prices always come from the pricing engine.
Copy is available in Russian, English and Kazakh (the Kazakh tables live in `knowledge_kk.py`).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Optional

from agents.knowledge_advisory import ADVISORY_COUNTRIES, UNSAFE as UNSAFE_COUNTRIES  # noqa: F401  (the reference layer: 64 countries + the closed ones)
from agents.knowledge_kk import KK_DESTS, KK_HUBS

Months = tuple[int, ...]


@dataclass(frozen=True)
class Dest:
    key: str
    country: Optional[str]            # catalog country when we can price a package, else None (advice only)
    ru: str
    en: str
    beach: tuple[int, ...]            # 12 values (Jan..Dec): 0 = not a swimming trip ... 3 = peak beach season
    calm: tuple[int, ...]             # 12 values: 0 windy/rough ... 2 calm
    city: int                         # 0..3 urban programme next to the sea
    family: int                       # 0..3
    tier: int                         # 1 budget ... 3 expensive
    notes: tuple[tuple[Months, str, str], ...]
    pitch_ru: str
    pitch_en: str
    meal_ru: str
    meal_en: str
    real_ai: bool = False             # genuine all-inclusive resorts are the norm / widely available
    city_name: Optional[str] = None   # resort to pre-select in the catalog
    priced: bool = True               # the catalog contains this exact resort


def _t(*values: int) -> tuple[int, ...]:
    assert len(values) == 12
    return values


DESTINATIONS: dict[str, Dest] = {d.key: d for d in (
    Dest(
        "dubai", "UAE", "Дубай (ОАЭ)", "Dubai (UAE)",
        beach=_t(1, 1, 2, 3, 2, 0, 0, 0, 1, 3, 3, 2), calm=_t(1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 2, 1), city=3, family=3, tier=3,
        notes=(
            ((12, 1, 2), "днём +23…25 °C, вода около +21…23 °C, по вечерам свежо и бывает ветрено — для пляжа это скорее прохладно, зато отлично для города",
             "about +23…25 °C by day and sea around +21…23 °C, fresh and often windy in the evening — cool for the beach, great for the city"),
            ((3, 4), "+27…32 °C и вода +23…26 °C — один из лучших периодов", "+27…32 °C with sea at +23…26 °C — one of the best periods"),
            ((10, 11), "+30…34 °C и тёплое море +26…29 °C — пик пляжного сезона", "+30…34 °C and a warm sea at +26…29 °C — peak beach season"),
            ((5, 9), "жарко (+36…40 °C), пляж лучше вечером", "hot (+36…40 °C), the beach works best in the evening"),
            ((6, 7, 8), "очень жарко (+40…45 °C) и душно: отдых в основном у бассейна и в торговых центрах", "very hot (+40…45 °C) and humid: mostly pools and malls"),
        ),
        pitch_ru="много развлечений, шопинг, небоскрёбы и пляжи в одной поездке; недалеко лететь (около 4 ч)",
        pitch_en="entertainment, shopping, skyline and beaches in one trip; a short flight (about 4 h)",
        meal_ru="чаще завтраки (BB) или полупансион (HB); полноценный All Inclusive встречается редко",
        meal_en="mostly breakfast (BB) or half board (HB); true all-inclusive is rare",
        city_name="Dubai",
    ),
    Dest(
        "sharm", "Egypt", "Шарм-эль-Шейх (Египет)", "Sharm el-Sheikh (Egypt)",
        beach=_t(1, 1, 1, 2, 3, 3, 2, 2, 3, 3, 2, 1), calm=_t(1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1, 1), city=1, family=3, tier=1,
        notes=(
            ((12, 1, 2), "днём +21…24 °C, вода около +22 °C, ветрено; купаться можно в закрытых бухтах и бассейнах с подогревом — выбирайте отель с защищённой бухтой",
             "about +21…24 °C by day, sea around +22 °C and windy; swimming works in sheltered bays and heated pools — pick a hotel with a sheltered bay"),
            ((3, 4), "+25…30 °C, вода +22…24 °C — уже комфортнее", "+25…30 °C, sea +22…24 °C — noticeably more comfortable"),
            ((5, 6, 9, 10), "+30…36 °C и вода +25…28 °C — высокий сезон", "+30…36 °C, sea +25…28 °C — high season"),
            ((7, 8), "жарко (+38 °C), зато море очень тёплое", "hot (+38 °C) but a very warm sea"),
            ((11,), "+25…28 °C, вода около +25 °C — мягкий бархатный сезон", "+25…28 °C, sea around +25 °C — gentle shoulder season"),
        ),
        pitch_ru="настоящий All Inclusive, коралловые рифы и недорогие пакеты; перелёт около 5,5 ч",
        pitch_en="genuine all-inclusive, coral reefs and good-value packages; about 5.5 h flight",
        meal_ru="All Inclusive — стандарт для большинства отелей, у части сетей есть Ultra All Inclusive",
        meal_en="all-inclusive is the standard in most hotels; some chains offer Ultra All Inclusive",
        real_ai=True, city_name="Sharm El Sheikh",
    ),
    Dest(
        "phuket", "Thailand", "Пхукет (Таиланд), можно с Бангкоком", "Phuket (Thailand), optionally with Bangkok",
        beach=_t(3, 3, 3, 2, 1, 1, 1, 1, 0, 1, 2, 3), calm=_t(2, 2, 2, 1, 0, 0, 0, 0, 0, 0, 1, 2), city=2, family=2, tier=2,
        notes=(
            ((11, 12, 1, 2, 3), "сухой сезон: +30…33 °C, вода +28…29 °C, море спокойное — лучшее время для купания", "dry season: +30…33 °C, sea +28…29 °C and calm — the best time to swim"),
            ((4,), "очень жарко (+34 °C), вода около +30 °C, к концу месяца возможны дожди", "very hot (+34 °C), sea about +30 °C, showers possible late in the month"),
            ((5, 6, 7, 8, 9, 10), "сезон дождей и волн, красные флаги на западных пляжах — для купания неудачное время", "rainy, wavy season with red flags on west-coast beaches — a poor time for swimming"),
        ),
        pitch_ru="белый песок, тёплое море, еда и экскурсии на любой вкус; городскую программу добавляет Бангкок на 2–3 ночи",
        pitch_en="soft sand, warm sea, food and excursions for every taste; Bangkok adds a city leg of 2–3 nights",
        meal_ru="обычно завтраки (BB), полупансион встречается; полноценный All Inclusive — исключение, зато еда вокруг недорогая",
        meal_en="usually breakfast (BB), sometimes half board; true all-inclusive is the exception, but eating out is cheap",
        city_name="Phuket",
    ),
    Dest(
        "phu_quoc", "Vietnam", "Фукуок (Вьетнам)", "Phu Quoc (Vietnam)",
        beach=_t(3, 3, 3, 3, 1, 1, 1, 1, 0, 1, 3, 3), calm=_t(2, 2, 2, 2, 1, 0, 0, 0, 0, 1, 2, 2), city=1, family=3, tier=2,
        notes=(
            ((11, 12, 1, 2, 3, 4), "сухой сезон: +29…32 °C, вода +28…29 °C, спокойное море без сильного ветра", "dry season: +29…32 °C, sea +28…29 °C, calm and not windy"),
            ((5, 6, 7, 8, 9, 10), "сезон дождей и волн — для купания неудачное время", "rainy, wavy season — not great for swimming"),
        ),
        pitch_ru="тёплое тихое море зимой и много курортов в формате All Inclusive — редкость для Азии; перелёт с пересадкой или чартером",
        pitch_en="a warm, quiet winter sea and plenty of all-inclusive resorts — rare in Asia; flight with a stop or a charter",
        meal_ru="здесь много курортов с All Inclusive — одно из немногих мест в Азии с таким форматом",
        meal_en="many resorts here sell all-inclusive — one of few places in Asia with that format",
        real_ai=True, city_name="Phu Quoc",
    ),
    Dest(
        "da_nang", "Vietnam", "Дананг (Вьетнам)", "Da Nang (Vietnam)",
        beach=_t(0, 1, 2, 3, 3, 3, 3, 3, 2, 1, 0, 0), calm=_t(1, 1, 2, 2, 2, 2, 2, 2, 1, 0, 0, 0), city=2, family=2, tier=2,
        notes=(
            ((3, 4, 5, 6, 7, 8), "тепло и солнечно: +30…35 °C, вода +27…29 °C", "warm and sunny: +30…35 °C, sea +27…29 °C"),
            ((11, 12, 1, 2), "прохладно (+18…23 °C), дожди и волны — для пляжа не сезон", "cool (+18…23 °C), rain and swell — off-season for the beach"),
        ),
        pitch_ru="длинные пляжи, Хойан и Ба На Хиллс рядом — хорош с весны до лета",
        pitch_en="long beaches with Hoi An and Ba Na Hills nearby — best from spring to summer",
        meal_ru="чаще завтраки (BB); All Inclusive есть у части крупных курортов",
        meal_en="mostly breakfast (BB); some larger resorts offer all-inclusive",
        city_name="Da Nang",
    ),
    Dest(
        "maldives", "Maldives", "Мальдивы", "Maldives",
        beach=_t(3, 3, 3, 3, 1, 1, 1, 1, 1, 1, 2, 3), calm=_t(2, 2, 2, 2, 1, 1, 1, 1, 1, 1, 2, 2), city=0, family=2, tier=3,
        notes=(
            ((12, 1, 2, 3, 4), "сухой сезон: +29…31 °C, вода около +28 °C, штиль и прозрачная лагуна", "dry season: +29…31 °C, sea about +28 °C, calm and clear lagoons"),
            ((5, 6, 7, 8, 9, 10), "дождливее и ветрено, зато цены ниже", "rainier and windier, but prices are lower"),
        ),
        pitch_ru="лучшее море и риф рядом с виллой; городской программы нет — это чистый пляжный отдых",
        pitch_en="the best sea and reef at your villa door; no city life — a pure beach holiday",
        meal_ru="на островных курортах обычно полупансион/полный пансион; All Inclusive — отдельный, более дорогой тариф",
        meal_en="island resorts mostly sell half/full board; all-inclusive is a separate, pricier plan",
        city_name=None,
    ),
    Dest(
        "sri_lanka", "Sri Lanka", "Шри-Ланка (юго-запад)", "Sri Lanka (south-west)",
        beach=_t(3, 3, 3, 2, 0, 0, 0, 0, 0, 1, 1, 3), calm=_t(2, 2, 2, 1, 0, 0, 0, 0, 0, 1, 1, 2), city=1, family=2, tier=2,
        notes=(
            ((12, 1, 2, 3), "сухой сезон: +30…32 °C, вода +28 °C, море спокойное", "dry season: +30…32 °C, sea +28 °C and calm"),
            ((5, 6, 7, 8, 9), "муссон: волны и дожди на юго-западе", "monsoon: swell and rain on the south-west coast"),
        ),
        pitch_ru="пляжи, чай, слоны и древние храмы — отдых с экскурсиями; перелёт с пересадкой",
        pitch_en="beaches, tea, elephants and ancient temples — a holiday with sightseeing; flights with a stop",
        meal_ru="чаще завтраки (BB) или полупансион (HB); All Inclusive у единичных курортов",
        meal_en="mostly breakfast (BB) or half board (HB); all-inclusive at only a few resorts",
        city_name="Bentota",
    ),
    Dest(
        "bali", "Indonesia", "Бали (Индонезия)", "Bali (Indonesia)",
        beach=_t(1, 1, 1, 2, 3, 3, 3, 3, 3, 3, 1, 1), calm=_t(1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1), city=1, family=2, tier=2,
        notes=(
            ((4, 5, 6, 7, 8, 9, 10), "сухой сезон: +28…31 °C, вода +27 °C", "dry season: +28…31 °C, sea +27 °C"),
            ((11, 12, 1, 2, 3), "сезон дождей: душно, ливни по вечерам", "rainy season: humid with evening downpours"),
        ),
        pitch_ru="пляжи, рисовые террасы и йога — отдых с яркой культурой",
        pitch_en="beaches, rice terraces and yoga — a holiday with vivid culture",
        meal_ru="чаще завтраки (BB); All Inclusive — редкость",
        meal_en="mostly breakfast (BB); all-inclusive is rare",
        city_name="Bali",
    ),
    Dest(
        "antalya", "Turkey", "Анталья / Белек (Турция)", "Antalya / Belek (Turkey)",
        beach=_t(0, 0, 0, 1, 2, 3, 3, 3, 3, 2, 0, 0), calm=_t(1, 1, 1, 2, 2, 2, 2, 2, 2, 2, 1, 1), city=1, family=3, tier=1,
        notes=(
            ((6, 7, 8, 9), "+30…36 °C, вода +26…29 °C — полноценный пляжный сезон", "+30…36 °C, sea +26…29 °C — full beach season"),
            ((5, 10), "+24…28 °C, вода +21…24 °C — тепло, но море свежее", "+24…28 °C, sea +21…24 °C — warm but a fresher sea"),
            ((11, 12, 1, 2, 3, 4), "прохладно, море холодное: сезон для SPA и экскурсий, а не для пляжа", "cool, cold sea: a spa and sightseeing season, not beach"),
        ),
        pitch_ru="настоящий All Inclusive и лучшие семейные отели; короткий перелёт (около 4,5 ч)",
        pitch_en="genuine all-inclusive and the best family hotels; short flight (about 4.5 h)",
        meal_ru="All Inclusive — стандарт, часто Ultra All Inclusive",
        meal_en="all-inclusive is the standard, often Ultra All Inclusive",
        real_ai=True, city_name="Antalya",
    ),
    Dest(
        "batumi", "Georgia", "Батуми (Грузия)", "Batumi (Georgia)",
        beach=_t(0, 0, 0, 0, 1, 3, 3, 3, 3, 1, 0, 0), calm=_t(1, 1, 1, 1, 1, 2, 2, 2, 2, 1, 1, 1), city=2, family=2, tier=1,
        notes=(((6, 7, 8, 9), "+27…32 °C, вода +24…26 °C — летний пляжный сезон", "+27…32 °C, sea +24…26 °C — summer beach season"),
               ((11, 12, 1, 2, 3, 4), "прохладно: пляжа нет, но город и горы хороши", "cool: no beach, but the city and mountains are lovely")),
        pitch_ru="море, горы и грузинская кухня рядом; недалеко и без визы",
        pitch_en="sea, mountains and Georgian cuisine close by; a short flight, no visa",
        meal_ru="чаще завтраки (BB) или полупансион", meal_en="mostly breakfast (BB) or half board", city_name="Batumi",
    ),
    Dest(
        "barcelona", "Spain", "Барселона (Испания)", "Barcelona (Spain)",
        beach=_t(0, 0, 0, 1, 2, 3, 3, 3, 3, 2, 0, 0), calm=_t(1, 1, 1, 1, 2, 2, 2, 2, 2, 1, 1, 1), city=3, family=2, tier=3,
        notes=(((6, 7, 8, 9), "+27…31 °C, вода +23…26 °C — городской пляжный отпуск", "+27…31 °C, sea +23…26 °C — a city beach holiday"),
               ((11, 12, 1, 2, 3), "прохладно (+10…16 °C): город, музеи и гастрономия вместо пляжа", "cool (+10…16 °C): city, museums and food instead of the beach")),
        pitch_ru="пляж и большой город в одном: архитектура, музеи, гастрономия",
        pitch_en="a beach and a great city in one: architecture, museums, food",
        meal_ru="чаще завтраки (BB); All Inclusive — у части курортных отелей побережья",
        meal_en="mostly breakfast (BB); some coastal resorts offer all-inclusive", city_name="Barcelona",
    ),
    Dest(
        "budva", "Montenegro", "Будва / Которский залив (Черногория)", "Budva / Bay of Kotor (Montenegro)",
        beach=_t(0, 0, 0, 1, 2, 3, 3, 3, 3, 2, 0, 0), calm=_t(1, 1, 1, 1, 2, 2, 2, 2, 2, 1, 1, 1), city=2, family=3, tier=2,
        notes=(((6, 7, 8, 9), "+28…32 °C, вода +23…26 °C — пляжный сезон; в июле–августе многолюдно", "+28…32 °C, sea +23…26 °C — beach season; busy in July–August"),
               ((5, 10), "+20…25 °C, вода +17…21 °C — мягкое плечо сезона: пляж для закалённых и отличные экскурсии", "+20…25 °C, sea +17…21 °C — a gentle shoulder season: a beach for the hardy and great sightseeing"),
               ((11, 12, 1, 2, 3, 4), "прохладно и дождливо (+8…15 °C): море не для купания", "cool and rainy (+8…15 °C): the sea is not for swimming")),
        pitch_ru="Адриатика, средневековые Будва и Котор и горы рядом; безвиз для граждан Казахстана до 30 дней",
        pitch_en="the Adriatic, medieval Budva and Kotor and mountains close by; visa-free for Kazakhstan citizens for up to 30 days",
        meal_ru="чаще завтраки (BB) или полупансион; All Inclusive — у части семейных отелей в Бечичи",
        meal_en="mostly breakfast (BB) or half board; some family hotels in Bečići sell all-inclusive", city_name="Budva",
    ),
    # advice only — no packages in the catalogue
    Dest(
        "mauritius", None, "Маврикий", "Mauritius",
        beach=_t(2, 2, 2, 3, 3, 2, 2, 2, 3, 3, 3, 2), calm=_t(1, 1, 1, 2, 2, 1, 1, 1, 2, 2, 2, 1), city=0, family=3, tier=3,
        notes=(((11, 12, 1, 2, 3, 4), "лето: +29…32 °C и вода +27…29 °C, влажно; с января по март возможны циклоны и ливни", "summer: +29…32 °C and sea +27…29 °C, humid; cyclones and downpours are possible January–March"),
               ((5, 6, 7, 8, 9, 10), "зима: +24…27 °C, вода +23…25 °C, сухо и ветрено на юге", "winter: +24…27 °C, sea +23…25 °C, dry and breezy in the south")),
        pitch_ru="лагуны, виллы и семейные курорты", pitch_en="lagoons, villas and family resorts",
        meal_ru="обычно полупансион (HB) или завтраки; All Inclusive есть у части курортов",
        meal_en="mostly half board (HB) or breakfast; some resorts offer all-inclusive", priced=False,
    ),
    Dest(
        "hainan", None, "Хайнань (Санья, Китай)", "Hainan (Sanya, China)",
        beach=_t(2, 2, 2, 3, 3, 2, 2, 2, 2, 3, 3, 2), calm=_t(2, 2, 2, 2, 2, 1, 1, 0, 0, 1, 2, 2), city=1, family=2, tier=2,
        notes=(((11, 12, 1, 2, 3), "+22…27 °C и вода +24…26 °C — мягкая зима, купаться можно, но прохладнее, чем в Таиланде", "+22…27 °C and sea +24…26 °C — a mild winter, swimmable but cooler than Thailand"),
               ((7, 8, 9), "жарко и влажно, возможны тайфуны", "hot and humid, typhoons are possible")),
        pitch_ru="«китайские Гавайи»: пляжи и большие курорты; перелёт напрямую или с пересадкой",
        pitch_en="'China's Hawaii': beaches and large resorts; direct or one-stop flights",
        meal_ru="чаще завтраки; у части курортов в Санье есть All Inclusive, но он редкий",
        meal_en="mostly breakfast; some Sanya resorts offer all-inclusive, but it is rare", priced=False,
    ),
)}

# Destinations to recommend when the client has not chosen one yet (advice-only places are never recommended for booking).
RECOMMENDABLE = tuple(k for k, d in DESTINATIONS.items() if d.country is not None)

COUNTRY_TO_KEYS: dict[str, tuple[str, ...]] = {}
for _d in DESTINATIONS.values():
    if _d.country:
        COUNTRY_TO_KEYS[_d.country] = (*COUNTRY_TO_KEYS.get(_d.country, ()), _d.key)

ADVICE_ONLY_BY_NAME = {"Mauritius": "mauritius", "Hainan": "hainan"}


def note_for(dest: Dest, month: int, lang: str) -> str:
    for idx, (months, ru, en) in enumerate(dest.notes):
        if month in months:
            if lang == "kk":
                return KK_DESTS[dest.key]["notes"][idx]
            return en if lang == "en" else ru
    return ""


def dest_name(dest: Dest, lang: str) -> str:
    return dest.en if lang == "en" else KK_DESTS[dest.key]["name"] if lang == "kk" else dest.ru


def dest_pitch(dest: Dest, lang: str) -> str:
    return dest.pitch_en if lang == "en" else KK_DESTS[dest.key]["pitch"] if lang == "kk" else dest.pitch_ru


def dest_meal(dest: Dest, lang: str) -> str:
    return dest.meal_en if lang == "en" else KK_DESTS[dest.key]["meal"] if lang == "kk" else dest.meal_ru


def month_score(dest: Dest, months: list[int]) -> float:
    return sum(dest.beach[m - 1] for m in months) / len(months)


def calm_score(dest: Dest, months: list[int]) -> float:
    return sum(dest.calm[m - 1] for m in months) / len(months)


# ── transfer hubs ────────────────────────────────────────────────────────────
@dataclass(frozen=True)
class Hub:
    key: str
    ru: str
    en: str
    ru_text: str
    en_text: str
    aliases: tuple[str, ...] = field(default_factory=tuple)


HUBS: dict[str, Hub] = {h.key: h for h in (
    Hub("istanbul", "Стамбул", "Istanbul",
        "из Астаны и Алматы туда обычно летает несколько рейсов в день (около 5 ч); крупный хаб с плотным расписанием, часто дешевле, но весь путь может занять на 2–4 часа дольше; гражданам Казахстана виза в Турцию не нужна",
        "there are usually several flights a day from Astana and Almaty (about 5 h); a large hub with a dense schedule, often cheaper but the total journey can be 2–4 hours longer; Kazakh citizens need no visa for Turkey",
        ("стамбул", "istanbul", "стамбуле", "стамбуда", "ыстамбұл", "ыстамбулда", "ыстамбұлда", "ыстамбұлға", "стамбулда", "стамбулға")),
    Hub("dubai", "Дубай", "Dubai",
        "из Астаны и Алматы около 4–4,5 ч, дальше обычно есть прямые рейсы в Индийский океан; чаще всего это самый быстрый путь, но билеты могут стоить дороже; гражданам Казахстана виза в ОАЭ не нужна",
        "about 4–4.5 h from Astana and Almaty, with direct onward flights to the Indian Ocean; usually the fastest route but tickets can cost more; Kazakh citizens need no visa for the UAE",
        ("дубай", "dubai", "дубае", "дубайда", "дубайға")),
    Hub("doha", "Доха", "Doha",
        "хороший вариант, если нужен комфортный перелёт с короткой стыковкой; рейсы есть не каждый день, поэтому даты важно подбирать заранее",
        "a good choice for a comfortable flight with a short connection; flights do not run every day, so dates need planning ahead",
        ("доха", "doha", "дохе", "катар", "дохада", "дохаға")),
)}

def hub_name(hub: Hub, lang: str) -> str:
    return hub.en if lang == "en" else KK_HUBS[hub.key]["name"] if lang == "kk" else hub.ru


def hub_text(hub: Hub, lang: str) -> str:
    return hub.en_text if lang == "en" else KK_HUBS[hub.key]["text"] if lang == "kk" else hub.ru_text


HUB_ALIASES: dict[str, str] = {alias: h.key for h in HUBS.values() for alias in h.aliases}


# ── meals by region ──────────────────────────────────────────────────────────
MEAL_REGION_WORDS: dict[str, tuple[str, ...]] = {
    "asia": ("азии", "азия", "азиатск", "asia", "asian", "азияда", "азиядағы", "азиялық"),
}
ASIA_KEYS = ("phuket", "phu_quoc", "da_nang", "sri_lanka", "bali", "maldives", "hainan")
