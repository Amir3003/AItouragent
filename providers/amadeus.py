"""Amadeus Self-Service as a provider (optional, active only when its keys are configured).

Amadeus quotes the whole party, so the per-adult fare is derived with the same child discounts the engine uses."""

from __future__ import annotations

import time
from datetime import datetime, timezone

import pricing_engine as pe
from flight_service import FlightService
from providers.airports import CITY_BY_IATA, ORIGIN_CITY_BY_IATA
from providers.base import FlightProvider
from providers.schemas import FlightOption, FlightQuery, ProviderResult
from schemas import FlightSearchParams


class AmadeusFlightProvider(FlightProvider):
    name = "amadeus"
    is_live = True

    def __init__(self, service: FlightService, live_enabled: bool = True) -> None:
        self.service = service
        self.live_enabled = live_enabled

    @property
    def is_active(self) -> bool:
        return self.live_enabled and self.service.live_enabled

    async def search(self, query: FlightQuery) -> ProviderResult[FlightOption]:
        started = time.monotonic()
        origin = ORIGIN_CITY_BY_IATA.get(query.origin)
        if not self.is_active or origin is None:
            return ProviderResult(status="empty", provider=self.name)
        params = FlightSearchParams(
            origin=origin, destination=query.destination, depart_date=query.depart, return_date=query.ret,
            adults=query.adults, children=len(query.children_ages),
        )
        offers = await self.service._amadeus_offers(params, origin, query.origin, CITY_BY_IATA.get(query.destination, query.destination))
        persons = pe.party_persons(query.adults, query.children_ages)
        items = [
            FlightOption(**{**o.model_dump(), "provider": self.name, "price_source": "live", "currency": "KZT",
                            "price_per_pax": round(o.flight_price_kzt / persons),
                            "fetched_at": datetime.now(timezone.utc)})
            for o in offers
        ]
        return ProviderResult(status="ok" if items else "empty", items=items, provider=self.name,
                              latency_ms=int((time.monotonic() - started) * 1000))
