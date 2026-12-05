"""Local, always-available provider: the indicative catalog + tariff tables of `pricing_engine`.

It is the fallback of the whole provider layer, so with no API keys (or any live failure) the application
behaves exactly as it did before the live layer existed."""

from __future__ import annotations

import time
from typing import Optional, Union

import catalog as catalog_module
import pricing_engine as pe
from providers.airports import COUNTRY_BY_IATA, ORIGIN_CITY_BY_IATA
from providers.base import BaseHotelProvider, FlightProvider
from providers.schemas import FlightOption, FlightQuery, HotelQuery, ProviderResult
from schemas import Hotel


class LocalCatalogProvider(FlightProvider, BaseHotelProvider):
    name = "local"
    is_live = False

    def __init__(self, hotels: Optional[list[Hotel]] = None, kzt_per_usd: int = 500) -> None:
        self._hotels = hotels
        self._kzt_per_usd = kzt_per_usd

    @property
    def kzt_per_usd(self) -> int:
        return pe.usd_kzt(self._kzt_per_usd)

    @property
    def hotels(self) -> list[Hotel]:
        if self._hotels is None:
            self._hotels = catalog_module.build_catalog()
        return self._hotels

    async def search(self, query: Union[FlightQuery, HotelQuery]) -> ProviderResult:  # type: ignore[override]
        started = time.monotonic()
        if isinstance(query, HotelQuery):
            items = [h for h in self.hotels if h.country == query.country and h.max_guests >= query.guests
                     and (not query.city or query.city.lower() in h.resort.lower())]
            return self._result(items, started)
        return self._result(self.flights(query), started)

    def flights(self, query: FlightQuery) -> list[FlightOption]:
        """The indicative round trip for the query (empty when an airport is not in the app's tariff tables)."""
        origin = ORIGIN_CITY_BY_IATA.get(query.origin)
        country = COUNTRY_BY_IATA.get(query.destination)
        if origin is None or country is None or origin not in pe.ORIGIN_IATA:
            return []
        info = pe.build_flight(origin, country, query.depart, query.ret, query.adults, query.children_ages, self.kzt_per_usd,
                              airport=query.destination)
        return [FlightOption(**{**info.model_dump(), "provider": self.name})]

    @staticmethod
    def _result(items: list, started: float) -> ProviderResult:
        return ProviderResult(status="ok" if items else "empty", items=items, provider="local",
                              latency_ms=int((time.monotonic() - started) * 1000))
