"""Departure schedule: «Соседние даты» are the real flying days of the route, and every date has its own flight."""

from datetime import date, timedelta

import pytest

import pricing_engine as pe
from agents.optimizer import RouteAndBudgetOptimizerAgent, SearchCriteria
from catalog import build_catalog
from providers.airports import COUNTRY_AIRPORTS, FLIGHT_WEEKDAYS
from schemas import DEPARTURE_CITIES, SUPPORTED_COUNTRIES

TODAY = date.today()
OPT = RouteAndBudgetOptimizerAgent(build_catalog(), 500)


def next_weekday(weekday: int, after_days: int = 40) -> date:
    day = TODAY + timedelta(days=after_days)
    while day.weekday() != weekday:
        day += timedelta(days=1)
    return day


def italy(check_in: date, origin: str = "Astana"):
    return OPT.run(SearchCriteria("Italy", origin, check_in, 6, 1, (), 0), TODAY)


# ── the schedule itself ──────────────────────────────────────────────────────
def test_every_destination_airport_has_a_realistic_weekly_schedule():
    for country, airports in COUNTRY_AIRPORTS.items():
        for iata in airports:
            days = FLIGHT_WEEKDAYS[iata]
            assert 2 <= len(days) <= 6 and len(set(days)) == len(days) and all(0 <= d <= 6 for d in days), iata
    for iata in ("AYT", "DXB", "SSH"):                      # resort charters fly 4-6 times a week
        assert 4 <= len(FLIGHT_WEEKDAYS[iata]) <= 6
    assert FLIGHT_WEEKDAYS["FCO"] == (1, 3, 5) and FLIGHT_WEEKDAYS["RMI"] == (2, 5)     # Rome Tue/Thu/Sat, Rimini Wed/Sat
    assert len(FLIGHT_WEEKDAYS["MLE"]) <= 3 and len(FLIGHT_WEEKDAYS["EZE"]) == 3


def test_a_day_the_route_does_not_fly_moves_to_the_nearest_departure():
    friday = next_weekday(4)
    assert pe.nearest_flight_date(friday, "Astana", "Italy", "FCO", TODAY) == friday + timedelta(days=1)   # Thu and Sat tie: the later one
    assert pe.nearest_flight_date(friday + timedelta(days=1), "Astana", "Italy", "FCO", TODAY).weekday() == 5   # Saturday flies
    monday = next_weekday(0)
    assert pe.nearest_flight_date(monday, "Astana", "Italy", "FCO", TODAY) == monday + timedelta(days=1)    # Tue is closer than Sat
    assert pe.nearest_flight_date(monday, "Astana", "Italy", "RMI", TODAY).weekday() in (2, 5)
    assert pe.nearest_flight_date(TODAY, "Astana", "Italy", "FCO", TODAY) >= TODAY                          # never a day in the past


@pytest.mark.parametrize("country", SUPPORTED_COUNTRIES)
@pytest.mark.parametrize("origin", DEPARTURE_CITIES)
def test_nearby_dates_are_real_flying_days_without_runs_of_consecutive_days(country, origin):
    hotel = next(h for h in OPT.catalog if h.country == country)
    airport = hotel.airport_code or None
    days = set(pe.flight_weekdays(origin, country, airport))
    selected = pe.nearest_flight_date(TODAY + timedelta(days=60), origin, country, airport, TODAY)
    dates = pe.flight_dates_around(selected, origin, country, airport, TODAY)
    assert len(dates) == 7 and dates == sorted(set(dates)) and selected in dates
    assert all(d.weekday() in days and d >= TODAY for d in dates)
    if len(days) <= 3:                                                   # a 2-3 flights-a-week route never shows 3 days in a row
        assert all(b - a >= timedelta(days=1) for a, b in zip(dates, dates[1:]))
        assert not any(dates[i + 2] - dates[i] == timedelta(days=2) and dates[i + 1] - dates[i] == timedelta(days=1)
                       for i in range(len(dates) - 2))


def test_the_window_near_today_still_has_seven_future_departures():
    start = pe.nearest_flight_date(TODAY + timedelta(days=1), "Astana", "Italy", "FCO", TODAY)
    dates = pe.flight_dates_around(start, "Astana", "Italy", "FCO", TODAY)
    assert len(dates) == 7 and dates[0] >= TODAY and start in dates     # never a past day; with nothing earlier the window slides forward


# ── cards ────────────────────────────────────────────────────────────────────
def test_card_dates_follow_the_schedule_and_report_the_adjustment():
    friday = next_weekday(4)
    result = italy(friday)
    assert result.status == "OK" and result.options
    for option in result.options:
        days = set(pe.flight_weekdays("Astana", "Italy", option.airport_code or None))
        assert option.check_in.weekday() in days and option.flight.departure_date == option.check_in
        assert option.date_adjusted_from == friday
        assert len(option.flexible_dates) == 7 and sum(f.is_selected for f in option.flexible_dates) == 1
        assert all(f.check_in.weekday() in days for f in option.flexible_dates)
        assert [f.offset_days for f in option.flexible_dates] == [(f.check_in - option.check_in).days for f in option.flexible_dates]
        assert option.check_out == option.check_in + timedelta(days=6)
    saturday = next_weekday(5)                                    # a flying day for Rome AND Rimini: nothing to adjust
    assert all(o.date_adjusted_from is None and o.check_in == saturday for o in italy(saturday).options)


def test_each_departure_day_has_its_own_flight_times_number_and_duration():
    option = italy(next_weekday(5)).options[0]
    flights = {f.check_in: pe.build_flight("Astana", "Italy", f.check_in, f.check_out, 1, [], 500, airport=option.airport_code or None)
               for f in option.flexible_dates}
    weekdays = {d.weekday() for d in flights}
    assert len(weekdays) >= 2                                     # a timetable: every flying weekday has its own flight
    assert len({(fl.departure_time, fl.flight_number_outbound, fl.duration) for fl in flights.values()}) == len(weekdays)
    same = pe.build_flight("Astana", "Italy", option.check_in, option.check_out, 1, [], 500, airport=option.airport_code or None)
    again = pe.build_flight("Astana", "Italy", option.check_in, option.check_out, 1, [], 500, airport=option.airport_code or None)
    assert same == again                                         # deterministic: the same day always shows the same flight
    # the same weekday a week later flies the same schedule (it is a weekly timetable)
    week = pe.build_flight("Astana", "Italy", option.check_in + timedelta(days=7), option.check_out + timedelta(days=7), 1, [], 500,
                           airport=option.airport_code or None)
    assert (week.departure_time, week.flight_number_outbound, week.duration) == (same.departure_time, same.flight_number_outbound, same.duration)


# ── reprice: clicking a date changes the price AND the flight ────────────────
def test_reprice_to_another_nearby_date_updates_price_and_flight(client):
    option = italy(next_weekday(5)).options[0]
    body = dict(hotel_id=option.id, check_in=option.check_in.isoformat(), nights=6, adults=1, meal_plan=option.meal_plan,
                room_id=option.room_id)
    base = client.post("/api/v1/reprice", json=body)
    assert base.status_code == 200
    base = base.json()
    seen = set()
    for fd in option.flexible_dates:
        r = client.post("/api/v1/reprice", json={**body, "check_in": fd.check_in.isoformat()}).json()
        assert r["price"]["check_in"] == fd.check_in.isoformat() and r["price"]["total_price_kzt"] == fd.total_price_kzt
        assert r["flight"]["departure_date"] == fd.check_in.isoformat()
        assert r["flight"]["return_date"] == fd.check_out.isoformat()
        assert r["price"]["total_price_kzt"] - r["price"]["hotel_price_kzt"] - r["price"]["meal_price_kzt"] == r["flight"]["flight_price_kzt"]
        assert [d["check_in"] for d in r["flexible_dates"]] and r["date_adjusted_from"] is None
        seen.add((r["flight"]["departure_time"], r["flight"]["flight_number_outbound"], r["flight"]["duration"]))
    assert len(seen) == len({f.check_in.weekday() for f in option.flexible_dates}) >= 2      # another day, another flight
    assert base["flight"]["departure_date"] == option.check_in.isoformat()


def test_reprice_moves_a_non_flying_date_and_says_so(client):
    option = italy(next_weekday(5)).options[0]
    friday = next_weekday(4)
    r = client.post("/api/v1/reprice", json=dict(hotel_id=option.id, check_in=friday.isoformat(), nights=6, adults=1,
                                                  meal_plan=option.meal_plan)).json()
    days = set(pe.flight_weekdays("Astana", "Italy", option.airport_code or None))
    moved = date.fromisoformat(r["price"]["check_in"])
    assert moved.weekday() in days and abs((moved - friday).days) <= 2 and r["date_adjusted_from"] == friday.isoformat()
    assert r["flight"]["departure_date"] == moved.isoformat()
    assert all(date.fromisoformat(f["check_in"]).weekday() in days for f in r["flexible_dates"])


# ── UI wiring ────────────────────────────────────────────────────────────────
def test_ui_shows_weekdays_the_adjustment_note_and_the_flight_of_the_chosen_day():
    from pathlib import Path

    static = Path(__file__).resolve().parent.parent / "static"
    js = (static / "app.js").read_text(encoding="utf-8")
    i18n = (static / "i18n.js").read_text(encoding="utf-8")
    pills = js[js.index("function flexPills"):js.index("// the guest asked for a day")]
    assert "weekdayShort(fd.check_in)" in pills and "data-action=\"flex\"" in pills        # 05.08 (Ср), one button per real departure
    assert "dateNote(h)" in js and "date_adjusted_from" in js[js.index("function applyReprice"):js.index("async function reprice")]
    assert js.count("${dateNote(h)}") == 2                                                 # the card and the details modal
    card_line = js[js.index('class="hotel-flight-line"'):js.index("isLiveFlight(f) ?")]
    assert "f.departure_time" in card_line and "f.arrival_time" in card_line               # the card line follows the chosen day
    assert "f.flight_number_outbound" in js[js.index("modal-flight-box-title"):js.index("mfb-sub")]
    assert i18n.count("date_adjusted:") == 3                                               # ru, en, kk


def test_abbreviated_adults_in_the_chat_are_understood(client):
    for text in ("италия 6 ночей 1 взр 7 августа", "италия 6 ночей 1 взр. 7 августа"):
        d = client.post("/api/agent/chat", json={"message": text, "lang": "ru", "history": []}).json()
        assert d["slots"]["adults"] == 1 and d["slots"]["nights"] == 6 and d["slots"]["destination_country"] == "Italy"
        assert d["results"], text                                  # all slots known: the cards come straight away
