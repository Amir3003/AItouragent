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


# ── flight schedule (indicative): the weekdays a route really flies, Monday = 0 ─────────────────────────────────────────
# Charter-style resort routes (Turkey, UAE, Egypt) fly 4-6 days a week, European and Asian routes 2-3, so the "nearby
# dates" of a card are the real departure days, not seven consecutive calendar days.
FLIGHT_WEEKDAYS: dict[str, tuple[int, ...]] = {
    # Turkey, UAE, Egypt: 4-6 flights a week
    "AYT": (0, 2, 3, 4, 5, 6), "DLM": (1, 3, 5, 6), "BJV": (2, 4, 5, 6),
    "DXB": (0, 1, 3, 4, 5, 6), "AUH": (1, 3, 5, 6), "SHJ": (0, 2, 4, 6),
    "SSH": (0, 2, 4, 5, 6), "HRG": (1, 3, 5, 6),
    # Georgia, Cyprus: 3-5
    "TBS": (0, 2, 4, 5, 6), "BUS": (1, 3, 5, 6), "LCA": (0, 3, 6),
    # Europe: 2-3 flights a week (Rome Tue/Thu/Sat, Rimini Wed/Sat)
    "FCO": (1, 3, 5), "RMI": (2, 5), "BCN": (1, 3, 5), "CDG": (1, 3, 6), "NCE": (2, 5),
    "HER": (2, 5, 6), "RHO": (3, 6), "PRG": (1, 4, 6), "BUD": (2, 5), "MUC": (1, 3, 5), "BER": (2, 6),
    "VIE": (0, 3, 5), "TIV": (2, 5),
    # Asia and the Indian Ocean: 2-3
    "MLE": (2, 5, 6), "CMB": (1, 4, 6), "PQC": (3, 6), "DAD": (1, 4, 6), "CXR": (2, 5), "HKT": (1, 3, 5),
    "BKK": (0, 2, 4, 6), "DPS": (1, 4, 6),
    # Long-haul connections: 3
    "EZE": (1, 4, 6), "IGR": (2, 5, 6),
}
DEFAULT_FLIGHT_WEEKDAYS: tuple[int, ...] = (1, 3, 5)
# Regional cities do not fly on the same days as Astana: their schedule is shifted by a day or two.
ORIGIN_DAY_SHIFT: dict[str, int] = {"Astana": 0, "Almaty": 0, "Shymkent": 1, "Aktau": 1, "Aktobe": 2, "Karaganda": 1}

# Second carriers on a route: some days are flown by them (name, IATA code, aircraft). Stops and tariff are unchanged.
ALT_CARRIERS: dict[str, tuple[tuple[str, str, str], ...]] = {
    "AYT": (("Pegasus", "PC", "Airbus A320neo"), ("SCAT Airlines", "DV", "Boeing 737-800")),
    "DLM": (("Pegasus", "PC", "Airbus A320neo"),), "BJV": (("Pegasus", "PC", "Airbus A320neo"),),
    "DXB": (("Air Astana", "KC", "Airbus A321LR"), ("SCAT Airlines", "DV", "Boeing 737-800")),
    "AUH": (("Air Arabia", "G9", "Airbus A320"),), "SHJ": (("Air Arabia", "G9", "Airbus A320"),),
    "SSH": (("SCAT Airlines", "DV", "Boeing 737-800"),), "HRG": (("SCAT Airlines", "DV", "Boeing 737-800"),),
    "FCO": (("Turkish Airlines", "TK", "Airbus A321neo"), ("Pegasus", "PC", "Airbus A321neo")),
    "RMI": (("Pegasus", "PC", "Airbus A321neo"),), "BCN": (("Pegasus", "PC", "Airbus A321neo"),),
    "PRG": (("Czech Airlines", "OK", "Airbus A220-300"),), "TBS": (("Azimuth", "A4", "Airbus A320"),),
    "BUS": (("SCAT Airlines", "DV", "Boeing 737-800"),), "MLE": (("Flydubai", "FZ", "Boeing 737 MAX 8"),),
    "HKT": (("Qatar Airways", "QR", "Boeing 787-9 Dreamliner"),),
}
