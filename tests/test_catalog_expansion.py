"""Catalogue expansion: Argentina, 9 European countries, Montenegro and Phu Quoc (110 hotels, 22 destination groups, 20 countries)."""

from __future__ import annotations

import re
import sqlite3
from datetime import date, timedelta
from pathlib import Path

import pytest

import pricing_engine as pe
from agents.optimizer import RouteAndBudgetOptimizerAgent, SearchCriteria
from agents.rule_parser import parse_message
from catalog import build_catalog, cons, pros, summary, summary_kk
from catalog_copy import HOTEL_COPY
from catalog_data import CATALOG_DATA, NO_BEACH_M
from db import Database
from geo import find_destination, tokenize
from schemas import (
    CATALOG_DESTINATIONS,
    EUROPE_COUNTRIES,
    SCHENGEN_COUNTRIES,
    SUPPORTED_COUNTRIES,
    country_set,
)

ROOT = Path(__file__).resolve().parents[1]
NEW_COUNTRIES = ("Argentina", "Italy", "France", "Greece", "Czechia", "Hungary", "Cyprus", "Germany", "Austria")
TODAY = date(2026, 12, 5)
CHECK_IN = TODAY + timedelta(days=60)


@pytest.fixture(scope="module")
def catalog():
    return build_catalog()


@pytest.fixture(scope="module")
def optimizer(catalog):
    return RouteAndBudgetOptimizerAgent(catalog)


def _search(optimizer, country, nights=7, budget=0, city=None, prefs=(), origin="Almaty"):
    return optimizer.run(SearchCriteria(country=country, origin=origin, check_in=CHECK_IN, nights=nights, adults=2,
                                        children_ages=(), budget_kzt=budget, city=city, preferences=tuple(prefs)), TODAY)


# ── data integrity ───────────────────────────────────────────────────────────
def test_catalogue_has_110_hotels_in_22_destination_groups_and_20_countries(catalog):
    assert len(catalog) == 110 and len(CATALOG_DATA) == CATALOG_DESTINATIONS == 22
    assert all(len(g["hotels"]) == 5 for g in CATALOG_DATA)
    assert len({h.country for h in catalog}) == len(SUPPORTED_COUNTRIES) == 20
    assert {h.country for h in catalog} == set(SUPPORTED_COUNTRIES)


def test_old_hotels_keep_their_ids_and_new_ones_follow(catalog):
    assert [h.id for h in catalog] == [f"htl-{i:03d}" for i in range(1, 111)]
    assert catalog[0].name == "Rixos Premium Belek" and catalog[49].name == "Majestic Hotel & Spa Barcelona"
    assert catalog[50].id == "htl-051" and catalog[50].name == "Alvear Palace Hotel"
    assert catalog[100].id == "htl-101" and catalog[100].name == "Avala Resort & Villas" and catalog[109].id == "htl-110"


def test_no_duplicate_ids_names_or_rooms_and_every_room_resolves(catalog):
    assert len({h.id for h in catalog}) == len({h.name for h in catalog}) == 110
    for h in catalog:
        room_ids = [r.id for r in h.rooms]
        assert len(room_ids) == len(set(room_ids)) >= 3, h.name
        for r in h.rooms:                                   # no dangling room_id: every room can be priced
            q = pe.price_package(h, origin="Almaty", check_in=CHECK_IN, nights=7, adults=2, children_ages=[],
                                 meal_plan=h.base_meal, room_id=r.id, kzt_per_usd=500)
            assert q.total_price_kzt > 0 and q.room_id == r.id


def test_new_hotels_have_realistic_room_price_steps_and_text(catalog):
    for h in catalog[50:]:
        mult = [r.price_multiplier for r in h.rooms]
        assert mult == sorted(mult) and mult[0] == 0 and mult[-1] >= 0.5, h.name
        assert h.name in HOTEL_COPY, h.name
        ru, en, kk = HOTEL_COPY[h.name]
        assert all(len(x) > 80 for x in (ru, en, kk)), h.name
        assert summary(h) == (en, ru) and summary_kk(h) == kk
        assert "Altolite" not in ru + en + kk
        assert h.tags and h.airport_code and h.stars in (3, 4, 5)


def test_new_hotels_only_make_claims_the_data_supports(catalog):
    for h in catalog[50:]:
        if h.distance_beach_m > 300:
            assert not {"Private Beach", "Sandy Beach", "Beachfront (First Line)"} & {a.value for a in h.amenities}, h.name
        if h.distance_beach_m >= NO_BEACH_M:                # a city hotel is never sold as a beach hotel
            assert "пляжный отдых" not in h.tags, h.name
            assert "no beach" in " ".join(pros(h)[0]).lower()
        else:
            assert "пляжный отдых" in h.tags, h.name


def test_visa_notes_follow_the_rules_for_kazakhstan_citizens(catalog):
    by_country = {}
    for h in catalog[50:]:
        by_country.setdefault(h.country, h)
    ar = by_country["Argentina"]
    assert "Visa-free" in " ".join(pros(ar)[0]) and "Безвиз" in " ".join(pros(ar)[1])
    assert not any("visa" in c.lower() for c in cons(ar)[0])
    for country in SCHENGEN_COUNTRIES:
        if country in by_country:
            assert any("Schengen" in c for c in cons(by_country[country])[0]), country
    assert any("Pro-Visa" in c for c in cons(by_country["Cyprus"])[0])


def test_price_bands_for_two_from_almaty(catalog):
    totals = {}
    for h in catalog[50:]:
        q = pe.price_package(h, origin="Almaty", check_in=CHECK_IN, nights=7, adults=2, children_ages=[],
                             meal_plan=h.base_meal, room_id=None, kzt_per_usd=500)
        totals[h.name] = (h, q.total_price_kzt)
    europe = [(h, t) for h, t in totals.values() if h.country in EUROPE_COUNTRIES]
    assert all(850_000 <= t <= 2_300_000 for h, t in europe if h.stars <= 4), [(h.name, t) for h, t in europe if h.stars <= 4]
    assert all(t >= 1_700_000 for h, t in europe if h.stars == 5), [(h.name, t) for h, t in europe if h.stars == 5]
    argentina = [t for h, t in totals.values() if h.country == "Argentina"]
    assert min(argentina) >= 2_000_000 and max(argentina) >= 3_000_000      # long-haul premium


# ── flights ──────────────────────────────────────────────────────────────────
def _flight(country, origin, nights, iata):
    return pe.build_flight(origin, country, CHECK_IN, CHECK_IN + timedelta(days=nights), 2, [], 500, airport=iata)


@pytest.mark.parametrize("country,iata", [("Argentina", "EZE"), ("Italy", "FCO"), ("France", "CDG"), ("Greece", "HER"), ("Czechia", "PRG"),
                                          ("Hungary", "BUD"), ("Cyprus", "LCA"), ("Germany", "MUC"), ("Austria", "VIE")])
@pytest.mark.parametrize("origin", ["Astana", "Almaty", "Shymkent"])
def test_flights_exist_for_every_new_country_and_origin(country, iata, origin):
    f = _flight(country, origin, 7, iata)
    assert f.arrival_airport == iata and f.departure_airport in ("NQZ", "ALA", "CIT")
    assert f.flight_price_kzt > 0 and f.duration
    assert f.return_date == CHECK_IN + timedelta(days=7)


def test_secondary_airports_are_routable(catalog):
    for iata in ("IGR", "RMI", "NCE", "RHO", "BER"):
        h = next(x for x in catalog if x.airport_code == iata)
        assert _flight(h.country, "Almaty", 7, iata).arrival_airport == iata
    ar = _flight("Argentina", "Almaty", 10, "EZE")
    assert ar.stops >= 1 and "h" in ar.duration and int(ar.duration.split("h")[0]) >= 18      # a real long-haul journey


# ── search: Argentina ────────────────────────────────────────────────────────
@pytest.mark.parametrize("text", ["Я в Аргентину хочу", "хочу в Аргентину", "Аргентина на 10 ночей из Алматы", "Аргентинаға тур", "Argentina trip"])
def test_argentina_phrases_resolve(text):
    assert parse_message(text, today=TODAY).raw["destination_country"] == "Argentina"


def test_argentina_10_nights_from_almaty_returns_real_options(optimizer):
    parsed = parse_message("Аргентина на 10 ночей из Алматы", today=TODAY)
    assert parsed.raw["nights"] == 10 and parsed.raw["departure_city"] == "Almaty"
    r = _search(optimizer, "Argentina", nights=10)
    assert r.status == "OK" and 3 <= len(r.options) <= 5
    assert {o.country for o in r.options} == {"Argentina"}
    assert {o.airport_code for o in r.options} <= {"EZE", "IGR"}
    assert all(o.flight.arrival_airport == o.airport_code for o in r.options)
    assert all(o.total_price_kzt >= 2_000_000 for o in r.options)
    assert all(o.tags for o in r.options)
    r2 = _search(optimizer, "Argentina", nights=10, budget=500_000)
    assert r2.status == "BUDGET_MISMATCH" and r2.min_required_kzt > 500_000


# ── search: Europe and cities, RU + KK ───────────────────────────────────────
@pytest.mark.parametrize("text,country,city", [
    ("в Прагу на 5 ночей", "Czechia", "Prague"), ("Прагаға 5 түнге", "Czechia", "Prague"),
    ("Барселона", "Spain", "Barcelona"), ("Барселонаға тур", "Spain", "Barcelona"),
    ("тур в Париж", "France", "Paris"), ("Парижге бару", "France", "Paris"),
    ("Рим на неделю", "Italy", "Rome"), ("Римге тур", "Italy", "Rome"),
    ("Лазурный берег", "France", "Nice"), ("Ираклион", "Greece", "Crete"), ("Родос", "Greece", "Rhodes"),
    ("Будапешт", "Hungary", "Budapest"), ("Мюнхен", "Germany", "Munich"), ("Берлин", "Germany", "Berlin"),
    ("Вена", "Austria", "Vienna"), ("Айя-Напа", "Cyprus", "Ayia Napa"), ("Лимассол", "Cyprus", "Limassol"),
    ("Игуасу", "Argentina", "Iguazu"), ("Buenos Aires", "Argentina", "Buenos Aires"), ("Льорет-де-Мар", "Spain", "Costa Brava"),
])
def test_city_and_case_forms_resolve(text, country, city):
    c, ci, unsupported = find_destination(tokenize(text.lower()))
    assert (c, ci, unsupported) == (country, city, None), text


@pytest.mark.parametrize("text", ["в Европу на море", "хочу в Европу", "Еуропаға теңізге демалыс", "Europe by the sea", "Европа"])
def test_europe_group_request(text):
    assert parse_message(text, today=TODAY).raw["destination_country"] == "Europe"


def test_europe_at_the_sea_shows_a_balanced_seaside_selection(optimizer):
    parsed = parse_message("в Европу на море", today=TODAY)
    assert parsed.raw["preferences"] == ["beachfront"]
    r = _search(optimizer, "Europe", budget=2_200_000, prefs=parsed.raw["preferences"])
    assert r.status == "OK" and len(r.options) == 5
    assert len({o.country for o in r.options}) >= 4                    # a spread across countries, not five Spanish hotels
    assert {o.country for o in r.options} <= set(EUROPE_COUNTRIES)
    assert all(o.distance_beach_m < 1000 for o in r.options)           # the sea was asked for
    assert all(o.total_price_kzt <= 2_200_000 for o in r.options)


def test_europe_without_budget_still_answers(optimizer):
    r = _search(optimizer, "Europe")
    assert r.status == "OK" and len({o.country for o in r.options}) >= 3


@pytest.mark.parametrize("country,city", [("Czechia", "Prague"), ("Spain", "Barcelona"), ("France", "Paris"), ("Italy", "Rome")])
def test_european_city_searches_return_hotels_in_that_country(optimizer, country, city):
    r = _search(optimizer, country, nights=5, city=city)
    assert r.status == "OK" and r.options and {o.country for o in r.options} == {country}
    assert r.options[0].resort.lower() in (city.lower(), "barcelona coast")      # the requested city ranks first


def test_region_helper():
    assert country_set("Europe") == EUROPE_COUNTRIES and country_set("Turkey") == ("Turkey",)


# ── unsupported destinations ─────────────────────────────────────────────────
@pytest.mark.parametrize("text,code", [("Бразилия", "Brazil"), ("хочу в Японию", "Japan"), ("Tokyo", "Japan")])
def test_unsupported_countries_are_recognised(text, code):
    assert find_destination(tokenize(text.lower())) == (None, None, code)


@pytest.mark.parametrize("lang", ["ru", "en", "kk"])
def test_unsupported_answer_is_polite_and_offers_two_ways_forward(lang):
    from agents import messages as msg
    text = msg.render(lang, "unsupported_destination", name="Brazil", list=msg.country_list(lang))
    from schemas import SUPPORTED_COUNTRIES as _supported
    assert str(len(_supported)) == "20" and "20" in text and ("Argentin" in text or "Аргентин" in text) and "Brazil" in text
    assert text.count("1)") == 1 and text.count("2)") == 1


# ── database top-up ──────────────────────────────────────────────────────────
def test_seed_tops_up_missing_hotels_without_touching_stored_ones(tmp_path, catalog):
    db = Database(tmp_path / "prod.db")
    db.migrate()
    assert db.seed_hotels(catalog[:50]) == 50                           # the production DB before this release
    with db.session() as conn:
        conn.execute("UPDATE hotels SET name = 'EDITED BY MANAGER' WHERE hotel_id = 'htl-007'")
        edited = db.load_hotels()[10].model_copy(update={"base_price_kzt": 123_456})
        conn.execute("UPDATE hotels SET data = ? WHERE hotel_id = ?", (edited.model_dump_json(), edited.id))
    assert db.seed_hotels(catalog[:100]) == 50                          # the first expansion: only the 50 new hotels are inserted
    assert db.count_hotels() == 100
    assert db.seed_hotels(catalog) == 10                                # the second one: Montenegro + Phu Quoc
    assert db.seed_hotels(catalog) == 0                                 # idempotent
    assert db.count_hotels() == 110
    stored = {h.id: h for h in db.load_hotels()}
    assert stored["htl-011"].base_price_kzt == 123_456                   # manager's price survived
    with db.session() as conn:
        assert conn.execute("SELECT name FROM hotels WHERE hotel_id='htl-007'").fetchone()[0] == "EDITED BY MANAGER"
    assert {h.country for h in stored.values()} == set(SUPPORTED_COUNTRIES)


def test_old_rows_without_tags_still_load(tmp_path, catalog):
    db = Database(tmp_path / "old.db")
    db.migrate()
    old = catalog[0].model_dump(mode="json")
    old.pop("tags")
    import json
    with db.session() as conn:
        conn.execute("INSERT INTO hotels (hotel_id, country, name, data) VALUES (?, ?, ?, ?)",
                     ("htl-001", "Turkey", old["name"], json.dumps(old)))
    assert db.load_hotels()[0].tags == []


# ── photos and backgrounds ───────────────────────────────────────────────────
def test_every_new_hotel_photo_is_a_local_file(catalog):
    for h in catalog[50:]:
        urls = list(h.gallery_images)
        assert urls[0] == h.image_url and len(set(urls)) == len(urls) >= 3, h.name
        for u in urls:
            assert u.startswith("/static/hotels/"), (h.name, u)
            f = ROOT / u.lstrip("/")
            assert f.is_file() and f.read_bytes()[:3] == b"\xff\xd8\xff" and f.stat().st_size > 20_000, (h.name, u)


def test_credits_file_covers_every_new_photo(catalog):
    credits = (ROOT / "static" / "hotels" / "CREDITS.md").read_text(encoding="utf-8")
    for h in catalog[50:]:
        for u in [h.image_url, *h.gallery_images]:
            assert u.rsplit("/", 1)[-1] in credits, u


@pytest.mark.parametrize("slug", ["argentina", "italy", "france", "greece", "czechia", "hungary", "cyprus", "germany", "austria", "europe"])
def test_backdrops_exist_for_new_countries_and_europe(slug):
    jpg = ROOT / "static" / "countries" / f"{slug}.jpg"
    assert jpg.is_file() and 40_000 < jpg.stat().st_size < 400_000 and jpg.read_bytes()[:3] == b"\xff\xd8\xff"
    svg = (ROOT / "static" / "countries" / f"{slug}.svg").read_text(encoding="utf-8")
    assert svg.lstrip().startswith("<svg") and "http" not in svg.replace('xmlns="http://www.w3.org/2000/svg"', "")
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert f"'{slug}'" in js


def test_frontend_maps_cover_the_new_countries_and_resorts(catalog):
    i18n = (ROOT / "static" / "i18n.js").read_text(encoding="utf-8")
    for c in (*NEW_COUNTRIES, "Europe"):
        assert f"{c}:" in i18n
    for resort in {h.resort for h in catalog[50:]}:
        assert resort in i18n, resort


def test_frontend_safe_url_lets_local_static_photos_through(catalog):
    """Regression: safeUrl() once accepted only https, so local hotel photos fell back to the placeholder."""
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    fn = js[js.index("function safeUrl"):js.index("const fmtNum")]
    assert r"\/static\/" in fn and "https:" in fn
    pattern = re.compile(r"^/static/[\w./-]+$")
    assert all(pattern.match(u) for h in catalog[50:] for u in h.gallery_images)
    assert not pattern.match("//evil.example/static/x.jpg") and "includes('..')" in fn
