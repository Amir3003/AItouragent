"""Abstract provider interfaces."""

from __future__ import annotations

from abc import ABC, abstractmethod

from providers.schemas import FlightOption, FlightQuery, HotelQuery, ProviderResult
from schemas import Hotel


class FlightProvider(ABC):
    """A source of flight fares. `search` must never block longer than the registry timeout allows."""

    name: str = "flight-provider"
    is_live: bool = False  # live providers are called over the network (cached, timed out and circuit-broken)

    @property
    def is_active(self) -> bool:
        return True

    @abstractmethod
    async def search(self, query: FlightQuery) -> ProviderResult[FlightOption]:
        ...

    async def aclose(self) -> None:  # pragma: no cover - default no-op
        return None


class BaseHotelProvider(ABC):
    name: str = "hotel-provider"
    is_live: bool = False

    @property
    def is_active(self) -> bool:
        return True

    @abstractmethod
    async def search(self, query: HotelQuery) -> ProviderResult[Hotel]:
        ...
