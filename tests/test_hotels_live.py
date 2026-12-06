"""Live hotel layer (Hotellook-style cache.json): parsing, cache, timeout/circuit fallback, partner link, end to end."""

from __future__ import annotations

import asyncio
import time
from datetime import date, timedelta

import httpx
import pytest

from catalog import build_catalog
from providers.cache import TTLCache
from providers.hotels_live import (HotellookCacheProvider, HybridHotelService, LOCATION_BY_RESORT, booking_url,
                                   names_match, normalize_name)
from providers.schemas import HotelRateQuery
from tests.conftest import future, run, search_message

CATALOG = build_catalog()
DUBAI = [h for h in CATALOG if h.country == "UAE"]
ATLANTIS = next(h for h in CATALOG if h.id == "htl-011")
BASE = "https://hotels.test"


def rows(price=2500, name="Atlantis The Royal Dubai"):
    return [
        {"hotelId": 1001, "hotelName": name, "stars": 5, "priceFrom": price, "priceAvg": price + 400, "rating": 9.2},
        {"hotelId": 1002, "hotelName": "Some Unknown Inn", "stars": 3, "priceFrom": 90},
        {"hotelId": 1003, "hotelName": "", "priceFrom": 100},            # no name -> skipped
        {"hotelId": 1004, "hotelName": "Free Room", "priceFrom": 0},      # no price -> skipped
        "garbage",
    ]


def make_provider(handler, **kw):
    http = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return HotellookCacheProvider("tok", "mk77", base_url=BASE, http=http, **kw)


def ok_handler(calls=None, body=None):
    def handler(request: httpx.Request) -> httpx.Response:
        if calls is not None:
            calls.append(request)
        return httpx.Response(200, json=rows() if body is None else body)
    return handler


def stay(days_ahead=40, nights=7):
    cin = future(days_ahead)
    return cin, cin + timedelta(days=nights)


def query(**kw):
    cin, cout = stay()
    return HotelRateQuery(**{**dict(location="Dubai", check_in=cin, check_out=cout, adults=2), **kw})


# ── parsing & request ────────────────────────────────────────────────────────
def test_cache_json_is_parsed_and_malformed_rows_are_skipped():
    calls: list = []
    result = run(make_provider(ok_handler(calls)).search(query()))
    assert result.status == "ok" and [r.name for r in result.items] == ["Atlantis The Royal Dubai", "Some Unknown Inn"]
    top = result.items[0]
    assert top.price_total == 2500 and top.price_total_kzt == 2500 * 500 and top.nights == 7
    assert top.stars == 5 and top.rating == 4.6                       # 9.2 / 10 -> 4.6 / 5
    assert top.price_source == "live" and top.fetched_at is not None
    req = calls[0]
    assert req.url.path == "/api/v2/cache.json" and req.headers["x-access-token"] == "tok"
    assert req.url.params["location"] == "Dubai" and req.url.params["currency"] == "usd"
    assert req.url.params["checkIn"] == query().check_in.isoformat() and "tok" not in str(req.url)   # the token never goes in the URL


def test_provider_without_token_or_url_is_inactive_and_never_calls():
    calls: list = []
    http = httpx.AsyncClient(transport=httpx.MockTransport(ok_handler(calls)))
    assert not HotellookCacheProvider("", "m", base_url=BASE, http=http).is_active
    assert not HotellookCacheProvider("tok", "m", base_url="", http=http).is_active
    assert run(HotellookCacheProvider("", "m", base_url=BASE, http=http).search(query())).status == "empty" and not calls


@pytest.mark.parametrize("response", [httpx.Response(503), httpx.Response(200, text="<html>closed</html>"), httpx.Response(404)])
def test_upstream_errors_become_an_error_result(response):
    result = run(make_provider(lambda r: response).search(query()))
    assert result.status == "error" and result.items == []


def test_partner_link_carries_the_marker_dates_and_party():
    cin, cout = stay()
    url = booking_url("Dubai", cin, cout, 2, "816251")
    assert url.startswith("https://search.hotellook.com/hotels?")
    for part in ("destination=Dubai", f"checkIn={cin.isoformat()}", f"checkOut={cout.isoformat()}", "adults=2", "marker=816251"):
        assert part in url
    assert "marker" not in booking_url("Dubai", cin, cout, 2, "")


def test_name_matching():
    assert names_match("Atlantis The Royal Dubai", "Atlantis, The Royal")
    assert names_match("Rixos Premium Belek", "RIXOS  premium belek hotel")
    assert not names_match("Atlantis The Royal Dubai", "Atlantis The Palm")
    assert not names_match("Inn", "Inn Express Hotel Beach") and normalize_name("Malé Resort & Spa") == "maleresortandspa"
    assert set(LOCATION_BY_RESORT) >= {h.resort for h in CATALOG}      # every catalog resort has an upstream destination


# ── service: cache, timeout, circuit, fallback ───────────────────────────────
def service(handler, **kw):
    return HybridHotelService(make_provider(handler), **kw)


def rates(svc, hotels=DUBAI, **kw):
    cin, _ = stay()
    return run(svc.rates_for(hotels, check_in=cin, nights=7, adults=2, **kw))


def test_live_rate_is_matched_to_the_catalog_hotel_with_a_booking_link():
    out = rates(service(ok_handler()))
    assert set(out) == {"htl-011"}                                      # only the catalog hotel the upstream knows
    rate = out["htl-011"]
    assert rate.price_total_kzt == 2500 * 500 and rate.price_source == "live"
    assert "marker=mk77" in rate.booking_url and "Atlantis" in rate.booking_url and "adults=2" in rate.booking_url


def test_second_lookup_is_served_from_the_cache_as_cached_live():
    calls: list = []
    svc = service(ok_handler(calls))
    first, second = rates(svc), rates(svc)
    assert len(calls) == 1 and svc.cache.upstream_calls == 1
    assert first["htl-011"].price_source == "live" and second["htl-011"].price_source == "cached_live"


def test_cache_ttl_is_30_minutes_and_stale_data_is_served_while_the_upstream_fails():
    clock = [0.0]
    cache = TTLCache(clock=lambda: clock[0])
    state = {"fail": False}
    calls: list = []

    def handler(request):
        calls.append(1)
        return httpx.Response(503) if state["fail"] else httpx.Response(200, json=rows())

    svc = HybridHotelService(make_provider(handler), cache=cache, ttl_s=1800)
    assert rates(svc)["htl-011"].price_source == "live"
    clock[0] = 1700
    rates(svc)
    assert len(calls) == 1                                              # still fresh inside the 30 minutes
    clock[0] = 1900
    state["fail"] = True
    stale = rates(svc)                                                  # expired + upstream down -> last good answer, flagged
    assert len(calls) == 2 and stale["htl-011"].stale is True and stale["htl-011"].price_source == "cached_live"


def test_a_slow_upstream_cannot_slow_the_search_down():
    async def slow(request):
        await asyncio.sleep(5)
        return httpx.Response(200, json=rows())

    svc = HybridHotelService(make_provider(slow), timeout_s=0.2)
    started = time.monotonic()
    assert rates(svc) == {} and time.monotonic() - started < 1.5
    assert rates(service(ok_handler()), budget_s=0.0) == {}            # no time budget left -> catalog, no call at all


def test_timeout_is_capped_at_three_seconds():
    assert service(ok_handler(), timeout_s=30).timeout_s == 3.0 and make_provider(ok_handler(), timeout_s=30).timeout_s == 3.0


def test_circuit_opens_after_repeated_failures():
    calls: list = []

    def broken(request):
        calls.append(1)
        return httpx.Response(500)

    svc = service(broken)
    for day in range(3):                                                 # distinct stays, so the negative cache does not absorb them
        run(svc.rates_for(DUBAI, check_in=future(40 + day), nights=7, adults=2))
    assert svc.breaker.is_open and len(calls) == 3
    run(svc.rates_for(DUBAI, check_in=future(70), nights=7, adults=2))
    assert len(calls) == 3                                               # open circuit: no further upstream calls


def test_empty_answer_means_catalog_prices():
    assert rates(service(ok_handler(body=[]))) == {}
    assert rates(service(ok_handler(body={"unexpected": True}))) == {}


# ── end to end through the API ───────────────────────────────────────────────
def hotels_http(calls=None, status=200):
    def handler(request: httpx.Request) -> httpx.Response:
        if request.url.host == "hotels.test":
            if calls is not None:
                calls.append(request)
            return httpx.Response(status, json=rows()) if status == 200 else httpx.Response(status)
        return httpx.Response(404)                                     # flights: no live data -> indicative
    return httpx.AsyncClient(transport=httpx.MockTransport(handler))


def live_hotels_client(client_factory, http=None, **kw):
    return client_factory(travelpayouts_token="tok", travelpayouts_marker="mk77", hotels_live_enabled=True,
                          hotels_live_base_url=BASE, http_client=http or hotels_http(), **kw)


def search(client, **kw):
    return client.post("/api/agent/chat", json={"message": search_message(future().isoformat(), **kw), "lang": "en"}).json()


def test_search_card_shows_the_live_hotel_price_badge_and_partner_link(client_factory):
    client = live_hotels_client(client_factory)
    cards = {c["id"]: c for c in search(client)["results"]}
    atlantis = cards["htl-011"]
    assert atlantis["hotel_price_source"] in ("live", "cached_live") and atlantis["hotel_fetched_at"]
    assert "search.hotellook.com/hotels" in atlantis["booking_url"] and "marker=mk77" in atlantis["booking_url"]
    assert atlantis["rating"] == 4.6 and atlantis["stars"] == 5        # live rating / stars enrich the card
    assert atlantis["hotel_price_kzt"] == pe_hotel_price(ATLANTIS, 2500 * 500, 7, room_id=atlantis["room_id"])
    others = [c for i, c in cards.items() if i != "htl-011"]
    assert all(c["hotel_price_source"] == "indicative" and c["booking_url"] is None for c in others)   # catalog fallback per hotel


def pe_hotel_price(hotel, total_kzt, nights, room_id):
    import pricing_engine as pe
    live = pe.apply_live_hotel_rate(hotel, total_kzt, nights)
    room = next(r for r in live.rooms if r.id == room_id)
    return pe.round100(live.base_price_kzt * nights / 7.0 * pe.guest_multiplier(2, []) * (1.0 + room.price_multiplier))


def test_reprice_and_lead_use_the_same_live_hotel_price_as_the_card(client_factory):
    client = live_hotels_client(client_factory)
    card = next(c for c in search(client)["results"] if c["id"] == "htl-011")
    body = dict(hotel_id="htl-011", nights=7, adults=2, check_in=card["check_in"], meal_plan=card["meal_plan"], room_id=card["room_id"])
    quote = client.post("/api/v1/reprice", json=body).json()["price"]
    assert quote["hotel_price_kzt"] == card["hotel_price_kzt"] and quote["total_price_kzt"] == card["total_price_kzt"]
    lead = client.post("/api/leads", json={**body, "client_name": "Aliya Nurova", "phone": "+7 701 999 88 77", "privacy_consent": True}).json()
    assert lead["total_price_kzt"] == card["total_price_kzt"]


def test_upstream_down_falls_back_to_the_catalog_prices(client_factory, client):
    broken = live_hotels_client(client_factory, http=hotels_http(status=503))
    got = search(broken)["results"]
    expected = {c["id"]: c for c in search(client)["results"]}
    assert got and all(c["hotel_price_source"] == "indicative" and c["booking_url"] is None for c in got)
    assert all(c["total_price_kzt"] == expected[c["id"]]["total_price_kzt"] for c in got if c["id"] in expected)


def test_layer_is_off_by_default_even_with_a_token(client_factory):
    calls: list = []
    c = client_factory(travelpayouts_token="tok", http_client=hotels_http(calls))
    assert c.app.state.hotel_live is None and not calls
    assert all(card["hotel_price_source"] == "indicative" for card in search(c)["results"])
