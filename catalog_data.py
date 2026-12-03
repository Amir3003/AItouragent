"""Raw Altolite AI catalog data (illustrative demo catalog, not live inventory).

Prices are indicative package prices; see `pricing_engine.py` for how a final
quote is composed and `catalog.py` for how this data is turned into `Hotel`s.
"""

from __future__ import annotations

from schemas import Amenity

# Verified, permanent Unsplash CDN photographic assets
HOTEL_IMAGES = {
    "Turkey": [
        "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1540541338287-41700207dee6?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1564501049412-61c2a3083791?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Egypt": [
        "https://images.unsplash.com/photo-1571003123894-1f0594d2b5d9?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1584132967334-10e028bd69f7?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1561501900-3701fa6a0864?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "UAE": [
        "https://images.unsplash.com/photo-1518684079-3c830dcef090?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Thailand": [
        "https://images.unsplash.com/photo-1539367628448-4bc5c9d171c8?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1540541338287-41700207dee6?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Maldives": [
        "https://images.unsplash.com/photo-1571896349842-33c89424de2d?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1584132967334-10e028bd69f7?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Vietnam": [
        "https://images.unsplash.com/photo-1560347876-aeef00ee58a1?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1571902943202-507ec2618e8f?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1566665797739-1674de7a421a?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Georgia": [
        "https://images.unsplash.com/photo-1445019980597-93fa8acb246c?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1587985064135-0366536eab42?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1564501049412-61c2a3083791?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1602002418082-a4443e081dd1?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Sri Lanka": [
        "https://images.unsplash.com/photo-1561501900-3701fa6a0864?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1571003123894-1f0594d2b5d9?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1591088398332-8a7791972843?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1540541338287-41700207dee6?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Indonesia": [
        "https://images.unsplash.com/photo-1539367628448-4bc5c9d171c8?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1520250497591-112f2f40a3f4?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1618773928121-c32242e63f39?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
    "Spain": [
        "https://images.unsplash.com/photo-1564501049412-61c2a3083791?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1200&h=800&q=80",
        "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&h=800&q=80",
    ],
}

# ── Specific Verified Architectural Hotel Photos ──────────────────────────────
SPECIFIC_HOTEL_IMAGES = {
    # UAE: distinct architecture for each property
    "Atlantis The Royal Dubai": "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1200&h=800&q=80",  # Modern stepped luxury architecture
    "Burj Al Arab Jumeirah": "https://images.unsplash.com/photo-1518684079-3c830dcef090?auto=format&fit=crop&w=1200&h=800&q=80",     # Iconic sail-shaped facade
    "One&Only Royal Mirage": "https://images.unsplash.com/photo-1571003123894-1f0594d2b5d9?auto=format&fit=crop&w=1200&h=800&q=80",     # Arabian palace & palm court
    "Jumeirah Beach Hotel": "https://images.unsplash.com/photo-1512917774080-9991f1c4c750?auto=format&fit=crop&w=1200&h=800&q=80",      # Oceanfront wave-design resort
    "Address Beach Resort JBR": "https://images.unsplash.com/photo-1578683010236-d716f9a3f461?auto=format&fit=crop&w=1200&h=800&q=80",  # Twin high-rise infinity pool tower

    # Turkey: resort beach, luxury pools & Turkish palaces
    "Rixos Premium Belek": "https://images.unsplash.com/photo-1540541338287-41700207dee6?auto=format&fit=crop&w=1200&h=800&q=80",       # Mediterranean luxury pool & cabanas
    "Maxx Royal Belek Golf Resort": "https://images.unsplash.com/photo-1566073771259-6a8506099945?auto=format&fit=crop&w=1200&h=800&q=80",# Grand golf resort estate
    "Delphin Imperial Lara": "https://images.unsplash.com/photo-1582719478250-c89cae4dc85b?auto=format&fit=crop&w=1200&h=800&q=80",      # Waterfront resort terraces
    "Titanic Mardan Palace": "https://images.unsplash.com/photo-1564501049412-61c2a3083791?auto=format&fit=crop&w=1200&h=800&q=80",      # Palatial grand Turkish facade
    "Cullinan Belek Golf & Spa": "https://images.unsplash.com/photo-1571003123894-1f0594d2b5d9?auto=format&fit=crop&w=1200&h=800&q=80",  # Waterfront villas & turquoise lagoon

    # Thailand: tropical greenery & private villas
    "Banyan Tree Phuket": "https://images.unsplash.com/photo-1539367628448-4bc5c9d171c8?auto=format&fit=crop&w=1200&h=800&q=80",         # Tropical greenery & pool villa
    "Amanpuri Phuket": "https://images.unsplash.com/photo-1540541338287-41700207dee6?auto=format&fit=crop&w=1200&h=800&q=80",            # Private coconut grove sanctuary
    "Katathani Phuket Beach Resort": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&h=800&q=80", # White sand beach cove
    "Centara Grand Beach Resort": "https://images.unsplash.com/photo-1590490360182-c33d57733427?auto=format&fit=crop&w=1200&h=800&q=80", # Seaside resort suites
    "Rosewood Phuket": "https://images.unsplash.com/photo-1571896349842-33c89424de2d?auto=format&fit=crop&w=1200&h=800&q=80",            # Emerald bay luxury retreat

    # Maldives: unique per-property photos to eliminate duplicates
    "Soneva Fushi": "https://images.unsplash.com/photo-1514282401047-d79a71a590e8?auto=format&fit=crop&w=1200&h=800&q=80",              # Overwater villa, turquoise lagoon
    "The Ritz-Carlton Maldives Fari Islands": "https://images.unsplash.com/photo-1573843981267-be1999ff37cd?auto=format&fit=crop&w=1200&h=800&q=80",  # Tropical bungalow & palm-fringed
    "The Westin Maldives Miriandhoo": "https://images.unsplash.com/photo-1571896349842-33c89424de2d?auto=format&fit=crop&w=1200&h=800&q=80",  # Island overwater deck
    "Lily Beach Resort & Spa": "https://images.unsplash.com/photo-1507525428034-b723cf961d3e?auto=format&fit=crop&w=1200&h=800&q=80",    # Tropical beach & bungalow cove
    "Kuramathi Maldives": "https://images.unsplash.com/photo-1540555700478-4be289fbecef?auto=format&fit=crop&w=1200&h=800&q=80",         # Famous sandbank spit into ocean
}

# ── Professional room images (actual hotel interiors) ─────────────────────────
ROOM_IMAGES = [
    # Luxury hotel bedroom interiors
    "https://images.unsplash.com/photo-1631049307264-da0ec9d70304?auto=format&fit=crop&w=1000&q=80",
    "https://images.unsplash.com/photo-1582719508461-905c673771fd?auto=format&fit=crop&w=1000&q=80",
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
