"""Single source of truth for Lanvek AI package prices and flight schedules.

    total_price_kzt = hotel_price + meal_supplement + flight_cost

    hotel_price     = base_price(7 nights, 2 adults) * nights / 7
                      * guest_multiplier(adults, children_ages) * (1 + room_multiplier)
    meal_supplement = (meal_rate[plan] - meal_rate[hotel base meal]) * nights * guests
    flight_cost     = per-passenger fare (child/infant discounts) * origin factor * weekday factor

All figures are *indicative*: a manager confirms the tariff when the booking is
accepted. Every price shown in the UI or stored with a lead comes from here.
"""

from __future__ import annotations

import zlib
from datetime import date, timedelta
from typing import Any, Iterable, Optional

from schemas import (
    DEPARTURE_CITIES,
    FlexDate,
    FlightInfo,
    Hotel,
    MealPlan,
    PriceBreakdown,
)

# ── exchange rates ───────────────────────────────────────────────────────────
# The manager can set USD→KZT and EUR→KZT in /admin (stored in the `app_settings` table). The app loads them at
# startup and after every change; every conversion reads the rate through `usd_kzt()` / `eur_kzt()`, falling back to
# the configured default (`KZT_PER_USD`) when nothing was set.
_RATE_OVERRIDES: dict[str, Optional[int]] = {"USD_KZT": None, "EUR_KZT": None}   # the manager's manual rates
DEFAULT_EUR_PER_USD = 1.08  # only used to show a sensible EUR rate before the manager sets one
DEFAULT_FX_SPREAD_KZT = 9.0  # operator margin over the National Bank rate (market standard in Kazakhstan: 8-10 KZT)
FX_MODES = ("auto", "manual")
# "auto": official rate + spread; "manual": the fixed rates above. `nbk_*` stay None until a rate was fetched, and
# `auto` then behaves like `manual` (and, with nothing set there either, like the configured default).
_FX: dict[str, Any] = {"mode": "auto", "spread": DEFAULT_FX_SPREAD_KZT, "nbk_usd": None, "nbk_eur": None}


def set_rates(usd_kzt_rate: Optional[int] = None, eur_kzt_rate: Optional[int] = None) -> None:
    _RATE_OVERRIDES["USD_KZT"] = int(usd_kzt_rate) if usd_kzt_rate else None
    _RATE_OVERRIDES["EUR_KZT"] = int(eur_kzt_rate) if eur_kzt_rate else None


def set_fx(mode: str = "auto", spread: float = DEFAULT_FX_SPREAD_KZT, nbk_usd: Optional[float] = None,
           nbk_eur: Optional[float] = None) -> None:
    _FX["mode"] = mode if mode in FX_MODES else "auto"
    _FX["spread"] = max(0.0, float(spread))
    _FX["nbk_usd"] = float(nbk_usd) if nbk_usd else None
    _FX["nbk_eur"] = float(nbk_eur) if nbk_eur else None


def reset_rates() -> None:
    """Back to the configured defaults (used by tests)."""
    set_rates(None, None)
    set_fx()


def fx_mode() -> str:
    return _FX["mode"]


def fx_spread() -> float:
    return _FX["spread"]


def nbk_rates() -> tuple[Optional[float], Optional[float]]:
    return _FX["nbk_usd"], _FX["nbk_eur"]


def _with_spread(official: float) -> int:
    return int(official + _FX["spread"] + 0.5)   # whole tenge, half up


def usd_kzt(default: int = 500) -> int:
    if _FX["mode"] == "auto" and _FX["nbk_usd"]:
        return _with_spread(_FX["nbk_usd"])
    return _RATE_OVERRIDES["USD_KZT"] or default


def eur_kzt(default_usd: int = 500) -> int:
    if _FX["mode"] == "auto" and _FX["nbk_eur"]:
        return _with_spread(_FX["nbk_eur"])
    return _RATE_OVERRIDES["EUR_KZT"] or round(usd_kzt(default_usd) * DEFAULT_EUR_PER_USD)


ORIGIN_IATA: dict[str, str] = {
    "Astana": "NQZ", "Almaty": "ALA", "Shymkent": "CIT", "Aktau": "SCO", "Aktobe": "AKX", "Karaganda": "KGF",
}
ORIGIN_FACTOR: dict[str, float] = {
    "Astana": 1.00, "Almaty": 1.03, "Shymkent": 1.06, "Aktau": 1.04, "Aktobe": 1.07, "Karaganda": 1.05,
}
# Route-specific adjustment on top of the origin factor (the Caspian ports are closer to the west, farther from Asia).
ROUTE_FACTOR: dict[tuple[str, str], float] = {
    ("Aktau", "Turkey"): 0.94, ("Aktau", "Georgia"): 0.90, ("Aktau", "UAE"): 0.97, ("Aktau", "Egypt"): 0.96,
    ("Aktau", "Spain"): 0.96, ("Aktau", "Maldives"): 1.04, ("Aktau", "Thailand"): 1.06, ("Aktau", "Vietnam"): 1.08,
    ("Aktau", "Sri Lanka"): 1.04, ("Aktau", "Indonesia"): 1.07,
    ("Aktobe", "Turkey"): 0.95, ("Aktobe", "Georgia"): 0.93, ("Aktobe", "Spain"): 0.96, ("Aktobe", "Egypt"): 0.97,
    ("Aktobe", "UAE"): 1.00, ("Aktobe", "Maldives"): 1.03, ("Aktobe", "Thailand"): 1.05, ("Aktobe", "Vietnam"): 1.06,
    ("Aktobe", "Sri Lanka"): 1.03, ("Aktobe", "Indonesia"): 1.05,
    ("Karaganda", "Turkey"): 1.00, ("Karaganda", "Georgia"): 1.02, ("Karaganda", "Spain"): 1.02,
    ("Karaganda", "Egypt"): 1.01, ("Karaganda", "UAE"): 1.00, ("Karaganda", "Maldives"): 0.99,
    ("Karaganda", "Thailand"): 0.99, ("Karaganda", "Vietnam"): 0.98, ("Karaganda", "Sri Lanka"): 0.99,
    ("Karaganda", "Indonesia"): 0.99,
}
# Flight-time delta in minutes versus the Astana-based table.
ROUTE_MINUTES_DELTA: dict[tuple[str, str], int] = {
    ("Aktau", "Turkey"): -75, ("Aktau", "Georgia"): -80, ("Aktau", "UAE"): -55, ("Aktau", "Egypt"): -55,
    ("Aktau", "Spain"): -55, ("Aktau", "Maldives"): 35, ("Aktau", "Thailand"): 70, ("Aktau", "Vietnam"): 80,
    ("Aktau", "Sri Lanka"): 35, ("Aktau", "Indonesia"): 80,
    ("Aktobe", "Turkey"): -55, ("Aktobe", "Georgia"): -55, ("Aktobe", "UAE"): -30, ("Aktobe", "Egypt"): -40,
    ("Aktobe", "Spain"): -40, ("Aktobe", "Maldives"): 25, ("Aktobe", "Thailand"): 50, ("Aktobe", "Vietnam"): 60,
    ("Aktobe", "Sri Lanka"): 25, ("Aktobe", "Indonesia"): 60,
    ("Karaganda", "Turkey"): 10, ("Karaganda", "Georgia"): 10, ("Karaganda", "UAE"): 5, ("Karaganda", "Egypt"): 10,
    ("Karaganda", "Spain"): 10, ("Karaganda", "Maldives"): -5, ("Karaganda", "Thailand"): -10,
    ("Karaganda", "Vietnam"): -10, ("Karaganda", "Sri Lanka"): -5, ("Karaganda", "Indonesia"): -10,
}
ORIGIN_TZ_HOURS = 5.0

# Per person per night, KZT, relative to room-only.
MEAL_RATE: dict[str, int] = {"RO": 0, "BB": 6_000, "HB": 12_000, "FB": 18_000, "AI": 27_000, "UAI": 40_000}
ALL_MEAL_PLANS: tuple[str, ...] = ("RO", "BB", "HB", "FB", "AI", "UAI")

# Weekday of departure (Mon=0) -> flight price factor.
WEEKDAY_FACTOR: dict[int, float] = {0: 0.97, 1: 0.93, 2: 0.94, 3: 1.00, 4: 1.10, 5: 1.05, 6: 1.12}

# country -> (city, iata, airline, code, aircraft, minutes, base fare per adult KZT, UTC offset)
FLIGHT_ROUTES: dict[str, tuple[str, str, str, str, str, int, int, float]] = {
    "Turkey":    ("Antalya",         "AYT", "Turkish Airlines", "TK", "Airbus A321neo",          290, 195_000, 3.0),
    "Egypt":     ("Sharm El Sheikh", "SSH", "Air Astana",       "KC", "Airbus A321LR",           315, 210_000, 2.0),
    "UAE":       ("Dubai",           "DXB", "Flydubai",         "FZ", "Boeing 737 MAX 8",        265, 185_000, 4.0),
    "Thailand":  ("Phuket",          "HKT", "Air Astana",       "KC", "Boeing 767-300ER",        430, 290_000, 7.0),
    "Maldives":  ("Malé",            "MLE", "Qatar Airways",    "QR", "Boeing 787-9 Dreamliner", 405, 360_000, 5.0),
    "Vietnam":   ("Da Nang",         "DAD", "VietJet Air",      "VJ", "Airbus A321neo",          450, 240_000, 7.0),
    "Georgia":   ("Batumi",          "BUS", "Air Astana",       "KC", "Embraer E190-E2",         220, 160_000, 4.0),
    "Sri Lanka": ("Colombo",         "CMB", "Air Arabia",       "G9", "Airbus A320",             380, 230_000, 5.5),
    "Indonesia": ("Bali (Denpasar)", "DPS", "Qatar Airways",    "QR", "Airbus A350-900",         570, 390_000, 8.0),
    "Spain":     ("Barcelona",       "BCN", "Turkish Airlines", "TK", "Airbus A330-300",         465, 310_000, 1.0),
    # Indicative round-trip tariffs from Astana (per adult, KZT); other cities scale with ORIGIN_FACTOR.
    "Argentina": ("Buenos Aires",    "EZE", "Turkish Airlines", "TK", "Boeing 777-300ER",       1260, 780_000, -3.0),
    "Italy":     ("Rome",            "FCO", "Air Astana",       "KC", "Airbus A321LR",           385, 330_000, 1.0),
    "France":    ("Paris",           "CDG", "Turkish Airlines", "TK", "Airbus A321neo",          540, 360_000, 1.0),
    "Greece":    ("Heraklion",       "HER", "Turkish Airlines", "TK", "Airbus A321neo",          470, 340_000, 2.0),
    "Czechia":   ("Prague",          "PRG", "Smartwings",       "QS", "Boeing 737 MAX 8",        380, 305_000, 1.0),
    "Hungary":   ("Budapest",        "BUD", "Wizz Air",         "W6", "Airbus A321neo",          350, 285_000, 1.0),
    "Cyprus":    ("Larnaca",         "LCA", "Air Astana",       "KC", "Airbus A321LR",           335, 285_000, 2.0),
    "Germany":   ("Munich",          "MUC", "Lufthansa",        "LH", "Airbus A320neo",          450, 345_000, 1.0),
    "Austria":   ("Vienna",          "VIE", "Air Astana",       "KC", "Airbus A321LR",           365, 320_000, 1.0),
    "Montenegro": ("Tivat",          "TIV", "Turkish Airlines", "TK", "Airbus A321neo",          520, 335_000, 1.0),
}
# Secondary airports of a country: used when a hotel's own gateway is not the country's main one.
AIRPORT_ROUTES: dict[str, tuple[str, str, str, str, str, int, int, float]] = {
    "IGR": ("Iguazú",   "IGR", "Turkish Airlines", "TK", "Boeing 777-300ER", 1480, 840_000, -3.0),
    "RMI": ("Rimini",   "RMI", "Turkish Airlines", "TK", "Airbus A321neo",    520, 365_000, 1.0),
    "NCE": ("Nice",     "NCE", "Turkish Airlines", "TK", "Airbus A321neo",    540, 385_000, 1.0),
    "RHO": ("Rhodes",   "RHO", "Turkish Airlines", "TK", "Airbus A321neo",    455, 350_000, 2.0),
    "BER": ("Berlin",   "BER", "Lufthansa",        "LH", "Airbus A320neo",    450, 340_000, 1.0),
    "PQC": ("Phu Quoc", "PQC", "VietJet Air",      "VJ", "Airbus A321neo",    600, 290_000, 7.0),
}
# Connecting itineraries (the rest are nonstop in the indicative tables).
ROUTE_STOPS: dict[str, int] = {
    "EZE": 1, "IGR": 2, "CDG": 1, "NCE": 1, "RMI": 1, "HER": 1, "RHO": 1, "MUC": 1, "BER": 1, "TIV": 1, "PQC": 1,
}
# The Caspian and western cities are closer to Europe, Karaganda is farther: same logic as the existing routes.
for _c in ("Spain", "Italy", "France", "Greece", "Czechia", "Hungary", "Cyprus", "Germany", "Austria", "Montenegro"):
    ROUTE_FACTOR.update({("Aktau", _c): 0.93, ("Aktobe", _c): 0.95, ("Karaganda", _c): 1.02})
    ROUTE_MINUTES_DELTA.update({("Aktau", _c): -60, ("Aktobe", _c): -40, ("Karaganda", _c): 10})
ROUTE_FACTOR.update({("Aktau", "Argentina"): 0.98, ("Aktobe", "Argentina"): 0.99, ("Karaganda", "Argentina"): 1.01})
ROUTE_MINUTES_DELTA.update({("Aktau", "Argentina"): -45, ("Aktobe", "Argentina"): -30, ("Karaganda", "Argentina"): 10})
# (origin, country) -> route override
ROUTE_OVERRIDES: dict[tuple[str, str], tuple[str, str, str, str, str, int, int, float]] = {
    ("Almaty", "UAE"): ("Dubai", "DXB", "Emirates", "EK", "Boeing 777-300ER", 270, 190_000, 4.0),
}

OUTBOUND_SLOTS = ("06:20", "08:35", "10:10", "14:45", "22:00")
INBOUND_SLOTS = ("01:30", "09:15", "12:40", "15:20", "19:55")
BAGGAGE = "23 kg check-in + 8 kg cabin baggage per person"


def round100(value: float) -> int:
    return int(round(value / 100.0)) * 100


# ── guests ───────────────────────────────────────────────────────────────────


def guest_multiplier(adults: int, children_ages: Iterable[int]) -> float:
    """Share of the base (2 adults, double room) hotel price for this party."""
    if adults <= 1:
        share = 0.70  # single-occupancy supplement
    else:
        share = 1.0 + 0.5 * (adults - 2)
    for age in children_ages:
        if age < 2:
            share += 0.05
        elif age < 12:
            share += 0.30
        else:
            share += 0.45
    return share


def meal_supplement(meal_plan: str, nights: int, total_guests: int, base_meal: str = "BB") -> int:
    """Difference to the hotel's base board; negative when a lighter plan is chosen."""
    delta = MEAL_RATE[meal_plan] - MEAL_RATE[base_meal]
    return round100(delta * nights * total_guests)


def _child_fare_factor(age: int) -> float:
    if age < 2:
        return 0.10
    if age < 12:
        return 0.75
    return 1.0


# ── flights ──────────────────────────────────────────────────────────────────


def party_persons(adults: int, children_ages: Iterable[int]) -> float:
    """Fare-paying persons: an adult counts 1, children by their age discount."""
    return adults + sum(_child_fare_factor(a) for a in children_ages)


def _route(origin: str, country: str, airport: Optional[str] = None) -> tuple[str, str, str, str, str, int, int, float]:
    override = ROUTE_OVERRIDES.get((origin, country))
    if override:
        return override
    if airport and airport in AIRPORT_ROUTES and airport != FLIGHT_ROUTES[country][1]:
        return AIRPORT_ROUTES[airport]
    return FLIGHT_ROUTES[country]


def flight_cost(
    origin: str,
    country: str,
    adults: int,
    children_ages: Iterable[int],
    depart_date: Optional[date] = None,
    fare_multiplier: float = 1.0,
    fare_per_adult_kzt: Optional[int] = None,
    airport: Optional[str] = None,
) -> int:
    """Flight cost for the whole party. A real per-adult fare (from a live provider) replaces the tariff table;
    it already reflects the origin and the weekday, so those factors are not applied on top of it."""
    persons = party_persons(adults, children_ages)
    if fare_per_adult_kzt is not None:
        return round100(fare_per_adult_kzt * persons * fare_multiplier)
    base = _route(origin, country, airport)[6]
    weekday = WEEKDAY_FACTOR[depart_date.weekday()] if depart_date else 1.0
    route = ROUTE_FACTOR.get((origin, country), 1.0)
    return round100(base * persons * ORIGIN_FACTOR.get(origin, 1.0) * route * weekday * fare_multiplier)


def _clock(minutes: float) -> str:
    minutes = int(round(minutes)) % (24 * 60)
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def _to_minutes(hhmm: str) -> int:
    h, m = hhmm.split(":")
    return int(h) * 60 + int(m)


def _duration(minutes: int) -> str:
    return f"{minutes // 60}h {minutes % 60:02d}m"


# ── flight schedule: the weekdays a route flies (data lives in providers/airports.py) ─────────────────────────────────────
def flight_weekdays(origin: str, country: str, airport: Optional[str] = None) -> tuple[int, ...]:
    """Weekdays (Mon=0) the route origin -> destination airport flies. Regional origins are shifted by a day or two."""
    from providers.airports import DEFAULT_FLIGHT_WEEKDAYS, FLIGHT_WEEKDAYS, ORIGIN_DAY_SHIFT   # lazy: providers imports this module
    iata = _route(origin, country, airport)[1]
    shift = ORIGIN_DAY_SHIFT.get(origin, 0)
    return tuple(sorted((d + shift) % 7 for d in FLIGHT_WEEKDAYS.get(iata, DEFAULT_FLIGHT_WEEKDAYS)))


def is_flight_day(day: date, origin: str, country: str, airport: Optional[str] = None) -> bool:
    return day.weekday() in flight_weekdays(origin, country, airport)


def nearest_flight_date(requested: date, origin: str, country: str, airport: Optional[str] = None,
                        today: Optional[date] = None) -> date:
    """The requested day when the route flies on it, otherwise the nearest departure (a tie goes to the later day).
    A day before `today` is never offered."""
    days = flight_weekdays(origin, country, airport)
    floor = today or date.min
    for step in range(0, 8):
        for cand in (requested + timedelta(days=step), requested - timedelta(days=step)):
            if cand.weekday() in days and cand >= floor:
                return cand
    return requested


def flight_dates_around(selected: date, origin: str, country: str, airport: Optional[str] = None,
                        today: Optional[date] = None, count: int = 7) -> list[date]:
    """`count` real departure days around `selected` (3 before and 3 after when possible, never earlier than `today`).
    A selected day the route does not fly stays in the list, so the card still shows what the guest picked."""
    days = flight_weekdays(origin, country, airport)
    floor = today or date.min
    pool = {selected + timedelta(days=d) for d in range(-56, 57)
            if (selected + timedelta(days=d)).weekday() in days and selected + timedelta(days=d) >= floor}
    pool.add(selected)
    ordered = sorted(pool)
    idx = ordered.index(selected)
    start = max(0, min(idx - count // 2, len(ordered) - count))
    return ordered[start:start + count]


def _day_seed(origin: str, iata: str, day: date, variant: int, leg: str) -> int:
    """Stable per-weekday seed: the same route flies a different time / number / carrier on different weekdays."""
    return zlib.crc32(f"{origin}|{iata}|{leg}|{day.weekday()}|{variant}".encode())


def build_flight(
    origin: str,
    country: str,
    depart: date,
    ret: date,
    adults: int,
    children_ages: Iterable[int],
    kzt_per_usd: int,
    variant: int = 0,
    airport: Optional[str] = None,
) -> FlightInfo:
    """Deterministic indicative round-trip flight for the party."""
    ages = list(children_ages)
    city, iata, airline, code, aircraft, minutes, _base, tz = _route(origin, country, airport)
    minutes += ROUTE_MINUTES_DELTA.get((origin, country), 0)
    fare_mult = 1.0
    cabin = "Economy"
    if variant == 1:
        fare_mult, cabin = 1.12, "Economy Premium"
    elif variant == 2:
        fare_mult = 0.92
        minutes += 5
        if origin == "Astana" and country in ("Turkey", "UAE"):
            airline, code, aircraft = "SCAT Airlines", "DV", "Boeing 737-800"

    # the schedule differs by weekday: departure / arrival times, flight number, carrier and the layover length
    from providers.airports import ALT_CARRIERS   # lazy: providers imports this module
    seed = _day_seed(origin, iata, depart, variant, "out")
    if variant == 0 and ALT_CARRIERS.get(iata) and seed % 3 == 0:
        airline, code, aircraft = ALT_CARRIERS[iata][(seed >> 4) % len(ALT_CARRIERS[iata])]
    stops = ROUTE_STOPS.get(iata, 0)
    minutes += ((seed >> 8) % 5 - 2) * (25 if stops else 10)        # layover / routing differs from day to day
    minutes = max(60, minutes)
    dep_t = OUTBOUND_SLOTS[(seed >> 12) % len(OUTBOUND_SLOTS)]
    ret_t = INBOUND_SLOTS[_day_seed(origin, iata, ret, variant, "back") % len(INBOUND_SLOTS)]
    shift = (tz - ORIGIN_TZ_HOURS) * 60
    price = flight_cost(origin, country, adults, ages, depart, fare_mult, airport=airport)
    number = 300 + seed % 600
    return FlightInfo(
        offer_id=f"IND-{variant + 1:03d}",
        airline=airline,
        airline_code=code,
        flight_number_outbound=f"{code}-{number}",
        flight_number_inbound=f"{code}-{number + 1}",
        departure_city=origin,
        departure_airport=ORIGIN_IATA[origin],
        arrival_city=city,
        arrival_airport=iata,
        departure_date=depart,
        departure_time=dep_t,
        arrival_time=_clock(_to_minutes(dep_t) + minutes + shift),
        return_date=ret,
        return_departure_time=ret_t,
        return_arrival_time=_clock(_to_minutes(ret_t) + minutes - shift),
        duration=_duration(minutes),
        stops=stops,
        cabin_class=cabin,
        baggage=BAGGAGE,
        aircraft=aircraft,
        flight_price_kzt=price,
        flight_price_usd=round(price / kzt_per_usd),
        source="INDICATIVE",
    )


def party_flight(
    option: FlightInfo, *, origin: str, country: str, adults: int, children_ages: Iterable[int], kzt_per_usd: int,
    airport: Optional[str] = None,
) -> FlightInfo:
    """Live flight offer priced for the whole party. The one place a live fare becomes a package flight price."""
    if option.price_per_pax is None:
        return option
    price = flight_cost(origin, country, adults, list(children_ages), fare_per_adult_kzt=option.price_per_pax, airport=airport)
    return option.model_copy(update={"flight_price_kzt": price, "flight_price_usd": round(price / kzt_per_usd)})


def simulate_offers(
    origin: str, country: str, depart: date, ret: date, adults: int, children_ages: Iterable[int], kzt_per_usd: int
) -> list[FlightInfo]:
    ages = list(children_ages)
    return [build_flight(origin, country, depart, ret, adults, ages, kzt_per_usd, variant=v) for v in range(3)]


def apply_live_hotel_rate(hotel: Hotel, price_total_kzt: int, nights: int, *, stars: Optional[int] = None,
                          rating: Optional[float] = None) -> Hotel:
    """Catalog hotel re-priced from a live stay quote (whole stay, one room, 2 adults, base board): the nightly
    rate scales to the 7-night base the rest of the engine works with. Stars / rating are taken only when valid."""
    update: dict = {"base_price_kzt": max(100, round100(price_total_kzt / max(1, nights) * 7))}
    if stars is not None and 3 <= stars <= 5:
        update["stars"] = stars
    if rating is not None and 0 < rating <= 5:
        update["rating"] = rating
    return hotel.model_copy(update=update)


# ── package ──────────────────────────────────────────────────────────────────


def price_package(
    hotel: Hotel,
    *,
    origin: str,
    check_in: date,
    nights: int,
    adults: int,
    children_ages: list[int],
    meal_plan: MealPlan,
    room_id: Optional[str],
    kzt_per_usd: int,
    fare_per_adult_kzt: Optional[int] = None,
) -> PriceBreakdown:
    if origin not in DEPARTURE_CITIES:
        raise ValueError(f"unsupported departure city: {origin}")
    room = next((r for r in hotel.rooms if r.id == room_id), hotel.rooms[0])
    children = len(children_ages)
    guests = adults + children

    hotel_price = round100(
        hotel.base_price_kzt * nights / 7.0 * guest_multiplier(adults, children_ages) * (1.0 + room.price_multiplier)
    )
    meal_price = meal_supplement(meal_plan, nights, guests, hotel.base_meal)
    flight_price = flight_cost(origin, hotel.country, adults, children_ages, check_in, fare_per_adult_kzt=fare_per_adult_kzt,
                              airport=hotel.airport_code or None)
    total = hotel_price + meal_price + flight_price
    return PriceBreakdown(
        hotel_id=hotel.id,
        check_in=check_in,
        check_out=check_in + timedelta(days=nights),
        nights=nights,
        adults=adults,
        children=children,
        children_ages=list(children_ages),
        meal_plan=meal_plan,
        room_id=room.id,
        hotel_price_kzt=hotel_price,
        meal_price_kzt=meal_price,
        flight_price_kzt=flight_price,
        total_price_kzt=total,
        total_price_usd=round(total / kzt_per_usd),
        indicative=True,
    )


def meal_totals(hotel: Hotel, quote: PriceBreakdown) -> dict[str, int]:
    """Total package price for every meal plan (same date, room and party)."""
    guests = quote.adults + quote.children
    without_meal = quote.total_price_kzt - quote.meal_price_kzt
    return {plan: without_meal + meal_supplement(plan, quote.nights, guests, hotel.base_meal) for plan in ALL_MEAL_PLANS}


def flexible_dates(
    hotel: Hotel,
    selected: PriceBreakdown,
    *,
    origin: str,
    kzt_per_usd: int,
    today: date,
    spread: int = 3,
    selected_fare: Optional[int] = None,
    fare_by_date: Optional[dict[date, int]] = None,
) -> list[FlexDate]:
    """Up to 2*`spread`+1 nearest REAL departure days of the route around the selected one, priced by the same engine.

    The days come from the route's schedule (see `flight_weekdays`), so a route that flies Tue/Thu/Sat offers those
    days and never a run of consecutive dates. With live data, `fare_by_date` holds the real per-adult fare of a
    neighbouring date; a date the provider did not return is derived from the selected fare with the weekday curve,
    so the deltas stay consistent."""
    out: list[FlexDate] = []
    airport = hotel.airport_code or None
    for start in flight_dates_around(selected.check_in, origin, hotel.country, airport, today, count=2 * spread + 1):
        is_selected = start == selected.check_in
        fare: Optional[int] = None
        if selected_fare is not None and not is_selected:
            fare = (fare_by_date or {}).get(start)
            if fare is None:
                fare = round(selected_fare * WEEKDAY_FACTOR[start.weekday()] / WEEKDAY_FACTOR[selected.check_in.weekday()])
        quote = selected if is_selected else price_package(
            hotel,
            origin=origin,
            check_in=start,
            nights=selected.nights,
            adults=selected.adults,
            children_ages=selected.children_ages,
            meal_plan=selected.meal_plan,
            room_id=selected.room_id,
            kzt_per_usd=kzt_per_usd,
            fare_per_adult_kzt=fare,
        )
        out.append(FlexDate(
            check_in=start,
            check_out=quote.check_out,
            offset_days=(start - selected.check_in).days,
            total_price_kzt=quote.total_price_kzt,
            total_price_usd=quote.total_price_usd,
            delta_kzt=quote.total_price_kzt - selected.total_price_kzt,
            is_selected=is_selected,
        ))
    return out
