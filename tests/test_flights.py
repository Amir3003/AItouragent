"""Audit CRIT-08 / MAJ-13: async flight search, token cache, strict params, one tariff source."""


import httpx

import pricing_engine as pe
from flight_service import FlightService
from schemas import FlightSearchParams
from tests.conftest import future, make_settings, run


def params(**over):
    base = dict(origin="Astana", destination="DXB", depart_date=future(), return_date=future(47), adults=2, children=0)
    base.update(over)
    return FlightSearchParams(**base)


def test_endpoint_returns_indicative_offers_from_the_shared_engine(client):
    r = client.get("/api/flights/search", params={"origin": "Almaty", "destination": "AYT", "depart_date": future().isoformat(),
                                                   "return_date": future(47).isoformat(), "adults": 2, "children": 1})
    assert r.status_code == 200
    body = r.json()
    assert body["source"] == "INDICATIVE" and len(body["offers"]) == 3
    expected = pe.build_flight("Almaty", "Turkey", future(), future(47), 2, [7], 500)
    assert body["offers"][0]["flight_price_kzt"] == expected.flight_price_kzt
    assert all(o["stops"] == 0 for o in body["offers"])


def test_flights_params_are_validated(client):
    base = {"origin": "Astana", "destination": "DXB", "depart_date": future().isoformat(), "return_date": future(47).isoformat()}
    assert client.get("/api/flights/search", params=base).status_code == 200
    for patch in ({"depart_date": "2020-01-01"}, {"depart_date": "garbage"}, {"return_date": future(39).isoformat()},
                  {"adults": 7}, {"adults": 0}, {"children": 6}, {"destination": "XXXX"}, {"destination": "D1"},
                  {"origin": "<script>"}, {"return_date": future(200).isoformat()}, {"unknown": "x"}):
        assert client.get("/api/flights/search", params={**base, **patch}).status_code == 422, patch
    assert client.get("/api/flights/search", params={**base, "origin": "Moscow"}).status_code == 422
    assert client.get("/api/flights/search", params={**base, "destination": "ZZZ"}).status_code == 422


def _amadeus_offer():
    return {"id": "1", "itineraries": [
        {"duration": "PT4H50M", "segments": [{"departure": {"iataCode": "NQZ", "at": f"{future()}T06:20:00"},
                                              "arrival": {"iataCode": "DXB", "at": f"{future()}T11:10:00"},
                                              "carrierCode": "FZ", "number": "712", "aircraft": {"code": "7M8"}}]},
        {"duration": "PT4H55M", "segments": [{"departure": {"iataCode": "DXB", "at": f"{future(47)}T13:00:00"},
                                              "arrival": {"iataCode": "NQZ", "at": f"{future(47)}T18:55:00"},
                                              "carrierCode": "FZ", "number": "713"}]}],
        "price": {"currency": "USD", "grandTotal": "840.50"}}


def test_amadeus_token_is_cached_and_offers_are_normalized(tmp_path):
    calls = {"token": 0, "search": 0}

    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.path.endswith("/oauth2/token"):
            calls["token"] += 1
            return httpx.Response(200, json={"access_token": "tok", "expires_in": 1799})
        calls["search"] += 1
        assert request.headers["authorization"] == "Bearer tok"
        return httpx.Response(200, json={"data": [_amadeus_offer(), {"broken": True}], "dictionaries": {"carriers": {"FZ": "Flydubai"}}})

    settings = make_settings(tmp_path, amadeus_client_id="id", amadeus_client_secret="secret")

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            svc = FlightService(settings, http)
            return [await svc.search(params()), await svc.search(params())]

    first, second = run(go())
    assert calls == {"token": 1, "search": 2}                       # token fetched once, reused
    assert first["source"] == "AMADEUS" and len(first["offers"]) == 1  # malformed offer skipped
    offer = first["offers"][0]
    assert offer.airline == "Flydubai" and offer.flight_price_kzt == round(840.50 * 500) and offer.duration == "4h 50m"


def test_amadeus_failure_falls_back_to_indicative(tmp_path):
    def handler(request):
        return httpx.Response(500)

    settings = make_settings(tmp_path, amadeus_client_id="id", amadeus_client_secret="secret")

    async def go():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            return await FlightService(settings, http).search(params())

    result = run(go())
    assert result["source"] == "INDICATIVE" and "unavailable" in result["note"]
