"""Provider layer: Travelpayouts mapping (mocked v3 responses), TTL cache, circuit breaker + timeouts,
local fallback, live-fare pricing end to end, and the catalog photo set."""

from __future__ import annotations

import asyncio
import os
import re
import time
from collections import Counter
from datetime import date, datetime, timedelta, timezone

import httpx
import pytest

import pricing_engine as pe
from agents.optimizer import RouteAndBudgetOptimizerAgent, SearchCriteria
from catalog import build_catalog
from catalog_data import HOTEL_PHOTO_IDS, ROOM_IMAGES
from providers import (
    FlightOption, FlightProvider, FlightQuery, HybridSearchService, LocalCatalogProvider, ProviderRegistry,
    ProviderResult, TTLCache,
)
from providers.travelpayouts import TravelpayoutsFlightProvider
from resilience import CircuitBreaker
from tests.conftest import future, run, search_message

CATALOG = build_catalog()


# ── Travelpayouts v3 fixtures (real response format) ─────────────────────────
def tp_handler(calls: list, *, base: int = 200_000, status: int = 200, pivot: date | None = None):
    """Mock of api.travelpayouts.com: `prices_for_dates` and `grouped_prices` in the documented v3 format."""

    pivot = pivot or future()

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        if status != 200:
            return httpx.Response(status, json={"success": False, "error": "boom"})
        q = request.url.params
        depart = date.fromisoformat(q["departure_at"][:10]) if len(q["departure_at"]) > 7 else date.fromisoformat(q["departure_at"] + "-01")
        if request.url.path.endswith("/prices_for_dates"):
            ret = date.fromisoformat(q["return_at"])
            return httpx.Response(200, json={"success": True, "currency": "kzt", "data": [
                {"origin": q["origin"], "destination": q["destination"], "origin_airport": q["origin"],
                 "destination_airport": q["destination"], "price": base, "airline": "FZ", "flight_number": "796",
                 "departure_at": f"{depart.isoformat()}T06:20:00+05:00", "return_at": f"{ret.isoformat()}T01:30:00+04:00",
                 "transfers": 0, "return_transfers": 0, "duration": 560, "duration_to": 275, "duration_back": 285,
                 "link": f"/search/{q['origin']}{depart:%d%m}{q['destination']}{ret:%d%m}1?t=FZ1", "currency": "kzt"},
                {"origin": q["origin"], "destination": q["destination"], "price": base + 35_000, "airline": "EK",
                 "flight_number": "1234", "departure_at": f"{depart.isoformat()}T09:00:00+05:00",
                 "return_at": f"{ret.isoformat()}T10:15:00+04:00", "transfers": 1, "return_transfers": 1,
                 "duration": 780, "duration_to": 400, "duration_back": 380,
                 "link": f"/search/{q['origin']}{depart:%d%m}{q['destination']}{ret:%d%m}1?t=EK1", "currency": "kzt"},
            ]})
        # grouped_prices: the cheapest ticket for every departure day of the month
        month_start = depart.replace(day=1)
        data = {}
        for i in range(0, 60):
            day = month_start + timedelta(days=i)
            if day.month != month_start.month:
                break
            fare = base + (day - pivot).days * 4_000
            data[day.isoformat()] = {
                "origin": q["origin"], "destination": q["destination"], "price": fare, "airline": "FZ", "flight_number": "796",
                "departure_at": f"{day.isoformat()}T06:20:00+05:00",
                "return_at": f"{(day + timedelta(days=7)).isoformat()}T01:30:00+04:00", "transfers": 0,
                "duration": 560, "duration_to": 275, "duration_back": 285, "link": f"/search/x{day:%d%m}", "currency": "kzt",
            }
        return httpx.Response(200, json={"success": True, "currency": "kzt", "data": data})

    return handler


def tp_provider(calls=None, **kw) -> TravelpayoutsFlightProvider:
    calls = calls if calls is not None else []
    http = httpx.AsyncClient(transport=httpx.MockTransport(tp_handler(calls, **{k: v for k, v in kw.items() if k in ("base", "status", "pivot")})))
    return TravelpayoutsFlightProvider("tok", "12345", http=http, kzt_per_usd=500)


def query(days: int = 40, **kw) -> FlightQuery:
    depart = future(days)
    return FlightQuery(origin="NQZ", destination="DXB", depart=depart, ret=depart + timedelta(days=7), adults=2, **kw)


def test_travelpayouts_inactive_without_token_or_when_disabled():
    assert not TravelpayoutsFlightProvider(None).is_active
    assert not TravelpayoutsFlightProvider("").is_active
    assert not TravelpayoutsFlightProvider("tok", live_enabled=False).is_active
    assert TravelpayoutsFlightProvider("tok").is_active
    assert run(TravelpayoutsFlightProvider(None).search(query())).status == "empty"


def test_travelpayouts_requests_follow_the_v3_contract():
    calls: list[httpx.Request] = []
    q = query()
    run(tp_provider(calls).search(q))
    by_path = {c.url.path: c for c in calls}
    exact, grouped = by_path["/aviasales/v3/prices_for_dates"], by_path["/aviasales/v3/grouped_prices"]
    assert exact.headers["X-Access-Token"] == "tok" and grouped.headers["X-Access-Token"] == "tok"
    p = exact.url.params
    assert (p["origin"], p["destination"], p["departure_at"], p["return_at"]) == ("NQZ", "DXB", q.depart.isoformat(), q.ret.isoformat())
    assert (p["one_way"], p["market"], p["currency"], p["sorting"], p["limit"]) == ("false", "kz", "kzt", "price", "5")
    g = grouped.url.params
    assert g["group_by"] == "departure_at" and g["currency"] == "kzt" and g["departure_at"] == q.depart.strftime("%Y-%m")


def test_travelpayouts_maps_prices_for_dates_and_grouped_prices():
    q = query()
    result = run(tp_provider().search(q))
    assert result.status == "ok" and result.provider == "travelpayouts"
    on_date = [o for o in result.items if o.departure_date == q.depart]
    assert on_date[0].price_per_pax == 200_000 and on_date[0].price_source == "live"       # cheapest first
    best = on_date[0]
    assert (best.airline, best.airline_code, best.flight_number_outbound) == ("Flydubai", "FZ", "FZ-796")
    assert (best.departure_airport, best.arrival_airport, best.stops) == ("NQZ", "DXB", 0)
    assert (best.departure_time, best.arrival_time) == ("06:20", "09:55")                    # 06:20 +05 -> +275 min -> 09:55 (+04)
    assert best.duration == "4h 35m" and best.currency == "KZT" and best.source == "TRAVELPAYOUTS"
    assert best.deeplink.startswith("https://www.aviasales.com/search/") and "marker=12345" in best.deeplink
    assert isinstance(best.fetched_at, datetime) and best.fetched_at.tzinfo is not None
    assert next(o for o in on_date if o.airline_code == "EK").stops == 1
    neighbours = {o.departure_date: o.price_per_pax for o in result.items if o.departure_date != q.depart}
    assert neighbours[q.depart + timedelta(days=1)] == 204_000 and neighbours[q.depart - timedelta(days=1)] == 196_000


def test_travelpayouts_failures_become_error_results_not_exceptions():
    assert run(tp_provider(status=500).search(query())).status == "error"
    assert run(tp_provider(status=401).search(query())).status == "error"

    def broken(_req):
        return httpx.Response(200, text="<html>not json</html>")

    http = httpx.AsyncClient(transport=httpx.MockTransport(broken))
    assert run(TravelpayoutsFlightProvider("tok", http=http).search(query())).status == "error"


def test_travelpayouts_empty_data_is_empty_not_error():
    def empty(_req):
        return httpx.Response(200, json={"success": True, "data": [], "currency": "kzt"})

    http = httpx.AsyncClient(transport=httpx.MockTransport(empty))
    assert run(TravelpayoutsFlightProvider("tok", http=http).search(query())).status == "empty"


# ── TTLCache ─────────────────────────────────────────────────────────────────
class Clock:
    def __init__(self) -> None:
        self.now = 1000.0

    def __call__(self) -> float:
        return self.now


def ok_result(price: int = 150_000) -> ProviderResult:
    opt = LocalCatalogProvider().flights(query())[0].model_copy(update={"price_per_pax": price, "price_source": "live"})
    return ProviderResult(status="ok", items=[opt], provider="p")


def test_cache_hit_returns_cached_live_and_skips_upstream():
    cache, calls = TTLCache(clock=Clock()), Counter()

    async def fetch():
        calls["n"] += 1
        return ok_result()

    first = run(cache.get_or_fetch("k", fetch, 1800))
    assert first.from_cache is False and first.items[0].price_source == "live"

    async def two():
        return await cache.get_or_fetch("k", fetch, 1800)

    second = run(two())
    assert second.from_cache is True and second.items[0].price_source == "cached_live" and calls["n"] == 1


def test_cache_expiry_refetches_after_ttl():
    clock = Clock()
    cache, calls = TTLCache(clock=clock), Counter()

    async def fetch():
        calls["n"] += 1
        return ok_result(100_000 + calls["n"])

    async def go():
        a = await cache.get_or_fetch("k", fetch, 1800)
        clock.now += 1799
        b = await cache.get_or_fetch("k", fetch, 1800)
        clock.now += 2
        c = await cache.get_or_fetch("k", fetch, 1800)
        return a, b, c

    a, b, c = run(go())
    assert b.from_cache and b.items[0].price_per_pax == a.items[0].price_per_pax
    assert c.from_cache is False and c.items[0].price_per_pax == 100_002 and calls["n"] == 2


def test_cache_serves_stale_on_provider_error_up_to_twice_the_ttl():
    clock = Clock()
    cache, calls = TTLCache(clock=clock), Counter()
    outcomes = [ok_result(), ProviderResult(status="error"), ProviderResult(status="timeout"), ProviderResult(status="error")]

    async def fetch():
        calls["n"] += 1
        return outcomes[calls["n"] - 1]

    async def go():
        await cache.get_or_fetch("k", fetch, 1800)
        clock.now += 2000                                         # expired, but within 2 x TTL
        stale = await cache.get_or_fetch("k", fetch, 1800)
        clock.now += 30                                           # backing off: no new upstream call for 60 s
        again = await cache.get_or_fetch("k", fetch, 1800)
        assert calls["n"] == 2
        clock.now += 40                                           # back-off over, provider still down
        still = await cache.get_or_fetch("k", fetch, 1800)
        clock.now += 2000                                         # beyond 2 x TTL since the good answer
        gone = await cache.get_or_fetch("k", fetch, 1800)
        return stale, again, still, gone

    stale, again, still, gone = run(go())
    assert stale.status == "ok" and stale.from_cache and stale.items[0].stale is True
    assert again.items[0].stale is True
    assert still.items[0].stale is True
    assert gone.status == "error" and not gone.items
    assert calls["n"] == 4                                          # ok, error, timeout (after back-off), error (past 2 x TTL)


def test_cache_negative_caches_empty_and_errors_for_60_seconds():
    clock = Clock()
    cache, calls = TTLCache(clock=clock), Counter()

    async def fetch():
        calls["n"] += 1
        return ProviderResult(status="empty")

    async def go():
        await cache.get_or_fetch("k", fetch, 1800)
        clock.now += 59
        await cache.get_or_fetch("k", fetch, 1800)
        n_inside = calls["n"]
        clock.now += 2
        await cache.get_or_fetch("k", fetch, 1800)
        return n_inside

    assert run(go()) == 1 and calls["n"] == 2


def test_cache_stampede_protection_shares_one_upstream_call():
    cache, calls = TTLCache(), Counter()

    async def fetch():
        calls["n"] += 1
        await asyncio.sleep(0.05)
        return ok_result()

    async def go():
        return await asyncio.gather(*(cache.get_or_fetch("same", fetch, 1800) for _ in range(20)))

    results = run(go())
    assert calls["n"] == 1 and all(r.status == "ok" for r in results)


def test_cache_is_bounded_to_max_entries():
    cache = TTLCache(max_entries=50)

    async def go():
        for i in range(200):
            await cache.get_or_fetch(i, lambda: asyncio.sleep(0, ok_result()), 1800)

    run(go())
    assert len(cache) <= 50
    assert TTLCache().max_entries == 2000


# ── circuit breaker (shared module) and timeouts ─────────────────────────────
def test_circuit_breaker_is_the_shared_class():
    from agents.llm import CircuitBreaker as LlmBreaker

    assert LlmBreaker is CircuitBreaker
    clock = Clock()
    cb = CircuitBreaker(threshold=3, cooldown_s=30, clock=clock)
    for _ in range(3):
        cb.record_failure()
    assert cb.is_open and not cb.allow()
    clock.now += 31
    assert cb.allow()


class SlowProvider(FlightProvider):
    name, is_live = "slow", True

    def __init__(self) -> None:
        self.calls = 0

    async def search(self, q):
        self.calls += 1
        await asyncio.sleep(5)
        return ok_result()


class FailingProvider(FlightProvider):
    name, is_live = "failing", True

    def __init__(self) -> None:
        self.calls = 0

    async def search(self, q):
        self.calls += 1
        raise RuntimeError("upstream exploded")


def hybrid(provider, **kw) -> HybridSearchService:
    reg = ProviderRegistry()
    reg.register_flight(provider)
    return HybridSearchService(reg, **kw)


def test_slow_provider_times_out_and_falls_back_to_local_instantly():
    slow = SlowProvider()
    svc = hybrid(slow, timeout_s=0.2)
    started = time.monotonic()
    res = run(svc.search_flights(query()))
    assert time.monotonic() - started < 1.0                         # never waits for the 5 s upstream
    assert res.statuses == {"slow": "timeout"} and res.used_fallback
    assert res.options[0].price_source == "indicative" and res.options[0].provider == "local"
    # the timeout is negatively cached: the next search does not even call the provider
    started = time.monotonic()
    again = run(svc.search_flights(query()))
    assert slow.calls == 1 and time.monotonic() - started < 0.1 and again.used_fallback


def test_budget_is_capped_by_the_remaining_pipeline_deadline():
    slow = SlowProvider()
    svc = hybrid(slow, timeout_s=3.5)
    started = time.monotonic()
    res = run(svc.search_flights(query(), budget_s=0.15))
    assert time.monotonic() - started < 1.0 and res.used_fallback
    exhausted = run(hybrid(SlowProvider(), timeout_s=3.5).search_flights(query(), budget_s=0.0))
    assert exhausted.used_fallback and exhausted.statuses == {"slow": "timeout"}


def test_circuit_opens_after_repeated_failures_and_stops_calling_the_provider():
    bad = FailingProvider()
    svc = hybrid(bad, timeout_s=0.5)

    async def go():
        for day in range(3):                                         # distinct keys so the cache does not absorb them
            await svc.search_flights(query(40 + day))
        return await svc.search_flights(query(60))

    res = run(go())
    assert bad.calls == 3 and svc.breaker("failing").is_open
    assert res.statuses == {"failing": "circuit_open"} and res.used_fallback


def test_no_live_provider_means_local_catalog_only():
    svc = HybridSearchService(ProviderRegistry())
    assert not svc.live_enabled
    res = run(svc.search_flights(query()))
    assert res.used_fallback and res.options[0].provider == "local"
    assert run(svc.live_fares(origin="Astana", country="UAE", depart=future(), ret=future(47), adults=2)) is None


# ── fallback identity, live-fare pricing, end to end ─────────────────────────
def criteria(**kw) -> SearchCriteria:
    base = dict(country="UAE", origin="Astana", check_in=future(), nights=7, adults=2, children_ages=(5,), budget_kzt=6_000_000)
    return SearchCriteria(**{**base, **kw})


def test_local_flight_equals_the_pricing_engine_flight():
    q = query()
    q = q.model_copy(update={"children_ages": [5]})
    local = LocalCatalogProvider().flights(q)[0]
    expected = pe.build_flight("Astana", "UAE", q.depart, q.ret, 2, [5], 500)
    assert local.model_dump(exclude={"provider"}) == expected.model_dump(exclude={"provider"})
    assert local.price_source == "indicative" and local.source == "INDICATIVE"


def test_async_optimizer_without_keys_is_identical_to_the_sync_run():
    svc = HybridSearchService(ProviderRegistry())
    plain = RouteAndBudgetOptimizerAgent(CATALOG, 500)
    wired = RouteAndBudgetOptimizerAgent(CATALOG, 500, hybrid=svc)
    c, today = criteria(), date.today()
    sync = plain.run(c, today)
    a = run(plain.arun(c, today))
    b = run(wired.arun(c, today))
    assert [o.model_dump() for o in a.options] == [o.model_dump() for o in sync.options] == [o.model_dump() for o in b.options]


def test_async_optimizer_survives_a_dead_live_provider():
    wired = RouteAndBudgetOptimizerAgent(CATALOG, 500, hybrid=hybrid(FailingProvider(), timeout_s=0.3))
    plain = RouteAndBudgetOptimizerAgent(CATALOG, 500)
    c, today = criteria(), date.today()
    assert [o.model_dump() for o in run(wired.arun(c, today)).options] == [o.model_dump() for o in plain.run(c, today).options]


def test_live_fare_is_priced_through_the_engine_for_the_whole_party():
    c, today = criteria(children_ages=(5,)), date.today()
    svc = hybrid(tp_provider(base=200_000), timeout_s=1.0, kzt_per_usd=500)
    opt = RouteAndBudgetOptimizerAgent(CATALOG, 500, hybrid=svc)
    res = run(opt.arun(c, today))
    assert res.status == "OK"
    flight_total = pe.flight_cost("Astana", "UAE", 2, [5], fare_per_adult_kzt=200_000)       # 200 000 x (2 + 0.75)
    assert flight_total == 550_000
    for option in res.options:
        assert option.flight.price_source == "live" and option.flight.flight_price_kzt == flight_total
        assert option.flight_price_kzt == flight_total
        assert option.total_price_kzt == option.hotel_price_kzt + option.meal_price_kzt + flight_total
        assert option.flight.provider == "travelpayouts" and option.flight.fetched_at is not None
        # neighbouring dates use the REAL per-date fares (±4 000 per day in the mock), not the weekday formula
        flex = {f.check_in: f for f in option.flexible_dates}
        later = min(d for d in flex if d > c.check_in)                          # the next REAL departure day of the route, whatever today's weekday is
        assert flex[later].total_price_kzt - option.total_price_kzt == 11_000 * (later - c.check_in).days     # (4 000 per day) x 2.75 persons
    # the second search is served from the cache
    again = run(opt.arun(c, today))
    assert again.options[0].flight.price_source == "cached_live"


def test_pipeline_stays_inside_its_deadline_when_the_live_api_hangs():
    slow = RouteAndBudgetOptimizerAgent(CATALOG, 500, hybrid=hybrid(SlowProvider(), timeout_s=3.5))
    started = time.monotonic()
    res = run(slow.arun(criteria(), date.today(), budget_s=0.2))
    assert time.monotonic() - started < 1.5
    assert res.status == "OK" and res.options[0].flight.price_source == "indicative"


def live_client(client_factory, calls=None, **handler_kw):
    calls = calls if calls is not None else []
    http = httpx.AsyncClient(transport=httpx.MockTransport(tp_handler(calls, **handler_kw)))
    return client_factory(travelpayouts_token="tok", travelpayouts_marker="m1", http_client=http), calls


def test_api_search_reprice_and_lead_show_one_live_price(client_factory):
    client, calls = live_client(client_factory)
    iso = future().isoformat()
    cards = client.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"]
    card = cards[0]
    assert card["flight"]["price_source"] in ("live", "cached_live") and card["flight"]["price_per_pax"] == 200_000
    assert card["flight"]["flight_price_kzt"] == 400_000                                      # 2 adults x 200 000
    n_calls = len(calls)
    body = dict(hotel_id=card["id"], check_in=iso, nights=7, adults=2, meal_plan=card["meal_plan"], room_id=card["room_id"])
    re_quote = client.post("/api/v1/reprice", json=body).json()
    assert re_quote["price"]["total_price_kzt"] == card["total_price_kzt"]
    assert re_quote["flight"]["flight_price_kzt"] == 400_000 and re_quote["flight"]["price_source"] == "cached_live"
    flex = {f["check_in"]: f["total_price_kzt"] for f in card["flexible_dates"]}
    moved = next(f["check_in"] for f in card["flexible_dates"] if not f["is_selected"])        # a real departure day of the route, whatever today's weekday is
    shifted = client.post("/api/v1/reprice", json={**body, "check_in": moved}).json()
    assert shifted["price"]["total_price_kzt"] == flex[moved]
    assert len(calls) == n_calls                                                              # re-quotes never hit the API again
    lead = client.post("/api/leads", json=dict(client_name="Test Guest", phone="+7 701 222 33 44", hotel_id=card["id"],
                                               nights=7, adults=2, check_in=iso, meal_plan=card["meal_plan"],
                                               room_id=card["room_id"], privacy_consent=True))
    assert lead.status_code == 200 and lead.json()["total_price_kzt"] == card["total_price_kzt"]


def test_api_without_token_is_exactly_the_indicative_behaviour(client, client_factory):
    iso = future().isoformat()
    card = client.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"][0]
    assert card["flight"]["price_source"] == "indicative" and card["flight"]["provider"] == "local"
    assert card["flight"]["source"] == "INDICATIVE" and card["flight"]["price_per_pax"] is None
    expected = pe.build_flight("Astana", "UAE", future(), future() + timedelta(days=7), 2, [], 500)
    assert card["flight"]["flight_price_kzt"] == expected.flight_price_kzt
    off = client_factory(travelpayouts_token="tok", live_data_enabled=False)
    off_card = off.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"][0]
    assert off_card["flight"]["price_source"] == "indicative"


def test_api_survives_travelpayouts_errors(client_factory):
    client, calls = live_client(client_factory, status=503)
    iso = future().isoformat()
    card = client.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"][0]
    assert card["flight"]["price_source"] == "indicative" and card["total_price_kzt"] > 0


def test_frontend_shows_the_honest_flight_badges():
    from pathlib import Path

    static = Path(__file__).resolve().parent.parent / "static"
    js, i18n = (static / "app.js").read_text(encoding="utf-8"), (static / "i18n.js").read_text(encoding="utf-8")
    assert "Поиск рейсов · ориентир тарифа" in i18n and "Индикативное расписание и тариф" in i18n
    assert "isLiveFlight" in js and "'live'" in js and "'cached_live'" in js and "flightBadge(f)" in js
    assert "fetched_at" in js and "f.baggage ?" in js and "f.aircraft ?" in js


# ── catalog photos ───────────────────────────────────────────────────────────
PHOTO_ID = re.compile(r"^https://images\.unsplash\.com/photo-([0-9]+-[0-9a-f]+|[0-9]+-[0-9a-f]{12})\?auto=format&fit=crop&w=\d+")


def _ids(urls):
    return {PHOTO_ID.match(u).group(1) for u in urls}


def test_original_50_hotels_use_the_approved_resort_photo_set():
    hotels = build_catalog()
    assert len(hotels) == 110
    for h in hotels[:50]:
        for url in [h.image_url, *h.gallery_images]:
            m = PHOTO_ID.match(url)
            assert m, f"{h.name}: unexpected photo url {url}"
            assert m.group(1) in HOTEL_PHOTO_IDS, f"{h.name}: photo {m.group(1)} is not in the reviewed resort set"
        assert h.gallery_images[0] == h.image_url and len(set(h.gallery_images)) == len(h.gallery_images) >= 3
    # the 50 hotels added later ship their own CC-licensed photos from /static/hotels/
    for h in hotels[50:]:
        assert all(u.startswith("/static/hotels/") for u in h.gallery_images), h.name


def test_every_country_has_distinct_covers_and_no_cover_is_reused_between_neighbours():
    by_country: dict[str, list[str]] = {}
    for h in build_catalog():
        by_country.setdefault(h.country, []).append(h.image_url)
    assert len(by_country) == 20
    for country, covers in by_country.items():
        assert len(covers) == len(set(covers)) == (10 if country in ("Spain", "Vietnam") else 5), country


def test_room_photos_contain_no_pool_deck_stand_in_for_a_bedroom():
    assert all(u.startswith("https://images.unsplash.com/photo-") for u in ROOM_IMAGES)
    assert not any("1582719508461-905c673771fd" in u for u in ROOM_IMAGES)


@pytest.mark.skipif(not os.getenv("RUN_NETWORK_TESTS"), reason="set RUN_NETWORK_TESTS=1 to HEAD every photo URL")
def test_every_hotel_photo_url_opens():
    urls = sorted({u for h in build_catalog() for u in [h.image_url, *h.gallery_images] if u.startswith("http")} | set(ROOM_IMAGES))
    with httpx.Client(timeout=20, follow_redirects=True) as http:
        bad = [(u, http.get(u).status_code) for u in urls]
    assert [b for b in bad if b[1] != 200] == []
