"""Async flight search: Amadeus Self-Service (token cached) with an indicative fallback.

The fallback uses `pricing_engine`, the same tariff tables as hotel packages, so
there is exactly one source of flight prices in the application.
"""

from __future__ import annotations

import asyncio
import logging
import re
import time
from datetime import datetime
from typing import Any, Optional

import httpx

import geo
import pricing_engine as pe
from config import Settings
from providers.airports import CITY_BY_IATA, COUNTRY_BY_IATA
from schemas import DEPARTURE_CITIES, FlightInfo, FlightSearchParams

logger = logging.getLogger("altolite_ai.flights")

_IATA_TO_COUNTRY = {**COUNTRY_BY_IATA, **{route[1]: country for country, route in pe.FLIGHT_ROUTES.items()}}
_DURATION_RE = re.compile(r"^PT(?:(\d{1,2})H)?(?:(\d{1,2})M)?$")


class FlightSearchError(ValueError):
    """Invalid search parameters (mapped to HTTP 422)."""


def _fmt_duration(iso: str) -> str:
    m = _DURATION_RE.match(iso or "")
    if not m:
        return ""
    return f"{int(m.group(1) or 0)}h {int(m.group(2) or 0):02d}m"


class FlightService:
    def __init__(self, settings: Settings, http: Optional[httpx.AsyncClient] = None) -> None:
        self.settings = settings
        self._http = http or httpx.AsyncClient()
        self._owns_http = http is None
        self._token: Optional[str] = None
        self._token_expiry = 0.0
        self._token_lock = asyncio.Lock()

    @property
    def live_enabled(self) -> bool:
        return bool(self.settings.amadeus_client_id and self.settings.amadeus_client_secret)

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    # ── Amadeus ──────────────────────────────────────────────────────────────
    async def _get_token(self) -> Optional[str]:
        async with self._token_lock:
            if self._token and time.monotonic() < self._token_expiry:
                return self._token
            try:
                resp = await self._http.post(
                    f"{self.settings.amadeus_base_url}/v1/security/oauth2/token",
                    data={
                        "grant_type": "client_credentials",
                        "client_id": self.settings.amadeus_client_id,
                        "client_secret": self.settings.amadeus_client_secret,
                    },
                    timeout=8.0,
                )
                resp.raise_for_status()
                body = resp.json()
                self._token = body["access_token"]
                self._token_expiry = time.monotonic() + max(60, int(body.get("expires_in", 1500)) - 60)
                return self._token
            except (httpx.HTTPError, KeyError, ValueError) as exc:
                logger.warning("amadeus_token_failed error=%s", type(exc).__name__)
                self._token = None
                return None

    def _normalize(self, raw: dict[str, Any], carriers: dict[str, str], origin: str, dest_city: str) -> Optional[FlightInfo]:
        try:
            out_segments = raw["itineraries"][0]["segments"]
            back_segments = raw["itineraries"][1]["segments"]
            first, last = out_segments[0], out_segments[-1]
            r_first, r_last = back_segments[0], back_segments[-1]
            dep = datetime.fromisoformat(first["departure"]["at"])
            arr = datetime.fromisoformat(last["arrival"]["at"])
            r_dep = datetime.fromisoformat(r_first["departure"]["at"])
            r_arr = datetime.fromisoformat(r_last["arrival"]["at"])
            code = first["carrierCode"]
            price = float(raw["price"]["grandTotal"])
            currency = raw["price"]["currency"]
            kzt = round(price * pe.usd_kzt(self.settings.kzt_per_usd)) if currency == "USD" else round(price)
            return FlightInfo(
                offer_id=str(raw.get("id", "")),
                airline=carriers.get(code, code),
                airline_code=code,
                flight_number_outbound=f"{code}-{first['number']}",
                flight_number_inbound=f"{r_first['carrierCode']}-{r_first['number']}",
                departure_city=origin,
                departure_airport=first["departure"]["iataCode"],
                arrival_city=dest_city,
                arrival_airport=last["arrival"]["iataCode"],
                departure_date=dep.date(),
                departure_time=dep.strftime("%H:%M"),
                arrival_time=arr.strftime("%H:%M"),
                return_date=r_dep.date(),
                return_departure_time=r_dep.strftime("%H:%M"),
                return_arrival_time=r_arr.strftime("%H:%M"),
                duration=_fmt_duration(raw["itineraries"][0].get("duration", "")),
                stops=len(out_segments) - 1,
                cabin_class="Economy",
                aircraft=str(first.get("aircraft", {}).get("code", "")),
                flight_price_kzt=kzt,
                flight_price_usd=round(kzt / pe.usd_kzt(self.settings.kzt_per_usd)),
                source="AMADEUS",
            )
        except (KeyError, IndexError, TypeError, ValueError) as exc:
            logger.warning("amadeus_offer_skipped error=%s", type(exc).__name__)
            return None

    async def _amadeus_offers(self, p: FlightSearchParams, origin: str, origin_code: str, dest_city: str) -> list[FlightInfo]:
        token = await self._get_token()
        if not token:
            return []
        try:
            resp = await self._http.get(
                f"{self.settings.amadeus_base_url}/v2/shopping/flight-offers",
                params={
                    "originLocationCode": origin_code, "destinationLocationCode": p.destination.upper(),
                    "departureDate": p.depart_date.isoformat(), "returnDate": p.return_date.isoformat(),
                    "adults": p.adults, "children": p.children, "currencyCode": "USD", "max": 3,
                },
                headers={"Authorization": f"Bearer {token}"},
                timeout=12.0,
            )
            if resp.status_code == 401:
                self._token = None
            resp.raise_for_status()
            body = resp.json()
        except (httpx.HTTPError, ValueError) as exc:
            logger.warning("amadeus_search_failed error=%s", type(exc).__name__)
            return []
        carriers = (body.get("dictionaries") or {}).get("carriers") or {}
        offers = [self._normalize(item, carriers, origin, dest_city) for item in body.get("data", [])[:3]]
        return [o for o in offers if o is not None]

    # ── public ───────────────────────────────────────────────────────────────
    async def search(self, p: FlightSearchParams) -> dict[str, Any]:
        origin = geo.resolve_city(p.origin)
        if origin not in DEPARTURE_CITIES:
            raise FlightSearchError(f"Unsupported departure city. Use one of: {', '.join(DEPARTURE_CITIES)}.")
        origin_code = pe.ORIGIN_IATA[origin]
        dest_iata = p.destination.upper()
        country = _IATA_TO_COUNTRY.get(dest_iata)
        dest_city = CITY_BY_IATA.get(dest_iata) or (pe.FLIGHT_ROUTES[country][0] if country else dest_iata)

        meta = {
            "origin": {"city": origin, "iata": origin_code}, "destination": {"iata": dest_iata},
            "depart_date": p.depart_date, "return_date": p.return_date,
            "adults": p.adults, "children": p.children,
        }
        note = "Indicative schedule and fares; a manager confirms the tariff at booking."
        if self.live_enabled:
            offers = await self._amadeus_offers(p, origin, origin_code, dest_city)
            if offers:
                return {"source": "AMADEUS", "offers": offers, "meta": meta, "note": "Live Amadeus offers."}
            note = "Live provider unavailable; showing indicative fares. " + note
        if country is None:
            raise FlightSearchError("Unsupported destination airport.")
        offers = pe.simulate_offers(origin, country, p.depart_date, p.return_date, p.adults, [7] * p.children, pe.usd_kzt(self.settings.kzt_per_usd))
        return {"source": "INDICATIVE", "offers": offers, "meta": meta, "note": note}
