"""Release 4: Aktau (SCO), Aktobe (AKX) and Karaganda (KGF) as first-class departure cities."""

from datetime import date

import pytest

import pricing_engine as pe
from agents import messages as msg
from agents.rule_parser import parse_message
from schemas import DEPARTURE_CITIES, SUPPORTED_COUNTRIES
from tests.conftest import future

TODAY = date(2026, 12, 1)
NEW = {"Aktau": "SCO", "Aktobe": "AKX", "Karaganda": "KGF"}


def P(text):
    return parse_message(text, today=TODAY)


@pytest.mark.parametrize("text,city", [
    ("Тур в Турцию из Актау на 7 ночей", "Aktau"),
    ("вылет из Актобе в Дубай", "Aktobe"),
    ("Отдых в Таиланде из Караганды, 2 взрослых", "Karaganda"),
    ("Dubai trip from Aktau for 5 nights", "Aktau"),
    ("Holiday from Aktobe to Antalya", "Aktobe"),
    ("Maldives from Karaganda, 2 adults", "Karaganda"),
    ("Актаудан Түркияға 7 түнге", "Aktau"),
    ("Ақтөбеден Дубайға 5 түнге", "Aktobe"),
    ("Қарағандыдан Тайландқа", "Karaganda"),
    ("рейс из SCO в Анталью", "Aktau"),
    ("flight from KGF to Dubai", "Karaganda"),
    ("from AKX to Bali", "Aktobe"),
])
def test_rule_parser_recognises_the_new_departure_cities(text, city):
    result = P(text)
    assert result.slots.departure_city == city
    assert not any("unsupported_departure" in str(i) for i in result.issues)


def test_known_cities_are_no_longer_reported_as_unsupported_departures():
    from geo import _OTHER_DEPARTURES

    assert not {"Aktau", "Aktobe", "Karaganda"} & set(_OTHER_DEPARTURES.values())
    assert P("из Москвы в Дубай").slots.departure_city != "Aktau"


def test_destination_mention_is_not_taken_for_an_origin():
    assert P("Хочу в Актау").slots.departure_city is None


def test_all_six_cities_are_offered_to_the_frontend(client):
    meta = client.get("/api/v1/meta").json()
    assert meta["departure_cities"] == ["Astana", "Almaty", "Shymkent", "Aktau", "Aktobe", "Karaganda"]
    assert tuple(meta["departure_cities"]) == DEPARTURE_CITIES


def test_airport_codes_and_factors_cover_every_city():
    for city, code in NEW.items():
        assert pe.ORIGIN_IATA[city] == code and pe.ORIGIN_FACTOR[city] > 1.0
    assert set(pe.ORIGIN_IATA) == set(DEPARTURE_CITIES) == set(pe.ORIGIN_FACTOR)


@pytest.mark.parametrize("origin", sorted(NEW))
def test_every_catalog_country_is_priced_from_the_new_cities(origin):
    depart, back = future(), future(47)
    for country in SUPPORTED_COUNTRIES:
        flight = pe.build_flight(origin, country, depart, back, 2, [], 500)
        assert flight.departure_airport == NEW[origin] and flight.departure_city == origin
        assert flight.flight_price_kzt > 0 and flight.duration
        assert pe.flight_cost(origin, country, 2, [], depart) == flight.flight_price_kzt


def test_aktau_is_cheaper_and_shorter_to_turkey_but_dearer_to_asia_than_astana():
    depart, back = date(2027, 3, 4), date(2027, 3, 11)       # a Thursday: weekday factor 1.0 for both
    turkey_nqz = pe.build_flight("Astana", "Turkey", depart, back, 1, [], 500)
    turkey_sco = pe.build_flight("Aktau", "Turkey", depart, back, 1, [], 500)
    assert turkey_sco.flight_price_kzt < turkey_nqz.flight_price_kzt
    assert _minutes(turkey_sco.duration) < _minutes(turkey_nqz.duration)
    assert pe.build_flight("Aktau", "Thailand", depart, back, 1, [], 500).flight_price_kzt > \
        pe.build_flight("Astana", "Thailand", depart, back, 1, [], 500).flight_price_kzt


def _minutes(duration: str) -> int:
    h, m = duration.replace("m", "").split("h")
    return int(h) * 60 + int(m)


@pytest.mark.parametrize("city", sorted(NEW))
def test_city_labels_exist_in_all_languages(city):
    for lang in ("ru", "en", "kk"):
        assert msg.CITY_NAMES[lang][city]
        assert msg.departure_label(lang, city)
    assert msg.CITY_FROM_RU[city]
    assert "Актау" in msg.departure_label("ru", "Aktau") and "Aktobe" in msg.departure_label("en", "Aktobe")


def test_unsupported_departure_messages_list_all_six_cities():
    for lang in ("ru", "en", "kk"):
        text = msg.T[lang]["unsupported_departure"]
        assert all(name in text for name in msg.CITY_NAMES[lang].values()), lang


def test_extractor_prompt_lists_the_new_cities():
    from agents import extractor

    source = open(extractor.__file__, encoding="utf-8").read()
    assert '"Aktau"' in source and '"Aktobe"' in source and '"Karaganda"' in source


@pytest.mark.parametrize("city,code,text", [
    ("Aktau", "SCO", "Dubai from Aktau for 7 nights, 2 adults, check in {iso}, budget 3 million tenge"),
    ("Karaganda", "KGF", "Dubai from Karaganda for 7 nights, 2 adults, check in {iso}, budget 3 million tenge"),
    ("Aktobe", "AKX", "Dubai from Aktobe for 7 nights, 2 adults, check in {iso}, budget 3 million tenge"),
])
def test_chat_flow_shows_the_new_city_and_airport_on_the_flight_card(client, city, code, text):
    body = client.post("/api/agent/chat", json={"message": text.format(iso=future().isoformat()), "lang": "en"}).json()
    assert body["state"] == "COMPLETE", body
    flight = body["results"][0]["flight"]
    assert flight["departure_city"] == city and flight["departure_airport"] == code
    assert all(h["flight"]["departure_airport"] == code for h in body["results"])
    assert client.get("/api/agent/session").json()["slots"]["departure_city"] == city


def test_flight_search_endpoint_accepts_the_new_origins(client):
    for city, code in NEW.items():
        r = client.get("/api/flights/search", params={"origin": city, "destination": "AYT",
                                                       "depart_date": future().isoformat(), "return_date": future(47).isoformat()})
        assert r.status_code == 200, (city, r.text)
        assert {o["departure_airport"] for o in r.json()["offers"]} == {code}
