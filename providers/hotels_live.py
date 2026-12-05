"""Live hotel prices (Hotellook-style `cache.json`) merged into the curated 50-hotel catalog.

`HotellookCacheProvider` fetches one destination + stay in a single call. `HybridHotelService` wraps it in the shared
`TTLCache` (30 min, stale answers served while the upstream is failing), a `CircuitBreaker` and a hard timeout of at
most 3 s, then matches the live hotels to catalog hotels by name. A catalog hotel without a live match keeps its
indicative price, and when the upstream is silent, slow or broken the whole answer is the catalog: the search can
never be slower than the timeout, and never empty because of this layer.

NOTE: Travelpayouts closed Hotellook on 2025-10-20 and its public API no longer answers, so this layer is OFF by
default (`HOTELS_LIVE_ENABLED=false`). It activates only when a compatible `HOTELS_LIVE_BASE_URL` and a token are set."""

from __future__ import annotations

import asyncio
import logging
import re
import time
import unicodedata
from datetime import date, datetime, timezone
from typing import Any, Optional
from urllib.parse import urlencode

import httpx

import pricing_engine as pe
from providers.cache import TTLCache
from providers.schemas import HotelRateQuery, LiveHotelRate, ProviderResult
from resilience import CircuitBreaker
from schemas import Hotel

logger = logging.getLogger("altolite_ai.providers.hotels_live")

SEARCH_URL = "https://search.hotellook.com/hotels"
CACHE_PATH = "/api/v2/cache.json"
MAX_TIMEOUT_S = 3.0
MIN_MATCH_LEN = 6

# catalog resort -> destination name understood by the upstream
LOCATION_BY_RESORT: dict[str, str] = {
    "Antalya / Belek": "Antalya", "Sharm El Sheikh": "Sharm El Sheikh", "Dubai": "Dubai", "Phuket": "Phuket",
    "North Malé Atoll": "Male", "Da Nang": "Da Nang", "Batumi & Black Sea": "Batumi", "Bentota & Galle": "Bentota",
    "Bali": "Bali", "Barcelona Coast": "Barcelona",
    "Buenos Aires": "Buenos Aires", "Iguazu": "Puerto Iguazu", "Costa Brava": "Costa Brava", "Rome": "Rome", "Rimini": "Rimini",
    "Paris": "Paris", "Nice": "Nice", "Crete": "Crete", "Rhodes": "Rhodes", "Prague": "Prague", "Budapest": "Budapest",
    "Ayia Napa": "Ayia Napa", "Limassol": "Limassol", "Munich": "Munich", "Berlin": "Berlin", "Vienna": "Vienna",
    "Budva": "Budva", "Becici": "Becici", "Kotor": "Kotor", "Phu Quoc": "Phu Quoc",
}


def booking_url(destination: str, check_in: date, check_out: date, adults: int, marker: str) -> str:
    """Partner deep link to the search results page (the manager still confirms the tariff)."""
    params = {"destination": destination, "checkIn": check_in.isoformat(), "checkOut": check_out.isoformat(), "adults": adults}
    if marker:
        params["marker"] = marker
    return f"{SEARCH_URL}?{urlencode(params)}"


def normalize_name(name: str) -> str:
    folded = unicodedata.normalize("NFKD", name).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", "", folded.replace("&", "and"))


def names_match(a: str, b: str) -> bool:
    x, y = normalize_name(a), normalize_name(b)
    if not x or not y:
        return False
    if x == y:
        return True
    short, long_ = sorted((x, y), key=len)
    return len(short) >= MIN_MATCH_LEN and short in long_


def _rating(value: Any) -> Optional[float]:
    try:
        score = float(value)
    except (TypeError, ValueError):
        return None
    if score <= 0:
        return None
    return round(min(5.0, score / 2 if score > 5 else score), 1)


class HotellookCacheProvider:
    name = "hotellook"
    is_live = True

    def __init__(self, token: Optional[str], marker: Optional[str] = None, *, base_url: str,
                 http: Optional[httpx.AsyncClient] = None, timeout_s: float = MAX_TIMEOUT_S, kzt_per_usd: int = 500) -> None:
        self.token = (token or "").strip()
        self.marker = (marker or "").strip()
        self.base_url = base_url.strip().rstrip("/")
        self.timeout_s = min(timeout_s, MAX_TIMEOUT_S)
        self._kzt_per_usd = kzt_per_usd
        self._http = http or httpx.AsyncClient()
        self._owns_http = http is None

    @property
    def kzt_per_usd(self) -> int:
        return pe.usd_kzt(self._kzt_per_usd)

    @property
    def is_active(self) -> bool:
        return bool(self.token and self.base_url)

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def search(self, query: HotelRateQuery) -> ProviderResult[LiveHotelRate]:
        started = time.monotonic()
        if not self.is_active:
            return ProviderResult(status="empty", provider=self.name)
        params = {"location": query.location, "currency": query.currency.lower(), "checkIn": query.check_in.isoformat(),
                  "checkOut": query.check_out.isoformat(), "limit": query.limit}
        try:
            resp = await self._http.get(f"{self.base_url}{CACHE_PATH}", params=params,
                                        headers={"X-Access-Token": self.token}, timeout=self.timeout_s)
            if resp.status_code != 200:
                raise ValueError(f"http_{resp.status_code}")
            body = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("hotels_live_failed error=%s", type(exc).__name__ if not isinstance(exc, ValueError) else exc)
            return ProviderResult(status="error", provider=self.name, latency_ms=int((time.monotonic() - started) * 1000))
        items = self.parse(body, query)
        return ProviderResult(status="ok" if items else "empty", items=items, provider=self.name,
                              latency_ms=int((time.monotonic() - started) * 1000))

    def parse(self, body: Any, query: HotelRateQuery) -> list[LiveHotelRate]:
        rows = body.get("results") if isinstance(body, dict) else body
        if not isinstance(rows, list):
            return []
        nights = max(1, (query.check_out - query.check_in).days)
        now = datetime.now(timezone.utc)
        rate = self.kzt_per_usd
        out: list[LiveHotelRate] = []
        for row in rows:
            if not isinstance(row, dict):
                continue
            try:
                total = float(row.get("priceFrom") or row.get("priceAvg") or 0)
                name = str(row.get("hotelName") or "").strip()
                if total <= 0 or not name:
                    continue
                stars = int(row["stars"]) if str(row.get("stars") or "").isdigit() else None
                kzt = round(total * rate) if query.currency == "USD" else round(total)
                out.append(LiveHotelRate(
                    hotel_id=str(row.get("hotelId") or name), name=name, stars=stars,
                    rating=_rating(row.get("rating") or row.get("guestScore")), price_total=total,
                    currency=query.currency, price_total_kzt=kzt, nights=nights,
                    booking_url=booking_url(query.location, query.check_in, query.check_out, query.adults, self.marker),
                    provider=self.name, fetched_at=now, price_source="live",
                ))
            except (TypeError, ValueError):
                continue  # one malformed row never spoils the rest
        return out


class HybridHotelService:
    """Live rates for catalog hotels, with cache + breaker + timeout and a silent fallback to the catalog."""

    def __init__(self, provider: HotellookCacheProvider, *, cache: Optional[TTLCache] = None, ttl_s: float = 1800,
                 timeout_s: float = MAX_TIMEOUT_S) -> None:
        self.provider = provider
        self.cache = cache if cache is not None else TTLCache()
        self.ttl_s = ttl_s
        self.timeout_s = min(timeout_s, MAX_TIMEOUT_S)
        self.breaker = CircuitBreaker(threshold=3, cooldown_s=30.0)

    @property
    def enabled(self) -> bool:
        return self.provider.is_active

    async def _call(self, query: HotelRateQuery, timeout_s: float) -> ProviderResult[LiveHotelRate]:
        if not self.breaker.allow():
            return ProviderResult(status="circuit_open", provider=self.provider.name)
        try:
            result = await asyncio.wait_for(self.provider.search(query), timeout=timeout_s)
        except asyncio.TimeoutError:
            self.breaker.record_failure()
            logger.warning("hotels_live_timeout timeout_s=%.2f", timeout_s)
            return ProviderResult(status="timeout", provider=self.provider.name)
        except Exception as exc:  # a provider bug degrades to the catalog, never to an error page
            self.breaker.record_failure()
            logger.warning("hotels_live_error error=%s", type(exc).__name__)
            return ProviderResult(status="error", provider=self.provider.name)
        (self.breaker.record_failure if result.status == "error" else self.breaker.record_success)()
        return result

    async def rates_for(self, hotels: list[Hotel], *, check_in: date, nights: int, adults: int,
                        budget_s: Optional[float] = None) -> dict[str, LiveHotelRate]:
        """{catalog hotel id: live rate} for the hotels the upstream knows; {} means "use the catalog"."""
        if not self.enabled or not hotels:
            return {}
        timeout = self.timeout_s if budget_s is None else max(0.0, min(budget_s, self.timeout_s))
        if timeout < 0.05:
            return {}
        by_location: dict[str, list[Hotel]] = {}
        for hotel in hotels:
            by_location.setdefault(LOCATION_BY_RESORT.get(hotel.resort, hotel.resort), []).append(hotel)
        check_out = date.fromordinal(check_in.toordinal() + nights)

        async def one(location: str) -> tuple[str, ProviderResult]:
            query = HotelRateQuery(location=location, check_in=check_in, check_out=check_out, adults=adults)
            try:
                result = await self.cache.get_or_fetch(("hotel-rate", self.provider.name, *query.cache_key()),
                                                       lambda: self._call(query, timeout), self.ttl_s)
            except Exception:  # pragma: no cover - the cache must never take a request down
                logger.exception("hotels_live_cache_failed")
                result = ProviderResult(status="error", provider=self.provider.name)
            return location, result

        out: dict[str, LiveHotelRate] = {}
        for location, result in await asyncio.gather(*(one(loc) for loc in by_location)):
            if not result.usable:
                continue
            for hotel in by_location[location]:
                match = next((r for r in result.items if names_match(hotel.name, r.name)), None)
                if match is not None:
                    out[hotel.id] = match.model_copy(update={"booking_url": self._link(hotel, location, check_in, check_out, adults, match)})
        return out

    def _link(self, hotel: Hotel, location: str, check_in: date, check_out: date, adults: int, rate: LiveHotelRate) -> str:
        return booking_url(f"{location} {hotel.name}".strip() if hotel.name else location, check_in, check_out, adults, self.provider.marker)
