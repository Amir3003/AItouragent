"""Raw Lanvek AI catalog data (illustrative demo catalog, not live inventory).

Prices are indicative package prices; see `pricing_engine.py` for how a final
quote is composed and `catalog.py` for how this data is turned into `Hotel`s.
"""

from __future__ import annotations

from schemas import Amenity

# ── Hotel photographs (Unsplash, free licence) ────────────────────────────────
# Every photo was reviewed by eye: resort pools, beach villas and sea-facing facades only (no gyms, office blocks
# or interiors as a cover). `HOTEL_PHOTO_IDS` is the approved list; tests refuse any other id.
def _photo(photo_id: str) -> str:
    return f"https://images.unsplash.com/photo-{photo_id}?auto=format&fit=crop&w=1200&h=800&q=80"


P = {
    "pool_sea": "1540541338287-41700207dee6",        # infinity pool above the sea, umbrellas
    "white_pool": "1564501049412-61c2a3083791",      # white luxury hotel with a blue pool
    "courtyard": "1535827841776-24afc1e255ac",       # palm courtyard with a pool
    "cliff_resort": "1561501900-3701fa6a0864",       # cliff-top resort at sunset
    "pool_deck": "1582719508461-905c673771fd",       # pool deck with umbrellas facing the sea
    "infinity_deck": "1584132967334-10e028bd69f7",   # infinity pool, wooden deck, palms
    "dusk_hotel": "1551882547-ff40c63fe5fa",         # white hotel with palms and a pool at dusk
    "cabana_pool": "1439130490301-25e322d88054",     # pool with cabanas and palms
    "palm_hotel": "1455587734955-081b22074882",      # white hotel building with palms
    "dusk_pool": "1506059612708-99d6c258160e",       # tropical pool at dusk
    "thatched": "1520250497591-112f2f40a3f4",        # pool and thatched-roof villas
    "villa_vn": "1596178065887-1198b6148b2b",        # reflecting pool between pavilions
    "villa_green": "1582610116397-edb318620f90",     # garden pool villa
    "villa_modern": "1582268611958-ebfd161ef9cf",    # modern villa with a pool
    "villa_white": "1602343168117-bb8ffe3e2e9f",     # modern white villa and pool
    "lodge_pool": "1566073771259-6a8506099945",      # timber lodge with a pool and loungers
    "evening_pool": "1571896349842-33c89424de2d",    # resort pool in the evening
    "sunset_cabanas": "1571003123894-1f0594d2b5d9",  # sunset cabanas by an infinity pool
    "night_pool": "1542314831-068cd1dbfeeb",         # resort pool at dusk
    "palm_resort": "1549294413-26f195200c16",        # beach resort with palms
    "villa_pool": "1512917774080-9991f1c4c750",      # modern villa and pool
    "lagoon_tower": "1568084680786-a84f91d1153c",    # resort tower over a lagoon pool
    "burj": "1518684079-3c830dcef090",               # Burj Al Arab from the sea
    "mv_villas": "1514282401047-d79a71a590e8",       # water villas, turquoise lagoon
    "mv_resort": "1573843981267-be1999ff37cd",       # overwater resort
    "mv_sandbank": "1499793983690-e29da59ef1c2",     # bungalow on a sandbank
    "mv_villa": "1540202404-a2f29016b523",           # single water villa
    "palm_beach": "1468413253725-0d5181091126",      # palm-fringed beach
}
HOTEL_PHOTO_IDS = frozenset(P.values())

# Cover photo for each hotel (unique within a country).
SPECIFIC_HOTEL_IMAGES = {
    "Rixos Premium Belek": _photo(P["pool_sea"]), "Maxx Royal Belek Golf Resort": _photo(P["white_pool"]),
    "Delphin Imperial Lara": _photo(P["courtyard"]), "Titanic Mardan Palace": _photo(P["cliff_resort"]),
    "Cullinan Belek Golf & Spa": _photo(P["pool_deck"]),
    "Rixos Premium Seagate": _photo(P["dusk_hotel"]), "Four Seasons Resort Sharm El Sheikh": _photo(P["cabana_pool"]),
    "Steigenberger ALDAU Beach Hotel": _photo(P["palm_hotel"]), "Baron Palms Resort": _photo(P["infinity_deck"]),
    "Albatros Laguna Vista Resort": _photo(P["dusk_pool"]),
    "Atlantis The Royal Dubai": _photo(P["lagoon_tower"]), "Burj Al Arab Jumeirah": _photo(P["burj"]),
    "One&Only Royal Mirage": _photo(P["sunset_cabanas"]), "Jumeirah Beach Hotel": _photo(P["villa_pool"]),
    "Address Beach Resort JBR": _photo(P["evening_pool"]),
    "Banyan Tree Phuket": _photo(P["thatched"]), "Amanpuri Phuket": _photo(P["villa_green"]),
    "Katathani Phuket Beach Resort": _photo(P["lodge_pool"]), "Centara Grand Beach Resort": _photo(P["palm_resort"]),
    "Rosewood Phuket": _photo(P["night_pool"]),
    "Soneva Fushi": _photo(P["mv_villas"]), "The Ritz-Carlton Maldives Fari Islands": _photo(P["mv_resort"]),
    "The Westin Maldives Miriandhoo": _photo(P["mv_sandbank"]), "Lily Beach Resort & Spa": _photo(P["mv_villa"]),
    "Kuramathi Maldives": _photo(P["palm_beach"]),
    "InterContinental Danang Sun Peninsula": _photo(P["villa_vn"]), "Four Seasons Resort The Nam Hai": _photo(P["thatched"]),
    "Furama Resort Danang": _photo(P["lagoon_tower"]), "Hyatt Regency Danang Resort & Spa": _photo(P["villa_modern"]),
    "Vinpearl Resort & Spa Da Nang": _photo(P["dusk_pool"]),
    "Paragraph Resort & Spa Shekvetili": _photo(P["white_pool"]), "Le Méridien Batumi": _photo(P["palm_hotel"]),
    "Radisson Blu Hotel Batumi": _photo(P["palm_resort"]), "Courtyard by Marriott Batumi": _photo(P["courtyard"]),
    "Georgia Palace Hotel & Spa Kobuleti": _photo(P["villa_white"]),
    "Cape Weligama Luxury Resort": _photo(P["cliff_resort"]), "Anantara Peace Haven Tangalle": _photo(P["pool_deck"]),
    "Taj Bentota Resort & Spa": _photo(P["infinity_deck"]), "Heritance Ahungalla": _photo(P["lodge_pool"]),
    "Cinnamon Bey Beruwala": _photo(P["evening_pool"]),
    "AYANA Resort Bali": _photo(P["pool_sea"]), "Bulgari Resort Bali": _photo(P["sunset_cabanas"]),
    "The Mulia Nusa Dua Bali": _photo(P["dusk_hotel"]), "Padma Resort Legian": _photo(P["cabana_pool"]),
    "Mandapa, a Ritz-Carlton Reserve": _photo(P["villa_green"]),
    "W Barcelona": _photo(P["villa_pool"]), "Hotel Arts Barcelona (Ritz-Carlton)": _photo(P["lagoon_tower"]),
    "Mandarin Oriental Barcelona": _photo(P["villa_white"]), "Iberostar Selection Paseo de Gracia": _photo(P["villa_modern"]),
    "Majestic Hotel & Spa Barcelona": _photo(P["dusk_hotel"]),
}

# Gallery pools: extra photos shown after the cover (same resort feel as the country).
HOTEL_IMAGES = {
    "Turkey": [_photo(P[k]) for k in ("pool_sea", "white_pool", "courtyard", "cliff_resort", "pool_deck", "infinity_deck", "palm_hotel", "evening_pool")],
    "Egypt": [_photo(P[k]) for k in ("dusk_hotel", "cabana_pool", "palm_hotel", "infinity_deck", "dusk_pool", "pool_sea", "pool_deck", "villa_modern")],
    "UAE": [_photo(P[k]) for k in ("lagoon_tower", "burj", "sunset_cabanas", "villa_pool", "evening_pool", "cabana_pool", "dusk_hotel", "pool_deck")],
    "Thailand": [_photo(P[k]) for k in ("thatched", "villa_green", "lodge_pool", "palm_resort", "night_pool", "dusk_pool", "infinity_deck", "villa_vn")],
    "Maldives": [_photo(P[k]) for k in ("mv_villas", "mv_resort", "mv_sandbank", "mv_villa", "palm_beach", "sunset_cabanas", "pool_deck", "infinity_deck")],
    "Vietnam": [_photo(P[k]) for k in ("villa_vn", "thatched", "lagoon_tower", "villa_modern", "dusk_pool", "villa_green", "infinity_deck", "palm_resort")],
    "Georgia": [_photo(P[k]) for k in ("white_pool", "palm_hotel", "palm_resort", "courtyard", "villa_white", "evening_pool", "pool_sea", "cliff_resort")],
    "Sri Lanka": [_photo(P[k]) for k in ("cliff_resort", "pool_deck", "infinity_deck", "lodge_pool", "evening_pool", "villa_green", "palm_beach", "thatched")],
    "Indonesia": [_photo(P[k]) for k in ("pool_sea", "sunset_cabanas", "dusk_hotel", "cabana_pool", "villa_green", "thatched", "villa_vn", "infinity_deck")],
    "Spain": [_photo(P[k]) for k in ("villa_pool", "lagoon_tower", "villa_white", "villa_modern", "dusk_hotel", "white_pool", "pool_sea", "courtyard")],
}

# ── Professional room images (actual hotel interiors) ─────────────────────────
ROOM_IMAGES = [
    # Luxury hotel bedroom interiors
    "https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1000&q=80",
    "https://images.unsplash.com/photo-1571508601891-ca5e7a713859?auto=format&fit=crop&w=1000&q=80",
    "https://images.unsplash.com/photo-1611892440504-42a792e24d32?auto=format&fit=crop&w=1000&q=80",
    "https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1000&q=80",
    "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1000&q=80",
    "https://images.unsplash.com/photo-1595576508898-0ad5c879a061?auto=format&fit=crop&w=1000&q=80",
]

# ── TourVisor-standard room archetypes ────────────────────────────────────────
# (name, description, bed_type, sqm, capacity, price_multiplier)
DESTINATION_ROOM_ARCHETYPES = {
    "Beach": [
        (
            "Standard Room",
            "Стандартный номер с видом на сад или территорию отеля. Кондиционер, ванная комната, балкон.",
            "1 King Bed или 2 Twin Beds",
            28, "1–2 Гостя", 0.0,
        ),
        (
            "Superior Sea View",
            "Улучшенный номер с прямым или частичным видом на море, балконом и ванной комнатой.",
            "1 King Bed (180x200)",
            38, "1–2 Гостя", 0.15,
        ),
        (
            "Family Suite",
            "Семейный двухкомнатный номер: 2 спальни, 2 ванные комнаты, балкон, детский набор.",
            "1 King Bed + 2 Twin Beds",
            65, "2–4 Гостя", 0.35,
        ),
        (
            "Junior Suite Sea View",
            "Просторный полулюкс с отдельной гостиной зоной и панорамным балконом с видом на море.",
            "1 King Bed (200x200)",
            75, "1–3 Гостя", 0.55,
        ),
    ],
    "Island": [
        (
            "Beach Bungalow",
            "Пляжное бунгало в окружении пальм с прямым выходом к песчаному пляжу и лагуне.",
            "1 King Bed (200x200)",
            65, "1–2 Гостя", 0.0,
        ),
        (
            "Overwater Villa",
            "Вилла на сваях над бирюзовой лагуной с собственной террасой для загара и спуском в воду.",
            "1 King Bed (200x200)",
            90, "1–2 Гостя", 0.25,
        ),
        (
            "Two-Bedroom Beach Villa",
            "Просторная пляжная вилла с 2 спальнями, открытой террасой и выходом на пляж.",
            "1 King Bed + 2 Twin Beds",
            160, "2–4 Гостя", 0.55,
        ),
        (
            "Presidential Lagoon Pavilion",
            "Премиальный водный павильон над лагуной с просторной террасой и панорамными видами.",
            "1 Super King Bed (220x220)",
            240, "До 4 Гостей", 0.90,
        ),
    ],
    "LuxuryCity": [
        (
            "Superior City View",
            "Улучшенный номер с видом на город. Кондиционер, рабочий стол, сейф, ванная комната.",
            "1 King Bed (180x200)",
            35, "1–2 Гостя", 0.0,
        ),
        (
            "Deluxe Sea View",
            "Делюкс с панорамным видом на море или залив, балконом и отдельной ванной.",
            "1 King Bed (200x200)",
            48, "1–2 Гостя", 0.20,
        ),
        (
            "Family Two-Bedroom Suite",
            "Семейный люкс с 2 отдельными спальнями, гостиной зоной и 2 ванными комнатами.",
            "1 King Bed + 2 Twin Beds",
            95, "2–4 Гостя", 0.42,
        ),
        (
            "Executive Suite",
            "Представительский люкс с панорамным видом, просторной гостиной и доступом в лаунж.",
            "1 King Bed (200x200)",
            120, "1–3 Гостя", 0.80,
        ),
    ],
}

CLEAN_AMENITIES_BY_TIER = {
    0: (
        ["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Фен", "Ванна / душ", "ТВ", "Набор для чая/кофе", "Балкон / терраса"],
        ["Мини-бар (платно)"],
        [],
    ),
    1: (
        ["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Фен", "Ванна / душ", "ТВ", "Набор для чая/кофе", "Балкон с видом на море", "Халаты и тапочки", "Гарантированный вид на море"],
        ["Мини-бар (платно)"],
        [],
    ),
    2: (
        ["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Две раздельные спальни", "Две ванные комнаты", "Детские стульчики / кроватка", "Фен", "ТВ", "Балкон / терраса", "Детский клуб без доплат"],
        ["Мини-бар (платно)"],
        [],
    ),
    3: (
        ["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Гостиная зона", "Панорамный балкон", "Ванна и тропический душ", "Халаты и тапочки", "Кофемашина", "ТВ", "Приоритетное заселение", "Поздний выезд (при наличии)"],
        ["Мини-бар (платно)"],
        [],
    ),
}

# ── Per-hotel geo-metrics (distance_beach_m, distance_center_km) ───────────────
# distance_beach_m = 0 means beachfront / 1st line; positive values in metres.
# distance_center_km = driving distance to nearest resort/city centre.
HOTEL_GEO: dict[str, tuple] = {
    # Turkey
    "Rixos Premium Belek":           (0,    12.0),
    "Maxx Royal Belek Golf Resort":  (0,    14.0),
    "Delphin Imperial Lara":         (0,     8.5),
    "Titanic Mardan Palace":         (50,    9.0),
    "Cullinan Belek Golf & Spa":     (0,    13.5),
    # Egypt
    "Rixos Premium Seagate":         (0,    12.0),
    "Four Seasons Resort Sharm El Sheikh": (80, 6.0),
    "Steigenberger ALDAU Beach Hotel": (100, 10.0),
    "Baron Palms Resort":            (120,  11.5),
    "Albatros Laguna Vista Resort":  (200,  14.0),
    # UAE
    "Atlantis The Royal Dubai":      (0,    22.0),
    "Burj Al Arab Jumeirah":         (0,    18.0),
    "One&Only Royal Mirage":         (0,    25.0),
    "Jumeirah Beach Hotel":          (0,    17.0),
    "Address Beach Resort JBR":      (0,    15.0),
    # Thailand
    "Banyan Tree Phuket":            (0,    18.0),
    "Amanpuri Phuket":               (0,    20.0),
    "Katathani Phuket Beach Resort": (0,    22.0),
    "Centara Grand Beach Resort":    (0,    19.5),
    "Rosewood Phuket":               (80,   21.0),
    # Maldives
    "Soneva Fushi":                  (0,     0.5),
    "The Ritz-Carlton Maldives Fari Islands": (0, 0.3),
    "The Westin Maldives Miriandhoo": (0,    0.2),
    "Lily Beach Resort & Spa":       (0,     0.4),
    "Kuramathi Maldives":            (0,     0.6),
    # Vietnam
    "InterContinental Danang Sun Peninsula": (0, 10.0),
    "Four Seasons Resort The Nam Hai": (0,   16.0),
    "Furama Resort Danang":          (0,     7.0),
    "Hyatt Regency Danang Resort & Spa": (0, 8.5),
    "Vinpearl Resort & Spa Da Nang": (100,  12.0),
    # Georgia
    "Paragraph Resort & Spa Shekvetili": (0, 45.0),
    "Le Méridien Batumi":            (0,     1.5),
    "Radisson Blu Hotel Batumi":     (150,   2.0),
    "Courtyard by Marriott Batumi":  (200,   2.5),
    "Georgia Palace Hotel & Spa Kobuleti": (0, 60.0),
    # Sri Lanka
    "Cape Weligama Luxury Resort":   (0,     3.0),
    "Anantara Peace Haven Tangalle": (0,     4.0),
    "Taj Bentota Resort & Spa":      (0,     2.5),
    "Heritance Ahungalla":           (0,     3.5),
    "Cinnamon Bey Beruwala":         (50,    2.0),
    # Indonesia
    "AYANA Resort Bali":             (0,    15.0),
    "Bulgari Resort Bali":           (0,    12.0),
    "The Mulia Nusa Dua Bali":       (0,    14.0),
    "Padma Resort Legian":           (0,     7.5),
    "Mandapa, a Ritz-Carlton Reserve": (0,  25.0),
    # Spain
    "W Barcelona":                   (0,     5.0),
    "Hotel Arts Barcelona (Ritz-Carlton)": (0, 4.5),
    "Mandarin Oriental Barcelona":   (2000,  1.0),
    "Iberostar Selection Paseo de Gracia": (2500, 1.5),
    "Majestic Hotel & Spa Barcelona": (1800, 1.0),
}

CATALOG_DATA = [
    {
        "country": "Turkey", "resort": "Antalya / Belek", "meal": "AI",
        "hotels": [
            ("Rixos Premium Belek", 5, 950000, 4.9, 1420, [Amenity.PRIVATE_BEACH, Amenity.WATERPARK, Amenity.KIDS_CLUB, Amenity.ALL_INCLUSIVE]),
            ("Maxx Royal Belek Golf Resort", 5, 1480000, 5.0, 980, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE, Amenity.ALL_INCLUSIVE]),
            ("Delphin Imperial Lara", 5, 890000, 4.8, 1640, [Amenity.WATERPARK, Amenity.KIDS_CLUB, Amenity.ALL_INCLUSIVE]),
            ("Titanic Mardan Palace", 5, 1150000, 4.9, 1220, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE, Amenity.ALL_INCLUSIVE]),
            ("Cullinan Belek Golf & Spa", 5, 1390000, 4.9, 840, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE, Amenity.ALL_INCLUSIVE]),
        ],
    },
    {
        "country": "Egypt", "resort": "Sharm El Sheikh", "meal": "AI",
        "hotels": [
            ("Rixos Premium Seagate", 5, 980000, 4.9, 1890, [Amenity.PRIVATE_BEACH, Amenity.WATERPARK, Amenity.ALL_INCLUSIVE]),
            ("Four Seasons Resort Sharm El Sheikh", 5, 1680000, 5.0, 920, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Steigenberger ALDAU Beach Hotel", 5, 820000, 4.8, 1530, [Amenity.KIDS_CLUB, Amenity.ALL_INCLUSIVE]),
            ("Baron Palms Resort", 5, 870000, 4.7, 1120, [Amenity.PRIVATE_BEACH, Amenity.ALL_INCLUSIVE]),
            ("Albatros Laguna Vista Resort", 4, 690000, 4.6, 1780, [Amenity.WATERPARK, Amenity.ALL_INCLUSIVE]),
        ],
    },
    {
        "country": "UAE", "resort": "Dubai", "meal": "BB",
        "hotels": [
            ("Atlantis The Royal Dubai", 5, 2450000, 5.0, 1940, [Amenity.FIRST_LINE, Amenity.WATERPARK, Amenity.PRIVATE_BEACH]),
            ("Burj Al Arab Jumeirah", 5, 3200000, 5.0, 860, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("One&Only Royal Mirage", 5, 2150000, 4.9, 940, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Jumeirah Beach Hotel", 5, 1680000, 4.8, 1830, [Amenity.FIRST_LINE, Amenity.WATERPARK, Amenity.KIDS_CLUB]),
            ("Address Beach Resort JBR", 5, 1790000, 4.9, 1420, [Amenity.FIRST_LINE, Amenity.SANDY_BEACH]),
        ],
    },
    {
        "country": "Thailand", "resort": "Phuket", "meal": "BB",
        "hotels": [
            ("Banyan Tree Phuket", 5, 1780000, 4.9, 870, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Amanpuri Phuket", 5, 2890000, 5.0, 620, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Katathani Phuket Beach Resort", 5, 980000, 4.8, 1760, [Amenity.FIRST_LINE, Amenity.KIDS_CLUB, Amenity.SANDY_BEACH]),
            ("Centara Grand Beach Resort", 5, 920000, 4.7, 1430, [Amenity.FIRST_LINE, Amenity.WATERPARK]),
            ("Rosewood Phuket", 5, 2350000, 4.9, 710, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
        ],
    },
    {
        "country": "Maldives", "resort": "North Malé Atoll", "meal": "AI",
        "hotels": [
            ("Soneva Fushi", 5, 2950000, 5.0, 780, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE, Amenity.ALL_INCLUSIVE]),
            ("The Ritz-Carlton Maldives Fari Islands", 5, 3450000, 5.0, 640, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("The Westin Maldives Miriandhoo", 5, 2140000, 4.9, 890, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE, Amenity.ALL_INCLUSIVE]),
            ("Lily Beach Resort & Spa", 5, 1890000, 4.8, 1140, [Amenity.WATERPARK, Amenity.ALL_INCLUSIVE]),
            ("Kuramathi Maldives", 4, 1580000, 4.7, 1620, [Amenity.FIRST_LINE, Amenity.ALL_INCLUSIVE]),
        ],
    },
    {
        "country": "Vietnam", "resort": "Da Nang", "meal": "BB",
        "hotels": [
            ("InterContinental Danang Sun Peninsula", 5, 1980000, 5.0, 960, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Four Seasons Resort The Nam Hai", 5, 2400000, 5.0, 740, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Furama Resort Danang", 5, 890000, 4.7, 1380, [Amenity.FIRST_LINE, Amenity.KIDS_CLUB]),
            ("Hyatt Regency Danang Resort & Spa", 5, 1150000, 4.8, 1460, [Amenity.FIRST_LINE, Amenity.WATERPARK]),
            ("Vinpearl Resort & Spa Da Nang", 5, 820000, 4.7, 1190, [Amenity.WATERPARK, Amenity.ALL_INCLUSIVE]),
        ],
    },
    {
        "country": "Georgia", "resort": "Batumi & Black Sea", "meal": "BB",
        "hotels": [
            ("Paragraph Resort & Spa Shekvetili", 5, 1080000, 4.9, 1310, [Amenity.FIRST_LINE, Amenity.WATERPARK, Amenity.KIDS_CLUB]),
            ("Le Méridien Batumi", 5, 980000, 4.8, 1150, [Amenity.FIRST_LINE, Amenity.SANDY_BEACH]),
            ("Radisson Blu Hotel Batumi", 5, 890000, 4.8, 1420, [Amenity.FIRST_LINE, Amenity.SANDY_BEACH]),
            ("Courtyard by Marriott Batumi", 4, 760000, 4.6, 980, [Amenity.SANDY_BEACH]),
            ("Georgia Palace Hotel & Spa Kobuleti", 5, 850000, 4.7, 890, [Amenity.PRIVATE_BEACH, Amenity.KIDS_CLUB]),
        ],
    },
    {
        "country": "Sri Lanka", "resort": "Bentota & Galle", "meal": "BB",
        "hotels": [
            ("Cape Weligama Luxury Resort", 5, 1680000, 4.9, 680, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Anantara Peace Haven Tangalle", 5, 1480000, 4.9, 920, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Taj Bentota Resort & Spa", 5, 980000, 4.8, 1320, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Heritance Ahungalla", 5, 1050000, 4.8, 980, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Cinnamon Bey Beruwala", 5, 890000, 4.7, 1260, [Amenity.WATERPARK, Amenity.ALL_INCLUSIVE]),
        ],
    },
    {
        "country": "Indonesia", "resort": "Bali", "meal": "BB",
        "hotels": [
            ("AYANA Resort Bali", 5, 1720000, 5.0, 1850, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Bulgari Resort Bali", 5, 3100000, 5.0, 630, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("The Mulia Nusa Dua Bali", 5, 1580000, 4.9, 1420, [Amenity.FIRST_LINE, Amenity.SANDY_BEACH]),
            ("Padma Resort Legian", 5, 1240000, 4.8, 1680, [Amenity.WATERPARK, Amenity.KIDS_CLUB]),
            ("Mandapa, a Ritz-Carlton Reserve", 5, 2750000, 5.0, 580, [Amenity.PRIVATE_BEACH]),
        ],
    },
    {
        "country": "Spain", "resort": "Barcelona Coast", "meal": "BB",
        "hotels": [
            ("W Barcelona", 5, 1780000, 4.9, 2140, [Amenity.FIRST_LINE, Amenity.SANDY_BEACH]),
            ("Hotel Arts Barcelona (Ritz-Carlton)", 5, 1920000, 4.9, 1680, [Amenity.PRIVATE_BEACH, Amenity.FIRST_LINE]),
            ("Mandarin Oriental Barcelona", 5, 2350000, 5.0, 890, [Amenity.FIRST_LINE]),
            ("Iberostar Selection Paseo de Gracia", 4, 1050000, 4.7, 1320, [Amenity.ALL_INCLUSIVE]),
            ("Majestic Hotel & Spa Barcelona", 5, 1620000, 4.8, 1470, [Amenity.FIRST_LINE]),
        ],
    },
]


# ── Expansion: Argentina + 9 European countries (+50 hotels; ids continue after htl-050) ─────────────────────
# Sentinel for city hotels with no sea at all: distance_beach_m = NO_BEACH_M means "no beach in the city" (0 would mean
# beachfront). Text, scoring and the UI treat it as "not a beach destination".
NO_BEACH_M = 100_000

_A = Amenity

NEW_GROUPS = [
    {
        "country": "Argentina", "resort": "Buenos Aires", "meal": "BB",
        "hotels": [
            ("Alvear Palace Hotel", 5, 2350000, 4.9, 1450, []),
            ("NH Collection Buenos Aires Centro Histórico", 5, 980000, 4.6, 1180, []),
            ("Panamericano Buenos Aires Hotel", 4, 560000, 4.4, 2050, []),
            ("Mercure Iguazu Hotel Iru", 4, 640000, 4.4, 1240, []),
            ("Gran Meliá Iguazú", 5, 1850000, 4.7, 1980, [_A.KIDS_CLUB]),
        ],
    },
    {
        "country": "Spain", "resort": "Costa Brava", "meal": "BB",
        "hotels": [
            ("Hostal de la Gavina", 5, 2050000, 4.8, 640, []),
            ("Hotel Aigua Blava", 4, 890000, 4.5, 1180, []),
            ("Gran Hotel Reymar", 4, 780000, 4.4, 2140, []),
            ("Hotel Santa Marta", 4, 720000, 4.3, 3260, []),
            ("Rosamar & Spa", 4, 690000, 4.2, 2860, [_A.KIDS_CLUB]),
        ],
    },
    {
        "country": "Italy", "resort": "Rome", "meal": "BB",
        "hotels": [
            ("Hotel de Russie", 5, 2650000, 4.8, 1890, []),
            ("Hotel Artemide", 4, 880000, 4.6, 2210, []),
            ("Hotel Quirinale", 4, 760000, 4.3, 2340, []),
            ("Grand Hotel Rimini", 5, 1380000, 4.6, 1760, [_A.SANDY_BEACH]),
            ("Hotel Ambasciatori", 4, 640000, 4.3, 1530, [_A.SANDY_BEACH]),
        ],
    },
    {
        "country": "France", "resort": "Paris", "meal": "BB",
        "hotels": [
            ("Le Meurice", 5, 3600000, 4.9, 1450, []),
            ("Mercure Paris Centre Tour Eiffel", 4, 1050000, 4.3, 3980, []),
            ("ibis Paris Tour Eiffel Cambronne 15ème", 3, 640000, 4.1, 5230, []),
            ("Hôtel Negresco", 5, 2150000, 4.6, 2140, [_A.FIRST_LINE]),
            ("Westminster Hôtel & Spa Nice", 4, 1120000, 4.5, 1310, [_A.FIRST_LINE]),
        ],
    },
    {
        "country": "Greece", "resort": "Crete", "meal": "BB",
        "hotels": [
            ("Blue Palace, a Luxury Collection Resort", 5, 2950000, 4.9, 1120, [_A.FIRST_LINE]),
            ("Creta Maris Beach Resort", 5, 1320000, 4.5, 4280, [_A.FIRST_LINE, _A.KIDS_CLUB, _A.ALL_INCLUSIVE]),
            ("Mitsis Rinela Beach Resort & Spa", 5, 1280000, 4.4, 3120, [_A.FIRST_LINE, _A.SANDY_BEACH, _A.KIDS_CLUB, _A.ALL_INCLUSIVE]),
            ("Rodos Palace", 5, 1090000, 4.4, 4650, [_A.KIDS_CLUB]),
            ("Sun Beach Resort Complex", 4, 640000, 4.2, 2580, [_A.KIDS_CLUB]),
        ],
    },
    {
        "country": "Czechia", "resort": "Prague", "meal": "BB",
        "hotels": [
            ("Augustine, a Luxury Collection Hotel", 5, 1750000, 4.8, 1410, []),
            ("Hotel Paris Prague", 4, 760000, 4.5, 3280, []),
            ("Hotel Kings Court", 4, 700000, 4.5, 3560, []),
            ("Century Old Town Prague - MGallery", 4, 840000, 4.5, 2660, []),
            ("Hotel Axa", 3, 380000, 4.0, 3980, []),
        ],
    },
    {
        "country": "Hungary", "resort": "Budapest", "meal": "BB",
        "hotels": [
            ("Corinthia Budapest", 5, 1450000, 4.6, 3720, []),
            ("InterContinental Budapest", 5, 1550000, 4.5, 2710, []),
            ("Mercure Budapest Korona", 4, 560000, 4.3, 3120, []),
            ("Ensana Grand Margaret Island", 4, 590000, 4.3, 2410, []),
            ("Medosz Hotel", 3, 400000, 4.0, 1210, []),
        ],
    },
    {
        "country": "Cyprus", "resort": "Ayia Napa", "meal": "BB",
        "hotels": [
            ("Nissi Beach Resort", 4, 920000, 4.4, 4050, [_A.FIRST_LINE, _A.SANDY_BEACH]),
            ("Adams Beach Hotel", 5, 1420000, 4.5, 2870, [_A.FIRST_LINE, _A.KIDS_CLUB, _A.ALL_INCLUSIVE]),
            ("Amathus Beach Hotel Limassol", 5, 1380000, 4.6, 2480, [_A.FIRST_LINE, _A.KIDS_CLUB]),
            ("Parklane, a Luxury Collection Resort & Spa, Limassol", 5, 1720000, 4.7, 2150, [_A.FIRST_LINE]),
            ("Four Seasons Hotel Limassol", 5, 2350000, 4.8, 1470, [_A.FIRST_LINE, _A.KIDS_CLUB]),
        ],
    },
    {
        "country": "Germany", "resort": "Munich", "meal": "BB",
        "hotels": [
            ("Bayerischer Hof", 5, 2150000, 4.7, 2380, []),
            ("Hilton Munich City", 4, 880000, 4.4, 3260, []),
            ("Motel One München-Sendlinger Tor", 3, 520000, 4.3, 5610, []),
            ("Hotel Adlon Kempinski Berlin", 5, 2650000, 4.7, 2150, []),
            ("Hotel Indigo Berlin - Ku'damm", 4, 780000, 4.4, 1620, []),
        ],
    },
    {
        "country": "Austria", "resort": "Vienna", "meal": "BB",
        "hotels": [
            ("Hotel Sacher Wien", 5, 2350000, 4.7, 2560, []),
            ("Hotel Imperial, a Luxury Collection Hotel", 5, 2450000, 4.8, 2230, []),
            ("Hotel Regina Wien", 4, 760000, 4.4, 1560, []),
            ("Hotel Stefanie", 4, 720000, 4.3, 2740, []),
            ("Motel One Wien-Staatsoper", 3, 520000, 4.4, 4120, []),
        ],
    },
    {
        "country": "Montenegro", "resort": "Budva", "meal": "BB",
        "hotels": [
            ("Avala Resort & Villas", 4, 780000, 4.6, 1850, []),
            ("Splendid Conference & Spa Resort", 5, 1250000, 4.6, 3760, [_A.FIRST_LINE, _A.KIDS_CLUB]),
            ("Iberostar Bellevue", 4, 990000, 4.4, 2640, [_A.KIDS_CLUB, _A.ALL_INCLUSIVE]),
            ("Hotel Astoria Budva", 4, 520000, 4.3, 1420, []),
            ("Huma Kotor Bay Hotel & Villas", 5, 1450000, 4.8, 640, [_A.FIRST_LINE]),
        ],
    },
    {
        "country": "Vietnam", "resort": "Phu Quoc", "meal": "BB",
        "hotels": [
            ("Vinpearl Resort & Spa Phu Quoc", 5, 880000, 4.6, 2910, [_A.FIRST_LINE, _A.KIDS_CLUB, _A.WATERPARK, _A.ALL_INCLUSIVE]),
            ("InterContinental Phu Quoc Long Beach Resort", 5, 1650000, 4.8, 2310, [_A.FIRST_LINE, _A.SANDY_BEACH, _A.KIDS_CLUB]),
            ("JW Marriott Phu Quoc Emerald Bay Resort & Spa", 5, 1950000, 4.8, 2560, [_A.FIRST_LINE, _A.SANDY_BEACH, _A.KIDS_CLUB]),
            ("Novotel Phu Quoc Resort", 4, 540000, 4.4, 2980, [_A.FIRST_LINE, _A.KIDS_CLUB]),
            ("Sol by Meliá Phu Quoc", 4, 560000, 4.5, 1880, [_A.FIRST_LINE, _A.KIDS_CLUB]),
        ],
    },
]
CATALOG_DATA.extend(NEW_GROUPS)

# Per-hotel overrides for the groups above: resort (city), airport, board, room archetype, geo, tags.
# geo = (distance_beach_m, distance_center_km)
_CITY, _RESORT = "City", "Beach"
_T_CITY_SCH = ["центр города", "экскурсии", "виза Шенген"]
HOTEL_OPTS: dict[str, dict] = {
    # Argentina — visa-free for citizens of Kazakhstan up to 30 days
    "Alvear Palace Hotel": dict(resort="Buenos Aires", airport="EZE", rooms=_CITY, geo=(NO_BEACH_M, 3.0),
                                tags=["роскошный отдых", "романтика", "центр города", "экскурсии", "безвиз до 30 дней", "тур по городу"]),
    "NH Collection Buenos Aires Centro Histórico": dict(resort="Buenos Aires", airport="EZE", rooms=_CITY, geo=(NO_BEACH_M, 0.8),
                                tags=["центр города", "экскурсии", "танго", "безвиз до 30 дней"]),
    "Panamericano Buenos Aires Hotel": dict(resort="Buenos Aires", airport="EZE", rooms=_CITY, geo=(NO_BEACH_M, 0.5),
                                tags=["центр города", "экскурсии", "танго", "безвиз до 30 дней", "бюджетнее"]),
    "Mercure Iguazu Hotel Iru": dict(resort="Iguazu", airport="IGR", rooms=_CITY, geo=(NO_BEACH_M, 4.0),
                                tags=["водопады Игуасу", "экскурсии", "природа", "безвиз до 30 дней"]),
    "Gran Meliá Iguazú": dict(resort="Iguazu", airport="IGR", rooms=_CITY, geo=(NO_BEACH_M, 18.0),
                                tags=["водопады Игуасу", "природа", "спа", "семейный", "безвиз до 30 дней", "роскошный отдых"]),
    # Spain · Costa Brava
    "Hostal de la Gavina": dict(resort="Costa Brava", airport="BCN", rooms=_RESORT, geo=(60, 2.0),
                                tags=["пляжный отдых", "романтика", "спа", "виза Шенген", "тихий курорт"]),
    "Hotel Aigua Blava": dict(resort="Costa Brava", airport="BCN", rooms=_RESORT, geo=(80, 3.0),
                                tags=["пляжный отдых", "тихий курорт", "семейный", "виза Шенген"]),
    "Gran Hotel Reymar": dict(resort="Costa Brava", airport="BCN", rooms=_RESORT, geo=(50, 0.7),
                                tags=["пляжный отдых", "спа", "экскурсии", "виза Шенген"]),
    "Hotel Santa Marta": dict(resort="Costa Brava", airport="BCN", rooms=_RESORT, geo=(150, 1.5),
                                tags=["пляжный отдых", "семейный", "виза Шенген"]),
    "Rosamar & Spa": dict(resort="Costa Brava", airport="BCN", rooms=_RESORT, geo=(200, 1.0), meal="HB",
                                tags=["пляжный отдых", "семейный", "спа", "виза Шенген"]),
    # Italy
    "Hotel de Russie": dict(resort="Rome", airport="FCO", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "романтика", "спа", "экскурсии", "виза Шенген"]),
    "Hotel Artemide": dict(resort="Rome", airport="FCO", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "экскурсии", "виза Шенген"]),
    "Hotel Quirinale": dict(resort="Rome", airport="FCO", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "экскурсии", "виза Шенген", "бюджетнее"]),
    "Grand Hotel Rimini": dict(resort="Rimini", airport="RMI", rooms=_RESORT, geo=(150, 1.0),
                                tags=["пляжный отдых", "романтика", "экскурсии", "виза Шенген"]),
    "Hotel Ambasciatori": dict(resort="Rimini", airport="RMI", rooms=_RESORT, geo=(30, 2.5),
                                tags=["пляжный отдых", "семейный", "виза Шенген"]),
    # France
    "Le Meurice": dict(resort="Paris", airport="CDG", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "роскошный отдых", "романтика", "экскурсии", "виза Шенген"]),
    "Mercure Paris Centre Tour Eiffel": dict(resort="Paris", airport="CDG", rooms=_CITY, geo=(NO_BEACH_M, 3.5),
                                tags=["экскурсии", "виза Шенген", "Эйфелева башня"]),
    "ibis Paris Tour Eiffel Cambronne 15ème": dict(resort="Paris", airport="CDG", rooms=_CITY, geo=(NO_BEACH_M, 4.0),
                                tags=["экскурсии", "виза Шенген", "бюджетнее", "Эйфелева башня"]),
    "Hôtel Negresco": dict(resort="Nice", airport="NCE", rooms=_RESORT, geo=(50, 1.5),
                                tags=["пляжный отдых", "романтика", "Лазурный берег", "виза Шенген"]),
    "Westminster Hôtel & Spa Nice": dict(resort="Nice", airport="NCE", rooms=_RESORT, geo=(30, 1.5),
                                tags=["пляжный отдых", "спа", "Лазурный берег", "виза Шенген"]),
    # Greece
    "Blue Palace, a Luxury Collection Resort": dict(resort="Crete", airport="HER", rooms=_RESORT, geo=(50, 4.0),
                                tags=["пляжный отдых", "романтика", "роскошный отдых", "виза Шенген"]),
    "Creta Maris Beach Resort": dict(resort="Crete", airport="HER", rooms=_RESORT, geo=(0, 2.0), meal="AI",
                                tags=["пляжный отдых", "всё включено", "семейный", "виза Шенген"]),
    "Mitsis Rinela Beach Resort & Spa": dict(resort="Crete", airport="HER", rooms=_RESORT, geo=(0, 9.0), meal="AI",
                                tags=["пляжный отдых", "всё включено", "семейный", "спа", "виза Шенген"]),
    "Rodos Palace": dict(resort="Rhodes", airport="RHO", rooms=_RESORT, geo=(100, 5.0), meal="HB",
                                tags=["пляжный отдых", "семейный", "виза Шенген"]),
    "Sun Beach Resort Complex": dict(resort="Rhodes", airport="RHO", rooms=_RESORT, geo=(50, 8.0),
                                tags=["пляжный отдых", "семейный", "виза Шенген", "бюджетнее"]),
    # Czechia
    "Augustine, a Luxury Collection Hotel": dict(resort="Prague", airport="PRG", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "романтика", "экскурсии", "виза Шенген"]),
    "Hotel Paris Prague": dict(resort="Prague", airport="PRG", rooms=_CITY, geo=(NO_BEACH_M, 0.6),
                                tags=["центр города", "экскурсии", "виза Шенген"]),
    "Hotel Kings Court": dict(resort="Prague", airport="PRG", rooms=_CITY, geo=(NO_BEACH_M, 0.5),
                                tags=["центр города", "экскурсии", "виза Шенген"]),
    "Century Old Town Prague - MGallery": dict(resort="Prague", airport="PRG", rooms=_CITY, geo=(NO_BEACH_M, 0.6),
                                tags=["центр города", "экскурсии", "виза Шенген", "романтика"]),
    "Hotel Axa": dict(resort="Prague", airport="PRG", rooms=_CITY, geo=(NO_BEACH_M, 0.9),
                                tags=["центр города", "экскурсии", "виза Шенген", "бюджетнее"]),
    # Hungary
    "Corinthia Budapest": dict(resort="Budapest", airport="BUD", rooms=_CITY, geo=(NO_BEACH_M, 2.0),
                                tags=["спа", "термальные ванны", "центр города", "экскурсии", "виза Шенген"]),
    "InterContinental Budapest": dict(resort="Budapest", airport="BUD", rooms=_CITY, geo=(NO_BEACH_M, 0.5),
                                tags=["центр города", "экскурсии", "романтика", "виза Шенген"]),
    "Mercure Budapest Korona": dict(resort="Budapest", airport="BUD", rooms=_CITY, geo=(NO_BEACH_M, 0.8),
                                tags=["центр города", "экскурсии", "виза Шенген"]),
    "Ensana Grand Margaret Island": dict(resort="Budapest", airport="BUD", rooms=_CITY, geo=(NO_BEACH_M, 3.5),
                                tags=["спа", "термальные ванны", "тихий курорт", "виза Шенген"]),
    "Medosz Hotel": dict(resort="Budapest", airport="BUD", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "экскурсии", "виза Шенген", "бюджетнее"]),
    # Cyprus (a visa or Pro-Visa is needed for Kazakhstan citizens)
    "Nissi Beach Resort": dict(resort="Ayia Napa", airport="LCA", rooms=_RESORT, geo=(0, 2.5),
                                tags=["пляжный отдых", "семейный", "молодёжный", "виза на Кипр"]),
    "Adams Beach Hotel": dict(resort="Ayia Napa", airport="LCA", rooms=_RESORT, geo=(0, 1.5), meal="AI",
                                tags=["пляжный отдых", "всё включено", "семейный", "спа", "виза на Кипр"]),
    "Amathus Beach Hotel Limassol": dict(resort="Limassol", airport="LCA", rooms=_RESORT, geo=(0, 8.0), meal="HB",
                                tags=["пляжный отдых", "семейный", "виза на Кипр"]),
    "Parklane, a Luxury Collection Resort & Spa, Limassol": dict(resort="Limassol", airport="LCA", rooms=_RESORT, geo=(30, 8.0),
                                tags=["пляжный отдых", "романтика", "спа", "роскошный отдых", "виза на Кипр"]),
    "Four Seasons Hotel Limassol": dict(resort="Limassol", airport="LCA", rooms=_RESORT, geo=(0, 3.0),
                                tags=["пляжный отдых", "семейный", "роскошный отдых", "виза на Кипр"]),
    # Germany
    "Bayerischer Hof": dict(resort="Munich", airport="MUC", rooms=_CITY, geo=(NO_BEACH_M, 0.5),
                                tags=["центр города", "спа", "экскурсии", "виза Шенген"]),
    "Hilton Munich City": dict(resort="Munich", airport="MUC", rooms=_CITY, geo=(NO_BEACH_M, 2.0),
                                tags=["экскурсии", "виза Шенген", "деловой"]),
    "Motel One München-Sendlinger Tor": dict(resort="Munich", airport="MUC", rooms=_CITY, geo=(NO_BEACH_M, 0.7),
                                tags=["центр города", "экскурсии", "виза Шенген", "бюджетнее"]),
    "Hotel Adlon Kempinski Berlin": dict(resort="Berlin", airport="BER", rooms=_CITY, geo=(NO_BEACH_M, 0.5),
                                tags=["центр города", "роскошный отдых", "спа", "экскурсии", "виза Шенген"]),
    "Hotel Indigo Berlin - Ku'damm": dict(resort="Berlin", airport="BER", rooms=_CITY, geo=(NO_BEACH_M, 5.0),
                                tags=["экскурсии", "шопинг", "виза Шенген"]),
    # Austria
    "Hotel Sacher Wien": dict(resort="Vienna", airport="VIE", rooms=_CITY, geo=(NO_BEACH_M, 0.3),
                                tags=["центр города", "романтика", "экскурсии", "виза Шенген", "роскошный отдых"]),
    "Hotel Imperial, a Luxury Collection Hotel": dict(resort="Vienna", airport="VIE", rooms=_CITY, geo=(NO_BEACH_M, 1.0),
                                tags=["центр города", "романтика", "экскурсии", "виза Шенген", "роскошный отдых"]),
    "Hotel Regina Wien": dict(resort="Vienna", airport="VIE", rooms=_CITY, geo=(NO_BEACH_M, 1.5),
                                tags=["центр города", "экскурсии", "виза Шенген"]),
    "Hotel Stefanie": dict(resort="Vienna", airport="VIE", rooms=_CITY, geo=(NO_BEACH_M, 1.5),
                                tags=["центр города", "экскурсии", "виза Шенген", "семейный"]),
    "Motel One Wien-Staatsoper": dict(resort="Vienna", airport="VIE", rooms=_CITY, geo=(NO_BEACH_M, 0.5),
                                tags=["центр города", "экскурсии", "виза Шенген", "бюджетнее"]),
    # Montenegro — visa-free for citizens of Kazakhstan (up to 30 days; the manager re-checks the rules before departure)
    "Avala Resort & Villas": dict(resort="Budva", airport="TIV", rooms=_RESORT, geo=(120, 0.5),
                                tags=["пляжный отдых", "романтика", "экскурсии", "безвиз до 30 дней"]),
    "Splendid Conference & Spa Resort": dict(resort="Becici", airport="TIV", rooms=_RESORT, geo=(30, 3.0), meal="HB",
                                tags=["пляжный отдых", "семейный", "спа", "безвиз до 30 дней"]),
    "Iberostar Bellevue": dict(resort="Becici", airport="TIV", rooms=_RESORT, geo=(150, 3.5), meal="AI",
                                tags=["пляжный отдых", "всё включено", "семейный", "безвиз до 30 дней"]),
    "Hotel Astoria Budva": dict(resort="Budva", airport="TIV", rooms=_RESORT, geo=(250, 0.8),
                                tags=["пляжный отдых", "экскурсии", "бюджетнее", "безвиз до 30 дней"]),
    "Huma Kotor Bay Hotel & Villas": dict(resort="Kotor", airport="TIV", rooms=_RESORT, geo=(30, 3.0),
                                tags=["пляжный отдых", "тихий курорт", "романтика", "экскурсии", "роскошный отдых", "безвиз до 30 дней"]),
    # Vietnam · Phu Quoc (visa-free for citizens of Kazakhstan; dry season November–April)
    "Vinpearl Resort & Spa Phu Quoc": dict(resort="Phu Quoc", airport="PQC", rooms=_RESORT, geo=(0, 28.0), meal="AI",
                                tags=["пляжный отдых", "всё включено", "семейный", "безвиз до 30 дней"]),
    "InterContinental Phu Quoc Long Beach Resort": dict(resort="Phu Quoc", airport="PQC", rooms=_RESORT, geo=(0, 9.0),
                                tags=["пляжный отдых", "романтика", "спа", "роскошный отдых", "безвиз до 30 дней"]),
    "JW Marriott Phu Quoc Emerald Bay Resort & Spa": dict(resort="Phu Quoc", airport="PQC", rooms=_RESORT, geo=(0, 25.0),
                                tags=["пляжный отдых", "романтика", "спа", "роскошный отдых", "безвиз до 30 дней"]),
    "Novotel Phu Quoc Resort": dict(resort="Phu Quoc", airport="PQC", rooms=_RESORT, geo=(0, 6.0),
                                tags=["пляжный отдых", "семейный", "безвиз до 30 дней"]),
    "Sol by Meliá Phu Quoc": dict(resort="Phu Quoc", airport="PQC", rooms=_RESORT, geo=(0, 9.0),
                                tags=["пляжный отдых", "семейный", "безвиз до 30 дней", "бюджетнее"]),
}

# City-hotel room archetype (no balcony/sea promises): (name, description, bed_type, sqm, capacity, price_multiplier)
DESTINATION_ROOM_ARCHETYPES["City"] = [
    ("Classic Room",
     "Классический номер: кровать king-size или две раздельные, рабочий стол, ванная комната, кондиционер.",
     "1 King Bed или 2 Twin Beds", 24, "1–2 Гостя", 0.0),
    ("Superior Room",
     "Улучшенный номер большей площади: зона отдыха, сейф, мини-бар, ванная комната с душем или ванной.",
     "1 King Bed (180x200)", 30, "1–2 Гостя", 0.18),
    ("Deluxe Room",
     "Номер делюкс с просторной ванной комнатой, зоной отдыха и набором для чая и кофе; этаж выше, тише.",
     "1 King Bed (200x200)", 38, "1–3 Гостя", 0.38),
    ("Junior Suite",
     "Полулюкс с отдельной гостиной зоной; подходит семье с ребёнком — дополнительная кровать по запросу.",
     "1 King Bed + диван-кровать", 52, "2–4 Гостя", 0.62),
]
CITY_AMENITIES_BY_TIER = {
    0: (["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Фен", "Ванна / душ", "ТВ", "Набор для чая/кофе"], ["Мини-бар (платно)"], []),
    1: (["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Фен", "Ванна / душ", "ТВ", "Набор для чая/кофе", "Халаты и тапочки"], ["Мини-бар (платно)"], []),
    2: (["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Фен", "Ванна / душ", "ТВ", "Набор для чая/кофе", "Халаты и тапочки", "Кофемашина"], ["Мини-бар (платно)"], []),
    3: (["Кондиционер", "Сейф (бесплатно)", "Wi-Fi", "Гостиная зона", "Ванна / душ", "Халаты и тапочки", "Кофемашина", "ТВ", "Дополнительная кровать (по запросу)"], ["Мини-бар (платно)"], []),
}

# Photographs per new hotel (cover first), served from static/hotels/ - see catalog_photos.py and static/hotels/CREDITS.md.
# `build_catalog` falls back to the country pool when a hotel has no entry.
from catalog_photos import HOTEL_GALLERIES  # noqa: E402
