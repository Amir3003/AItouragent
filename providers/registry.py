"""Provider registry and the hybrid (live + local) search service.

Live providers are queried concurrently under one budget: ``min(remaining pipeline deadline, PROVIDER_TIMEOUT_S)``.
Every call goes through the TTL cache, a per-provider circuit breaker and a timeout; whatever fails, the local
indicative catalog answers instantly, so a slow or dead API can never push the pipeline past its deadline."""

from __future__ import annotations

import asyncio
import logging
import time
from collections import OrderedDict
from dataclasses import dataclass, field
from datetime import date
from typing import Iterable, Optional

import pricing_engine as pe
from config import Settings
from providers.airports import COUNTRY_AIRPORTS, ORIGIN_AIRPORTS
from providers.base import BaseHotelProvider, FlightProvider
from providers.cache import TTLCache
from providers.local import LocalCatalogProvider
from providers.schemas import FlightOption, FlightQuery, HotelQuery, ProviderResult
from resilience import CircuitBreaker
from schemas import Hotel

logger = logging.getLogger("altolite_ai.providers")

HOTEL_CACHE_TTL_S = 900


class ProviderRegistry:
    def __init__(self) -> None:
        self._flights: list[FlightProvider] = []
        self._hotels: list[BaseHotelProvider] = []

    def register_flight(self, provider: FlightProvider) -> None:
        self._flights.append(provider)

    def register_hotel(self, provider: BaseHotelProvider) -> None:
        self._hotels.append(provider)

    def flight_providers(self, *, live_only: bool = True) -> list[FlightProvider]:
        return [p for p in self._flights if p.is_active and (p.is_live or not live_only)]

    def hotel_providers(self, *, live_only: bool = True) -> list[BaseHotelProvider]:
        return [p for p in self._hotels if p.is_active and (p.is_live or not live_only)]

    async def aclose(self) -> None:
        for provider in self._flights:
            await provider.aclose()


@dataclass
class HybridFlightResult:
    options: list[FlightOption] = field(default_factory=list)
    statuses: dict[str, str] = field(default_factory=dict)
    used_fallback: bool = False


@dataclass(frozen=True)
class LiveFares:
    """Real per-adult fares for a route. `best` is the cheapest offer for the selected dates."""

    best: FlightOption
    by_date: dict[date, int]

    @property
    def fare_per_adult_kzt(self) -> int:
        return int(self.best.price_per_pax or 0)


class HybridSearchService:
    def __init__(
        self,
        registry: ProviderRegistry,
        *,
        cache: Optional[TTLCache] = None,
        local: Optional[LocalCatalogProvider] = None,
        timeout_s: float = 3.5,
        flight_ttl_s: float = 1800,
        kzt_per_usd: int = 500,
    ) -> None:
        self.registry = registry
        self.cache = cache if cache is not None else TTLCache()
        self.local = local or LocalCatalogProvider(kzt_per_usd=kzt_per_usd)
        self.timeout_s = timeout_s
        self.flight_ttl_s = flight_ttl_s
        self._kzt_per_usd = kzt_per_usd
        self._breakers: dict[str, CircuitBreaker] = {}
        # route + trip length -> {departure date: (stored at, cheapest live offer)}. A date pill on a card and the
        # re-quote after clicking it read the SAME fare, so the price never changes under the user's finger.
        self._fare_book: OrderedDict[tuple, dict[date, tuple[float, FlightOption]]] = OrderedDict()

    @property
    def kzt_per_usd(self) -> int:
        return pe.usd_kzt(self._kzt_per_usd)

    # ── plumbing ─────────────────────────────────────────────────────────────
    def breaker(self, name: str) -> CircuitBreaker:
        return self._breakers.setdefault(name, CircuitBreaker(threshold=3, cooldown_s=30.0))

    @property
    def live_enabled(self) -> bool:
        return bool(self.registry.flight_providers())

    def _budget(self, budget_s: Optional[float]) -> float:
        return self.timeout_s if budget_s is None else max(0.0, min(budget_s, self.timeout_s))

    async def _call(self, provider, query, timeout_s: float) -> ProviderResult:
        """One upstream call: circuit breaker + timeout, never raises."""
        breaker = self.breaker(provider.name)
        if not breaker.allow():
            return ProviderResult(status="circuit_open", provider=provider.name)
        started = time.monotonic()
        try:
            result = await asyncio.wait_for(provider.search(query), timeout=timeout_s)
        except asyncio.TimeoutError:
            breaker.record_failure()
            logger.warning("provider_timeout provider=%s timeout_s=%.2f", provider.name, timeout_s)
            return ProviderResult(status="timeout", provider=provider.name, latency_ms=int((time.monotonic() - started) * 1000))
        except Exception as exc:  # a provider bug must degrade to the local catalog, not break the request
            breaker.record_failure()
            logger.warning("provider_error provider=%s error=%s", provider.name, type(exc).__name__)
            return ProviderResult(status="error", provider=provider.name)
        (breaker.record_failure if result.status == "error" else breaker.record_success)()
        result.provider = result.provider or provider.name
        return result

    # ── flights ──────────────────────────────────────────────────────────────
    async def _flight_from(self, provider: FlightProvider, query: FlightQuery, timeout_s: float) -> ProviderResult:
        key = ("flight", provider.name, *query.cache_key())
        try:
            return await self.cache.get_or_fetch(key, lambda: self._call(provider, query, timeout_s), self.flight_ttl_s)
        except Exception:  # pragma: no cover - cache must never take a request down
            logger.exception("provider_cache_failed provider=%s", provider.name)
            return ProviderResult(status="error", provider=provider.name)

    async def search_flights(self, query: FlightQuery, budget_s: Optional[float] = None) -> HybridFlightResult:
        timeout = self._budget(budget_s)
        live = self.registry.flight_providers()
        out = HybridFlightResult()
        if live and timeout >= 0.05:
            results = await asyncio.gather(*(self._flight_from(p, query, timeout) for p in live))
            for provider, result in zip(live, results):  # providers keep their configured priority order
                out.statuses[provider.name] = result.status
                if result.usable:
                    out.options.extend(result.items)
        elif live:
            out.statuses = {p.name: "timeout" for p in live}
        if not out.options:
            out.used_fallback = True
            out.options = self.local.flights(query)
        return out

    async def live_fares(
        self,
        *,
        origin: str,
        country: str,
        depart: date,
        ret: date,
        adults: int,
        children_ages: Iterable[int] = (),
        budget_s: Optional[float] = None,
    ) -> Optional[LiveFares]:
        """Real per-adult fares for the route, or None (indicative tariffs) when no live provider has data."""
        if not self.live_enabled:
            return None
        origin_iata = ORIGIN_AIRPORTS.get(origin)
        airports = COUNTRY_AIRPORTS.get(country)
        if origin_iata is None or not airports:
            return None
        booked = self._from_book(origin_iata, airports[0], depart, ret)
        if booked is not None:
            return booked
        query = FlightQuery(origin=origin_iata, destination=airports[0], depart=depart, ret=ret, adults=adults,
                            children_ages=list(children_ages), currency="KZT")
        result = await self.search_flights(query, budget_s)
        live = [o for o in result.options if o.price_source in ("live", "cached_live") and o.price_per_pax]
        if not live:
            return None
        self._remember(query, live)
        on_date = [o for o in live if o.departure_date == depart]
        if not on_date:
            return None  # without a fare for the selected date the package would mix dates: stay indicative
        best = on_date[0]
        by_date: dict[date, int] = {}
        for option in live:
            fare = int(option.price_per_pax or 0)
            if option.departure_date not in by_date or fare < by_date[option.departure_date]:
                by_date[option.departure_date] = fare
        return LiveFares(best=best, by_date=by_date)

    def _remember(self, query: FlightQuery, live: list[FlightOption]) -> None:
        key = (query.origin, query.destination, (query.ret - query.depart).days)
        book = self._fare_book.setdefault(key, {})
        self._fare_book.move_to_end(key)
        now = time.monotonic()
        cheapest: dict[date, FlightOption] = {}
        for option in live:
            if option.departure_date not in cheapest or (option.price_per_pax or 0) < (cheapest[option.departure_date].price_per_pax or 0):
                cheapest[option.departure_date] = option
        for day, option in cheapest.items():
            held = book.get(day)
            # the searched date is always refreshed; a neighbouring day only when it is new or its fare has expired
            if held is None or day == query.depart or now - held[0] >= self.flight_ttl_s:
                book[day] = (now, option)
        while len(self._fare_book) > 500:
            self._fare_book.popitem(last=False)

    def _from_book(self, origin: str, destination: str, depart: date, ret: date) -> Optional[LiveFares]:
        book = self._fare_book.get((origin, destination, (ret - depart).days))
        if not book:
            return None
        now = time.monotonic()
        fresh = {d: opt for d, (ts, opt) in book.items() if now - ts < self.flight_ttl_s}
        if depart not in fresh:
            return None
        best = fresh[depart].model_copy(update={"price_source": "cached_live"})
        return LiveFares(best=best, by_date={d: int(o.price_per_pax or 0) for d, o in fresh.items()})

    # ── hotels ───────────────────────────────────────────────────────────────
    async def search_hotels(self, query: HotelQuery) -> list[Hotel]:
        for provider in self.registry.hotel_providers():
            key = ("hotel", provider.name, *query.cache_key())
            result = await self.cache.get_or_fetch(key, lambda p=provider: self._call(p, query, self.timeout_s), HOTEL_CACHE_TTL_S)
            if result.usable:
                return list(result.items)
        return (await self.local.search(query)).items


def build_hybrid_service(settings: Settings, *, http=None, flight_service=None, hotels: Optional[list[Hotel]] = None) -> HybridSearchService:
    """Create the registry from settings. With no keys / LIVE_DATA_ENABLED=false only the local catalog answers."""
    from providers.amadeus import AmadeusFlightProvider
    from providers.travelpayouts import TravelpayoutsFlightProvider

    registry = ProviderRegistry()
    for name in settings.flight_provider_names:
        if name == "travelpayouts":
            registry.register_flight(TravelpayoutsFlightProvider(
                settings.travelpayouts_token, settings.travelpayouts_marker, http=http,
                live_enabled=settings.live_data_enabled, timeout_s=settings.provider_timeout_s, kzt_per_usd=settings.kzt_per_usd,
            ))
        elif name == "amadeus" and flight_service is not None:
            registry.register_flight(AmadeusFlightProvider(flight_service, live_enabled=settings.live_data_enabled))
        else:
            logger.warning("unknown_flight_provider name=%s", name)
    local = LocalCatalogProvider(hotels, settings.kzt_per_usd)
    registry.register_hotel(local)
    return HybridSearchService(
        registry, local=local, timeout_s=settings.provider_timeout_s, flight_ttl_s=settings.provider_cache_ttl_s,
        kzt_per_usd=settings.kzt_per_usd,
    )
