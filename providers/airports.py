"""Airport maps used by the live providers (IATA <-> the cities and countries the app understands)."""

from __future__ import annotations

# Kazakhstan departure airports (the app currently offers the first three; the rest are ready for the next release).
ORIGIN_AIRPORTS: dict[str, str] = {
    "Astana": "NQZ", "Almaty": "ALA", "Shymkent": "CIT", "Aktau": "SCO", "Aktobe": "AKX", "Karaganda": "KGF",
}
ORIGIN_CITY_BY_IATA: dict[str, str] = {code: city for city, code in ORIGIN_AIRPORTS.items()}

# Destination country -> airports, primary (the resort's own gateway) first.
COUNTRY_AIRPORTS: dict[str, tuple[str, ...]] = {
    "Turkey": ("AYT", "DLM", "BJV"),
    "Egypt": ("SSH", "HRG"),
    "UAE": ("DXB", "AUH", "SHJ"),
    "Thailand": ("HKT", "BKK"),
    "Maldives": ("MLE",),
    "Vietnam": ("DAD", "CXR", "PQC"),
    "Georgia": ("BUS", "TBS"),
    "Sri Lanka": ("CMB",),
    "Indonesia": ("DPS",),
    "Spain": ("BCN",),
    "Argentina": ("EZE", "IGR"),
    "Italy": ("FCO", "RMI"),
    "France": ("CDG", "NCE"),
    "Greece": ("HER", "RHO"),
    "Czechia": ("PRG",),
    "Hungary": ("BUD",),
    "Cyprus": ("LCA",),
    "Germany": ("MUC", "BER"),
    "Austria": ("VIE",),
    "Montenegro": ("TIV",),
}
COUNTRY_BY_IATA: dict[str, str] = {code: country for country, codes in COUNTRY_AIRPORTS.items() for code in codes}

# UTC offsets (hours) of the airports, used to turn "departure + flight time" into a local arrival time.
UTC_OFFSET_BY_IATA: dict[str, float] = {
    "NQZ": 5.0, "ALA": 5.0, "CIT": 5.0, "SCO": 5.0, "AKX": 5.0, "KGF": 5.0,
    "AYT": 3.0, "DLM": 3.0, "BJV": 3.0, "SSH": 2.0, "HRG": 2.0, "DXB": 4.0, "AUH": 4.0, "SHJ": 4.0,
    "HKT": 7.0, "BKK": 7.0, "MLE": 5.0, "DAD": 7.0, "CXR": 7.0, "PQC": 7.0, "TBS": 4.0, "BUS": 4.0,
    "CMB": 5.5, "DPS": 8.0, "BCN": 1.0,
    "EZE": -3.0, "IGR": -3.0, "FCO": 1.0, "RMI": 1.0, "CDG": 1.0, "NCE": 1.0, "HER": 2.0, "RHO": 2.0, "PRG": 1.0,
    "BUD": 1.0, "LCA": 2.0, "MUC": 1.0, "BER": 1.0, "VIE": 1.0, "TIV": 1.0,
}

CITY_BY_IATA: dict[str, str] = {
    "AYT": "Antalya", "DLM": "Dalaman", "BJV": "Bodrum", "SSH": "Sharm El Sheikh", "HRG": "Hurghada", "DXB": "Dubai",
    "AUH": "Abu Dhabi", "SHJ": "Sharjah", "HKT": "Phuket", "BKK": "Bangkok", "MLE": "Malé", "DAD": "Da Nang",
    "CXR": "Nha Trang", "PQC": "Phu Quoc", "TBS": "Tbilisi", "BUS": "Batumi", "CMB": "Colombo",
    "DPS": "Bali (Denpasar)", "BCN": "Barcelona", "EZE": "Buenos Aires", "IGR": "Iguazú", "FCO": "Rome", "RMI": "Rimini",
    "CDG": "Paris", "NCE": "Nice", "HER": "Heraklion", "RHO": "Rhodes", "PRG": "Prague", "BUD": "Budapest",
    "LCA": "Larnaca", "MUC": "Munich", "BER": "Berlin", "VIE": "Vienna", "TIV": "Tivat",
}

AIRLINE_NAMES: dict[str, str] = {
    "TK": "Turkish Airlines", "KC": "Air Astana", "FZ": "Flydubai", "EK": "Emirates", "QR": "Qatar Airways",
    "VJ": "VietJet Air", "G9": "Air Arabia", "DV": "SCAT Airlines", "SU": "Aeroflot", "J2": "AZAL",
    "PC": "Pegasus", "EY": "Etihad Airways", "SV": "Saudia", "A4": "Azimuth", "HY": "Uzbekistan Airways",
    "QS": "Smartwings", "W6": "Wizz Air", "UN": "Transaero", "5F": "FlyOne", "TG": "Thai Airways",
    "SQ": "Singapore Airlines", "UL": "SriLankan Airlines", "MS": "EgyptAir", "LH": "Lufthansa", "VY": "Vueling",
    "OS": "Austrian Airlines", "AF": "Air France", "LO": "LOT Polish Airlines", "OK": "Czech Airlines",
}
