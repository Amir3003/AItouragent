"""Builds the Lanvek AI demo catalog and derives honest, data-driven hotel copy."""

from __future__ import annotations

from catalog_copy import HOTEL_COPY
from catalog_data import (
    CATALOG_DATA,
    CITY_AMENITIES_BY_TIER,
    CLEAN_AMENITIES_BY_TIER,
    DESTINATION_ROOM_ARCHETYPES,
    HOTEL_GALLERIES,
    HOTEL_GEO,
    HOTEL_IMAGES,
    HOTEL_OPTS,
    NO_BEACH_M,
    ROOM_IMAGES,
    SPECIFIC_HOTEL_IMAGES,
)
from schemas import SCHENGEN_COUNTRIES, VISA_FREE_COUNTRIES, Amenity, Hotel, MealPlan, RoomOption

AIRPORTS: dict[str, str] = {
    "Turkey": "AYT", "Egypt": "SSH", "UAE": "DXB", "Thailand": "HKT", "Maldives": "MLE",
    "Vietnam": "DAD", "Georgia": "BUS", "Sri Lanka": "CMB", "Indonesia": "DPS", "Spain": "BCN",
    "Argentina": "EZE", "Italy": "FCO", "France": "CDG", "Greece": "HER", "Czechia": "PRG", "Hungary": "BUD",
    "Cyprus": "LCA", "Germany": "MUC", "Austria": "VIE", "Montenegro": "TIV",
}

# Visa-free destinations where the entry rule is worth a highlight line in the hotel pros
_VISA_HIGHLIGHT = ("Argentina", "Montenegro")

MEAL_LABELS: dict[str, tuple[str, str]] = {
    "RO": ("Room only", "Без питания"),
    "BB": ("Bed & breakfast", "Завтраки"),
    "HB": ("Half board", "Полупансион"),
    "FB": ("Full board", "Полный пансион"),
    "AI": ("All inclusive", "Всё включено"),
    "UAI": ("Ultra all inclusive", "Ультра всё включено"),
}

RESORT_RU: dict[str, str] = {
    "Antalya / Belek": "Анталья / Белек", "Sharm El Sheikh": "Шарм-эль-Шейх", "Dubai": "Дубай", "Phuket": "Пхукет",
    "North Malé Atoll": "Северный атолл Мале", "Da Nang": "Дананг", "Batumi & Black Sea": "Батуми и Чёрное море",
    "Bentota & Galle": "Бентота и Галле", "Bali": "Бали", "Barcelona Coast": "Побережье Барселоны",
    "Buenos Aires": "Буэнос-Айрес", "Iguazu": "Игуасу", "Costa Brava": "Коста-Брава", "Rome": "Рим", "Rimini": "Римини",
    "Paris": "Париж", "Nice": "Ницца", "Crete": "Крит", "Rhodes": "Родос", "Prague": "Прага", "Budapest": "Будапешт",
    "Ayia Napa": "Айя-Напа", "Limassol": "Лимассол", "Munich": "Мюнхен", "Berlin": "Берлин", "Vienna": "Вена",
    "Budva": "Будва", "Becici": "Бечичи", "Kotor": "Котор", "Phu Quoc": "Фукуок",
}

RESORT_KK: dict[str, str] = {
    "Antalya / Belek": "Анталия / Белек", "Sharm El Sheikh": "Шарм-эль-Шейх", "Dubai": "Дубай", "Phuket": "Пхукет",
    "North Malé Atoll": "Мале солтүстік атоллы", "Da Nang": "Дананг", "Batumi & Black Sea": "Батуми және Қара теңіз",
    "Bentota & Galle": "Бентота және Галле", "Bali": "Бали", "Barcelona Coast": "Барселона жағалауы",
    "Buenos Aires": "Буэнос-Айрес", "Iguazu": "Игуасу", "Costa Brava": "Коста-Брава", "Rome": "Рим", "Rimini": "Римини",
    "Paris": "Париж", "Nice": "Ницца", "Crete": "Крит", "Rhodes": "Родос", "Prague": "Прага", "Budapest": "Будапешт",
    "Ayia Napa": "Айя-Напа", "Limassol": "Лимассол", "Munich": "Мюнхен", "Berlin": "Берлин", "Vienna": "Вена",
    "Budva": "Будва", "Becici": "Бечичи", "Kotor": "Котор", "Phu Quoc": "Фукуок",
}

MEAL_LABELS_KK: dict[str, str] = {
    "RO": "Тамақсыз", "BB": "Таңғы ас", "HB": "Жартылай пансион", "FB": "Толық пансион",
    "AI": "Бәрі қосылған", "UAI": "Ультра бәрі қосылған",
}

_PRIVATE_BEACH_MAX_M = 300


def _rooms_for(country: str, kind: str = "") -> list[RoomOption]:
    if kind == "City":
        archetype, tiers = DESTINATION_ROOM_ARCHETYPES["City"], CITY_AMENITIES_BY_TIER
    elif kind == "Beach":
        archetype, tiers = DESTINATION_ROOM_ARCHETYPES["Beach"], CLEAN_AMENITIES_BY_TIER
    elif country == "Maldives":
        archetype, tiers = DESTINATION_ROOM_ARCHETYPES["Island"], CLEAN_AMENITIES_BY_TIER
    elif country in ("UAE", "Spain"):
        archetype, tiers = DESTINATION_ROOM_ARCHETYPES["LuxuryCity"], CLEAN_AMENITIES_BY_TIER
    else:
        archetype, tiers = DESTINATION_ROOM_ARCHETYPES["Beach"], CLEAN_AMENITIES_BY_TIER
    rooms: list[RoomOption] = []
    for idx, (name, desc, bed, sqm, capacity, mult) in enumerate(archetype):
        included, excluded, _vip = tiers.get(idx, tiers[0])
        rooms.append(RoomOption(
            id=f"room-{idx + 1}",
            name=name,
            bed_type=bed,
            sqm=sqm,
            capacity=capacity,
            description=desc,
            images=[ROOM_IMAGES[(idx + k) % len(ROOM_IMAGES)] for k in range(4)],
            amenities_included=list(included),
            amenities_excluded=list(excluded),
            price_multiplier=float(mult),
        ))
    return rooms


def _sanitize_amenities(extra: list[Amenity], beach_m: int) -> list[Amenity]:
    """Drop beach claims that contradict the hotel's real distance to the sea."""
    cleaned: list[Amenity] = [Amenity.WIFI]
    for amenity in extra:
        if amenity == Amenity.FIRST_LINE and beach_m > 0:
            continue
        if amenity in (Amenity.PRIVATE_BEACH, Amenity.SANDY_BEACH) and beach_m > _PRIVATE_BEACH_MAX_M:
            continue
        if amenity == Amenity.ALL_INCLUSIVE:
            continue  # board is modelled by `base_meal`, not as an amenity
        if amenity not in cleaned:
            cleaned.append(amenity)
    return cleaned


def build_catalog() -> list[Hotel]:
    hotels: list[Hotel] = []
    index = 0
    for group in CATALOG_DATA:
        country, resort, group_meal = group["country"], group["resort"], group["meal"]
        images = HOTEL_IMAGES.get(country, HOTEL_IMAGES["Turkey"])
        for name, stars, base_price, rating, reviews, extras in group["hotels"]:
            opts = HOTEL_OPTS.get(name, {})
            resort_name = opts.get("resort", resort)
            if name in HOTEL_GALLERIES:
                gallery = list(HOTEL_GALLERIES[name])
                cover, extra_photos = gallery[0], gallery[1:4]
            else:
                cover = SPECIFIC_HOTEL_IMAGES.get(name, images[index % len(images)])
                extra_photos = [img for img in images if img != cover]
                shift = index % len(extra_photos)
                extra_photos = (extra_photos[shift:] + extra_photos[:shift])[:3]
            beach_m, center_km = opts.get("geo") or HOTEL_GEO.get(name, (0, 5.0))
            has_ai = Amenity.ALL_INCLUSIVE in extras
            base_meal: MealPlan = opts.get("meal") or ("AI" if has_ai else ("BB" if group_meal == "AI" else group_meal))
            hotels.append(Hotel(
                id=f"htl-{index + 1:03d}",
                name=name,
                country=country,
                resort=resort_name,
                country_city=f"{country}, {resort_name}",
                image_url=cover,
                gallery_images=[cover, *extra_photos],
                stars=stars,
                rating=rating,
                reviews_count=reviews,
                base_price_kzt=base_price,
                base_meal=base_meal,
                amenities=_sanitize_amenities(list(extras), beach_m),
                max_guests=6,
                distance_beach_m=int(beach_m),
                distance_center_km=float(center_km),
                airport_code=opts.get("airport") or AIRPORTS.get(country, ""),
                rooms=_rooms_for(country, opts.get("rooms", "")),
                tags=list(opts.get("tags", [])),
            ))
            index += 1
    return hotels


# ── Copy derived strictly from catalog facts ────────────────────────────────


def _km(meters: int) -> str:
    return f"{meters / 1000:.1f}"


def no_beach(hotel: Hotel) -> bool:
    """City hotels without any sea (landlocked city): `distance_beach_m` holds the NO_BEACH_M sentinel."""
    return hotel.distance_beach_m >= NO_BEACH_M


def visa_note(hotel: Hotel) -> tuple[str, str, str] | None:
    """(en, ru, kk) entry rule for citizens of Kazakhstan, only for the destinations where it is worth a line."""
    if hotel.country in VISA_FREE_COUNTRIES and hotel.country in _VISA_HIGHLIGHT:
        return ("Visa-free for Kazakhstan citizens for up to 30 days", "Безвиз для граждан РК до 30 дней",
                "ҚР азаматтары үшін 30 күнге дейін визасыз")
    if hotel.country in SCHENGEN_COUNTRIES:
        return ("A Schengen visa is required for Kazakhstan citizens — apply in advance",
                "Нужна шенгенская виза — оформляйте заранее", "Шенген визасы қажет — алдын ала рәсімдеңіз")
    if hotel.country == "Cyprus":
        return ("A visa (Pro-Visa) is required for Kazakhstan citizens — apply in advance",
                "Нужна виза на Кипр (Pro-Visa) — оформляйте заранее", "Кипрге виза (Pro-Visa) қажет — алдын ала рәсімдеңіз")
    return None


def beach_text(hotel: Hotel) -> tuple[str, str]:
    d = hotel.distance_beach_m
    if no_beach(hotel):
        return ("City break — no beach in the city", "Городской отдых — пляжа в городе нет")
    private = Amenity.PRIVATE_BEACH in hotel.amenities
    if d == 0:
        return (
            "Beachfront (first line)" + (", private beach area" if private else ""),
            "Первая линия" + (", собственная пляжная зона" if private else ""),
        )
    if d <= _PRIVATE_BEACH_MAX_M:
        return (f"About {d} m to the beach", f"Около {d} м до пляжа")
    return (f"{_km(d)} km to the nearest beach", f"{_km(d)} км до ближайшего пляжа")


def children_text(hotel: Hotel) -> tuple[str, str]:
    kids = Amenity.KIDS_CLUB in hotel.amenities
    park = Amenity.WATERPARK in hotel.amenities
    if kids and park:
        return ("Kids club and aqua park on site", "Детский клуб и аквапарк на территории")
    if kids:
        return ("Kids club on site", "Детский клуб на территории")
    if park:
        return ("Aqua park on site", "Аквапарк на территории")
    return ("Children's facilities are not listed — ask your manager",
            "Детская инфраструктура не указана — уточните у менеджера")


def pros(hotel: Hotel) -> tuple[list[str], list[str]]:
    en: list[str] = [f"Rated {hotel.rating}/5 from {hotel.reviews_count:,} traveler reviews"]
    ru: list[str] = [f"Рейтинг {hotel.rating}/5 по {hotel.reviews_count:,} отзывам"]
    b_en, b_ru = beach_text(hotel)
    en.append(b_en)
    ru.append(b_ru)
    kids, kids_ru = children_text(hotel)
    visa = visa_note(hotel)
    if Amenity.KIDS_CLUB in hotel.amenities or Amenity.WATERPARK in hotel.amenities:
        en.append(kids)
        ru.append(kids_ru)
    elif visa and hotel.country in _VISA_HIGHLIGHT:
        en.append(visa[0])
        ru.append(visa[1])
    else:
        en.append(f"{hotel.stars}-star category in {hotel.resort}")
        ru.append(f"Категория {hotel.stars} зв., {RESORT_RU.get(hotel.resort, hotel.resort)}")
    return en[:3], ru[:3]


def cons(hotel: Hotel) -> tuple[list[str], list[str]]:
    en: list[str] = []
    ru: list[str] = []
    if hotel.distance_beach_m > 500 and not no_beach(hotel):
        en.append("The beach is not within walking distance")
        ru.append("Пляж не в шаговой доступности")
    if hotel.distance_center_km >= 20:
        en.append(f"Far from the city centre (~{hotel.distance_center_km:g} km)")
        ru.append(f"Далеко от центра (~{hotel.distance_center_km:g} км)")
    visa = visa_note(hotel)
    if visa and hotel.country not in _VISA_HIGHLIGHT and len(en) < 2:
        en.append(visa[0])
        ru.append(visa[1])
    if hotel.base_meal in ("BB", "RO") and len(en) < 2:
        en.append("Base rate includes breakfast only — upgrade the meal plan if needed")
        ru.append("В базовый тариф входят только завтраки — питание можно расширить")
    if not en:
        en.append("Popular property: book early for peak dates")
        ru.append("Популярный отель: на пиковые даты бронируйте заранее")
    return en[:2], ru[:2]


def summary(hotel: Hotel) -> tuple[str, str]:
    if hotel.name in HOTEL_COPY:
        _ru, _en, _kk = HOTEL_COPY[hotel.name]
        return _en, _ru
    meal_en, meal_ru = MEAL_LABELS[hotel.base_meal]
    return (
        f"{hotel.name} is a {hotel.stars}-star property in {hotel.resort}; base rate: {meal_en.lower()}.",
        f"{hotel.name} — {hotel.stars} зв., {RESORT_RU.get(hotel.resort, hotel.resort)}; базовый тариф: {meal_ru.lower()}.",
    )


# ── Kazakh copy (same facts, same order as the EN/RU variants above) ─────────────────────────────────────────


def beach_text_kk(hotel: Hotel) -> str:
    d = hotel.distance_beach_m
    if no_beach(hotel):
        return "Қалалық демалыс — қалада жағажай жоқ"
    if d == 0:
        return "Бірінші жағалау сызығы" + (", жеке жағажай аумағы" if Amenity.PRIVATE_BEACH in hotel.amenities else "")
    if d <= _PRIVATE_BEACH_MAX_M:
        return f"Жағажайға дейін шамамен {d} м"
    return f"Ең жақын жағажайға дейін {_km(d)} км"


def children_text_kk(hotel: Hotel) -> str:
    kids = Amenity.KIDS_CLUB in hotel.amenities
    park = Amenity.WATERPARK in hotel.amenities
    if kids and park:
        return "Аумақта балалар клубы мен аквапарк бар"
    if kids:
        return "Аумақта балалар клубы бар"
    if park:
        return "Аумақта аквапарк бар"
    return "Балаларға арналған инфрақұрылым көрсетілмеген — менеджерден нақтылаңыз"


def pros_kk(hotel: Hotel) -> list[str]:
    out = [f"Рейтингі {hotel.rating}/5, {hotel.reviews_count:,} қонақ пікірі бойынша", beach_text_kk(hotel)]
    visa = visa_note(hotel)
    if Amenity.KIDS_CLUB in hotel.amenities or Amenity.WATERPARK in hotel.amenities:
        out.append(children_text_kk(hotel))
    elif visa and hotel.country in _VISA_HIGHLIGHT:
        out.append(visa[2])
    else:
        out.append(f"{hotel.stars} жұлдызды санат, {RESORT_KK.get(hotel.resort, hotel.resort)}")
    return out[:3]


def cons_kk(hotel: Hotel) -> list[str]:
    out: list[str] = []
    if hotel.distance_beach_m > 500 and not no_beach(hotel):
        out.append("Жағажай жаяу жететін қашықтықта емес")
    if hotel.distance_center_km >= 20:
        out.append(f"Орталықтан алыс (~{hotel.distance_center_km:g} км)")
    visa = visa_note(hotel)
    if visa and hotel.country not in _VISA_HIGHLIGHT and len(out) < 2:
        out.append(visa[2])
    if hotel.base_meal in ("BB", "RO") and len(out) < 2:
        out.append("Негізгі тарифке тек таңғы ас кіреді — қажет болса тамақтануды кеңейтуге болады")
    if not out:
        out.append("Танымал қонақ үй: сұраныс жоғары күндерге алдын ала брондаған жөн")
    return out[:2]


def summary_kk(hotel: Hotel) -> str:
    if hotel.name in HOTEL_COPY:
        return HOTEL_COPY[hotel.name][2]
    resort = RESORT_KK.get(hotel.resort, hotel.resort)
    return f"{hotel.name} — {resort} курортындағы {hotel.stars} жұлдызды қонақ үй; негізгі тариф: {MEAL_LABELS_KK[hotel.base_meal].lower()}."
