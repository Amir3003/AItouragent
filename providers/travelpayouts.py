"""Travelpayouts / Aviasales Data API (cached fares, one passenger, round trip).

    GET /aviasales/v3/prices_for_dates   cheapest tickets for the exact dates
    GET /aviasales/v3/grouped_prices     cheapest ticket per departure day (±3 days around the trip)

Fares are *cached search results* (`ориентир`, not a bookable offer): the UI says so and a manager confirms the
final tariff. The package total is never computed here, only the per-passenger fare is returned."""

from __future__ import annotations

import asyncio
import logging
import time
import zlib
from datetime import date, datetime, timedelta, timezone
from typing import Any, Optional

import httpx

import pricing_engine as pe
from providers.airports import AIRLINE_NAMES, CITY_BY_IATA, ORIGIN_CITY_BY_IATA, UTC_OFFSET_BY_IATA
from providers.base import FlightProvider
from providers.schemas import FlightOption, FlightQuery, ProviderResult

logger = logging.getLogger("altolite_ai.providers.travelpayouts")

BASE_URL = "https://api.travelpayouts.com"
SITE_URL = "https://www.aviasales.com"
PRICES_FOR_DATES = "/aviasales/v3/prices_for_dates"
GROUPED_PRICES = "/aviasales/v3/grouped_prices"


class _ApiError(Exception):
    pass


def _hhmm(moment: datetime) -> str:
    return moment.strftime("%H:%M")


def _duration(minutes: int) -> str:
    return f"{minutes // 60}h {minutes % 60:02d}m"


def _parse_dt(value: Any) -> Optional[datetime]:
    if not isinstance(value, str) or not value:
        return None
    try:
        parsed = datetime.fromisoformat(value.replace("Z", "+00:00"))
    except ValueError:
        return None
    return parsed if parsed.tzinfo else parsed.replace(tzinfo=timezone.utc)


def _local(moment: datetime, utc_hours: Optional[float]) -> datetime:
    if utc_hours is None:
        return moment
    return moment.astimezone(timezone(timedelta(hours=utc_hours)))


class TravelpayoutsFlightProvider(FlightProvider):
    name = "travelpayouts"
    is_live = True

    def __init__(
        self,
        token: Optional[str],
        marker: Optional[str] = None,
        *,
        http: Optional[httpx.AsyncClient] = None,
        live_enabled: bool = True,
        base_url: str = BASE_URL,
        timeout_s: float = 3.5,
        kzt_per_usd: int = 500,
    ) -> None:
        self.token = (token or "").strip()
        self.marker = (marker or "").strip()
        self.live_enabled = live_enabled
        self.base_url = base_url.rstrip("/")
        self.timeout_s = timeout_s
        self._kzt_per_usd = kzt_per_usd
        self._http = http or httpx.AsyncClient()
        self._owns_http = http is None

    @property
    def kzt_per_usd(self) -> int:
        return pe.usd_kzt(self._kzt_per_usd)

    @property
    def is_active(self) -> bool:
        return bool(self.token) and self.live_enabled

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    # ── HTTP ─────────────────────────────────────────────────────────────────
    async def _get(self, path: str, params: dict[str, Any]) -> dict[str, Any]:
        try:
            resp = await self._http.get(
                f"{self.base_url}{path}", params=params, headers={"X-Access-Token": self.token}, timeout=self.timeout_s
            )
        except httpx.HTTPError as exc:
            raise _ApiError(type(exc).__name__) from exc
        if resp.status_code != 200:
            raise _ApiError(f"http_{resp.status_code}")
        try:
            body = resp.json()
        except ValueError as exc:
            raise _ApiError("bad_json") from exc
        if not isinstance(body, dict) or body.get("success") is False:
            raise _ApiError("api_error")
        return body

    def _common(self, query: FlightQuery, destination: str) -> dict[str, Any]:
        return {
            "origin": query.origin, "destination": destination, "market": "kz",
            "currency": query.currency.lower(), "direct": "true" if query.direct_only else "false",
        }

    async def _exact(self, query: FlightQuery, destination: str) -> list[dict[str, Any]]:
        body = await self._get(PRICES_FOR_DATES, {
            **self._common(query, destination), "departure_at": query.depart.isoformat(),
            "return_at": query.ret.isoformat(), "one_way": "false", "sorting": "price", "limit": 5,
        })
        return [{**row, "_currency": str(body.get("currency", query.currency)).upper()} for row in body.get("data") or []]

    async def _neighbours(self, query: FlightQuery, destination: str) -> list[dict[str, Any]]:
        body = await self._get(GROUPED_PRICES, {
            **self._common(query, destination), "departure_at": query.depart.strftime("%Y-%m"),
            "group_by": "departure_at", "trip_duration": max(1, (query.ret - query.depart).days),
        })
        data = body.get("data") or {}
        rows = data.values() if isinstance(data, dict) else data
        return [{**row, "_currency": str(body.get("currency", query.currency)).upper()} for row in rows if isinstance(row, dict)]

    # ── search ───────────────────────────────────────────────────────────────
    async def search(self, query: FlightQuery) -> ProviderResult[FlightOption]:
        started = time.monotonic()
        if not self.is_active:
            return ProviderResult(status="empty", provider=self.name)
        destination = query.destination  # always the resort's own gateway: another airport would mean a long transfer
        try:
            exact, neighbours = await asyncio.gather(
                self._exact(query, destination), self._neighbours(query, destination), return_exceptions=True
            )
            if isinstance(exact, _ApiError) and isinstance(neighbours, _ApiError):
                raise exact
            rows = (exact if isinstance(exact, list) else []) + (neighbours if isinstance(neighbours, list) else [])
            options = [o for o in (self._to_option(r, query, destination) for r in rows) if o is not None]
        except _ApiError as exc:
            logger.warning("travelpayouts_failed error=%s", exc)
            return ProviderResult(status="error", provider=self.name, latency_ms=int((time.monotonic() - started) * 1000))
        options = _dedupe(sorted(options, key=lambda o: (o.departure_date != query.depart, o.price_per_pax or 0)))
        return ProviderResult(status="ok" if options else "empty", items=options, provider=self.name,
                              latency_ms=int((time.monotonic() - started) * 1000))

    # ── mapping ──────────────────────────────────────────────────────────────
    def _to_option(self, raw: dict[str, Any], query: FlightQuery, destination: str) -> Optional[FlightOption]:
        try:
            price = round(float(raw["price"]))
            dep = _parse_dt(raw.get("departure_at"))
            back = _parse_dt(raw.get("return_at"))
            if price <= 0 or dep is None or back is None:
                return None
            currency = str(raw.get("_currency") or query.currency).upper()
            kzt = round(price * self.kzt_per_usd) if currency == "USD" else price
            minutes_to = int(raw.get("duration_to") or (int(raw.get("duration") or 0) // 2))
            minutes_back = int(raw.get("duration_back") or minutes_to)
            origin_tz, dest_tz = UTC_OFFSET_BY_IATA.get(query.origin), UTC_OFFSET_BY_IATA.get(destination)
            dep_local = _local(dep, origin_tz) if origin_tz is not None else dep
            arr_local = _local(dep + timedelta(minutes=minutes_to), dest_tz)
            back_local = _local(back, dest_tz)
            home_arrival = _local(back + timedelta(minutes=minutes_back), origin_tz)
            code = str(raw.get("airline") or "").upper()
            number = str(raw.get("flight_number") or "").strip()
            link = str(raw.get("link") or "")
            return FlightOption(
                offer_id="TP-%08X" % zlib.crc32(f"{link}|{code}|{dep.isoformat()}|{price}".encode()),
                airline=AIRLINE_NAMES.get(code, code or "—"),
                airline_code=code,
                flight_number_outbound=f"{code}-{number}" if code and number else "",
                flight_number_inbound="",
                departure_city=ORIGIN_CITY_BY_IATA.get(query.origin, query.origin),
                departure_airport=query.origin,
                arrival_city=CITY_BY_IATA.get(destination, destination),
                arrival_airport=destination,
                departure_date=dep_local.date(),
                departure_time=_hhmm(dep_local),
                arrival_time=_hhmm(arr_local),
                return_date=back_local.date(),
                return_departure_time=_hhmm(back_local),
                return_arrival_time=_hhmm(home_arrival),
                duration=_duration(minutes_to) if minutes_to else "",
                stops=int(raw.get("transfers") or 0),
                cabin_class="Economy",
                baggage="",
                aircraft="",
                flight_price_kzt=kzt,
                flight_price_usd=round(kzt / self.kzt_per_usd),
                source="TRAVELPAYOUTS",
                provider=self.name,
                price_per_pax=kzt,
                currency="KZT",
                fetched_at=datetime.now(timezone.utc),
                price_source="live",
                deeplink=self._deeplink(link),
            )
        except (KeyError, TypeError, ValueError) as exc:
            logger.warning("travelpayouts_row_skipped error=%s", type(exc).__name__)
            return None

    def _deeplink(self, link: str) -> Optional[str]:
        if not link.startswith("/"):
            return None
        url = SITE_URL + link
        if self.marker:
            url += ("&" if "?" in url else "?") + f"marker={self.marker}"
        return url


def _dedupe(options: list[FlightOption]) -> list[FlightOption]:
    seen: set[tuple] = set()
    out: list[FlightOption] = []
    for o in options:
        key = (o.departure_date, o.return_date, o.airline_code, o.price_per_pax, o.departure_time)
        if key not in seen:
            seen.add(key)
            out.append(o)
    return out
