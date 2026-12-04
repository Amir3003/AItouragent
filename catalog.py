"""Builds the Altolite AI demo catalog and derives honest, data-driven hotel copy."""

from __future__ import annotations

from catalog_data import (
    CATALOG_DATA,
    CLEAN_AMENITIES_BY_TIER,
    DESTINATION_ROOM_ARCHETYPES,
    HOTEL_GEO,
    HOTEL_IMAGES,
    ROOM_IMAGES,
    SPECIFIC_HOTEL_IMAGES,
)
from schemas import Amenity, Hotel, MealPlan, RoomOption

AIRPORTS: dict[str, str] = {
    "Turkey": "AYT", "Egypt": "SSH", "UAE": "DXB", "Thailand": "HKT", "Maldives": "MLE",
    "Vietnam": "DAD", "Georgia": "BUS", "Sri Lanka": "CMB", "Indonesia": "DPS", "Spain": "BCN",
}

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
}

RESORT_KK: dict[str, str] = {
    "Antalya / Belek": "Анталия / Белек", "Sharm El Sheikh": "Шарм-эль-Шейх", "Dubai": "Дубай", "Phuket": "Пхукет",
    "North Malé Atoll": "Мале солтүстік атоллы", "Da Nang": "Дананг", "Batumi & Black Sea": "Батуми және Қара теңіз",
    "Bentota & Galle": "Бентота және Галле", "Bali": "Бали", "Barcelona Coast": "Барселона жағалауы",
}

MEAL_LABELS_KK: dict[str, str] = {
    "RO": "Тамақсыз", "BB": "Таңғы ас", "HB": "Жартылай пансион", "FB": "Толық пансион",
    "AI": "Бәрі қосылған", "UAI": "Ультра бәрі қосылған",
}

_PRIVATE_BEACH_MAX_M = 300


def _rooms_for(country: str) -> list[RoomOption]:
    if country == "Maldives":
        archetype = DESTINATION_ROOM_ARCHETYPES["Island"]
    elif country in ("UAE", "Spain"):
        archetype = DESTINATION_ROOM_ARCHETYPES["LuxuryCity"]
    else:
        archetype = DESTINATION_ROOM_ARCHETYPES["Beach"]
    rooms: list[RoomOption] = []
    for idx, (name, desc, bed, sqm, capacity, mult) in enumerate(archetype):
        included, excluded, _vip = CLEAN_AMENITIES_BY_TIER.get(idx, CLEAN_AMENITIES_BY_TIER[0])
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
            cover = SPECIFIC_HOTEL_IMAGES.get(name, images[index % len(images)])
            extra_photos = [img for img in images if img != cover]
            shift = index % len(extra_photos)
            extra_photos = (extra_photos[shift:] + extra_photos[:shift])[:3]
            beach_m, center_km = HOTEL_GEO.get(name, (0, 5.0))
            has_ai = Amenity.ALL_INCLUSIVE in extras
            base_meal: MealPlan = "AI" if has_ai else ("BB" if group_meal == "AI" else group_meal)
            hotels.append(Hotel(
                id=f"htl-{index + 1:03d}",
                name=name,
                country=country,
                resort=resort,
                country_city=f"{country}, {resort}",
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
                airport_code=AIRPORTS.get(country, ""),
                rooms=_rooms_for(country),
            ))
            index += 1
    return hotels


# ── Copy derived strictly from catalog facts ────────────────────────────────


def _km(meters: int) -> str:
    return f"{meters / 1000:.1f}"


def beach_text(hotel: Hotel) -> tuple[str, str]:
    d = hotel.distance_beach_m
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
    if Amenity.KIDS_CLUB in hotel.amenities or Amenity.WATERPARK in hotel.amenities:
        en.append(kids)
        ru.append(kids_ru)
    else:
        en.append(f"{hotel.stars}-star category in {hotel.resort}")
        ru.append(f"Категория {hotel.stars} зв., {hotel.resort}")
    return en[:3], ru[:3]


def cons(hotel: Hotel) -> tuple[list[str], list[str]]:
    en: list[str] = []
    ru: list[str] = []
    if hotel.distance_beach_m > 500:
        en.append("The beach is not within walking distance")
        ru.append("Пляж не в шаговой доступности")
    if hotel.distance_center_km >= 20:
        en.append(f"Far from the city centre (~{hotel.distance_center_km:g} km)")
        ru.append(f"Далеко от центра (~{hotel.distance_center_km:g} км)")
    if hotel.base_meal in ("BB", "RO") and len(en) < 2:
        en.append("Base rate includes breakfast only — upgrade the meal plan if needed")
        ru.append("В базовый тариф входят только завтраки — питание можно расширить")
    if not en:
        en.append("Popular property: book early for peak dates")
        ru.append("Популярный отель: на пиковые даты бронируйте заранее")
    return en[:2], ru[:2]


def summary(hotel: Hotel) -> tuple[str, str]:
    meal_en, meal_ru = MEAL_LABELS[hotel.base_meal]
    return (
        f"{hotel.name} is a {hotel.stars}-star property in {hotel.resort}; base rate: {meal_en.lower()}.",
        f"{hotel.name} — {hotel.stars} зв., {hotel.resort}; базовый тариф: {meal_ru.lower()}.",
    )


# ── Kazakh copy (same facts, same order as the EN/RU variants above) ─────────────────────────────────────────


def beach_text_kk(hotel: Hotel) -> str:
    d = hotel.distance_beach_m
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
    if Amenity.KIDS_CLUB in hotel.amenities or Amenity.WATERPARK in hotel.amenities:
        out.append(children_text_kk(hotel))
    else:
        out.append(f"{hotel.stars} жұлдызды санат, {RESORT_KK.get(hotel.resort, hotel.resort)}")
    return out[:3]


def cons_kk(hotel: Hotel) -> list[str]:
    out: list[str] = []
    if hotel.distance_beach_m > 500:
        out.append("Жағажай жаяу жететін қашықтықта емес")
    if hotel.distance_center_km >= 20:
        out.append(f"Орталықтан алыс (~{hotel.distance_center_km:g} км)")
    if hotel.base_meal in ("BB", "RO") and len(out) < 2:
        out.append("Негізгі тарифке тек таңғы ас кіреді — қажет болса тамақтануды кеңейтуге болады")
    if not out:
        out.append("Танымал қонақ үй: сұраныс жоғары күндерге алдын ала брондаған жөн")
    return out[:2]


def summary_kk(hotel: Hotel) -> str:
    resort = RESORT_KK.get(hotel.resort, hotel.resort)
    return f"{hotel.name} — {resort} курортындағы {hotel.stars} жұлдызды қонақ үй; негізгі тариф: {MEAL_LABELS_KK[hotel.base_meal].lower()}."
