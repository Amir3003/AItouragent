"""Typed contracts of the provider layer."""

from __future__ import annotations

from datetime import date, datetime
from typing import Generic, Literal, Optional, TypeVar

from pydantic import BaseModel, Field

from schemas import FlightInfo

Currency = Literal["KZT", "USD"]
ProviderStatus = Literal["ok", "empty", "error", "timeout", "circuit_open"]
PriceSource = Literal["live", "cached_live", "indicative"]

T = TypeVar("T")


class FlightQuery(BaseModel):
    """A round-trip search between two airports (IATA codes)."""

    origin: str
    destination: str
    depart: date
    ret: date
    adults: int = Field(default=2, ge=1, le=9)
    children_ages: list[int] = Field(default_factory=list)
    currency: Currency = "KZT"
    direct_only: bool = False

    def cache_key(self) -> tuple:
        # fares are per passenger, so the party size is deliberately NOT part of the key (better hit rate)
        return (self.origin, self.destination, self.depart.isoformat(), self.ret.isoformat(), self.currency, self.direct_only)


class HotelQuery(BaseModel):
    country: str
    guests: int = Field(default=2, ge=1, le=12)
    city: Optional[str] = None

    def cache_key(self) -> tuple:
        return (self.country, self.guests, self.city or "")


class HotelRateQuery(BaseModel):
    """Live price lookup for one destination and stay (Hotellook-style `cache.json`)."""

    location: str
    check_in: date
    check_out: date
    adults: int = Field(default=2, ge=1, le=12)
    currency: Currency = "USD"
    limit: int = Field(default=50, ge=1, le=100)

    def cache_key(self) -> tuple:
        # prices are quoted for the stay, not per head, so the party size is not part of the key (better hit rate)
        return (self.location.lower(), self.check_in.isoformat(), self.check_out.isoformat(), self.currency)


class LiveHotelRate(BaseModel):
    """A live (cached upstream) price for one hotel and stay. `price_total` is for the whole stay, one room."""

    hotel_id: str
    name: str
    stars: Optional[int] = None
    rating: Optional[float] = None          # 0..5 (upstream 0..10 scores are halved)
    price_total: float
    currency: Currency = "USD"
    price_total_kzt: int = 0
    nights: int = 1
    booking_url: Optional[str] = None
    provider: str = "hotellook"
    fetched_at: Optional[datetime] = None
    stale: bool = False
    price_source: PriceSource = "live"


class FlightOption(FlightInfo):
    """A flight offer from any provider. Compatible with `FlightInfo` (the metadata fields live there so that
    they survive serialisation inside `HotelOption.flight`); `price_per_pax` is the fare for ONE passenger,
    the package total is always computed by `pricing_engine`."""

    provider: str = "local"
    fetched_at: Optional[datetime] = None


class ProviderResult(BaseModel, Generic[T]):
    status: ProviderStatus
    items: list[T] = Field(default_factory=list)
    latency_ms: int = 0
    from_cache: bool = False
    provider: str = ""

    @property
    def usable(self) -> bool:
        return self.status == "ok" and bool(self.items)
