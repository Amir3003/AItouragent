"""Official USD / EUR to KZT rates for pricing.

Primary source: the National Bank of Kazakhstan RSS feed (https://nationalbank.kz/rss/rates_all.xml).
Fallback: https://open.er-api.com/v6/latest/USD (market mid rate), used only when the National Bank is unreachable
or its answer cannot be read. Each request is hard-capped at `timeout_s` (4 s). A successful answer is cached in
memory for `ttl_s` (6 h) and persisted by the caller in the `app_settings` table, so a restarted or woken-up instance
starts from the last known rate instead of a hard-coded one.

The tour price uses `official rate + operator spread` (see pricing_engine.set_fx): the spread is added by the pricing
engine, this module only fetches and parses the official numbers.
"""

from __future__ import annotations

import asyncio
import logging
import time
import xml.etree.ElementTree as ET
from dataclasses import dataclass
from typing import Any, Callable, Optional

import httpx

logger = logging.getLogger("altolite_ai.fx")

NBK_URL = "https://nationalbank.kz/rss/rates_all.xml"
FALLBACK_URL = "https://open.er-api.com/v6/latest/USD"
TIMEOUT_S = 4.0
TTL_S = 6 * 3600
SOURCE_NBK = "nbk"
SOURCE_FALLBACK = "er-api"
MIN_RATE, MAX_RATE = 50.0, 5000.0   # anything outside is a broken feed, not a rate

# app_settings keys
KEY_USD, KEY_EUR = "NBK_USD_KZT", "NBK_EUR_KZT"
KEY_UPDATED_AT, KEY_SOURCE, KEY_RATE_DATE = "FX_UPDATED_AT", "FX_SOURCE", "FX_RATE_DATE"


class FxUnavailable(Exception):
    """No source produced a usable rate."""


@dataclass(frozen=True)
class FxSnapshot:
    usd_kzt: float
    eur_kzt: float
    source: str                    # "nbk" | "er-api"
    fetched_at: int                # unix seconds of the successful fetch
    rate_date: Optional[str] = None  # the date published by the source, when it gives one

    def to_settings(self) -> dict[str, str]:
        values = {KEY_USD: repr(round(self.usd_kzt, 4)), KEY_EUR: repr(round(self.eur_kzt, 4)),
                  KEY_UPDATED_AT: str(self.fetched_at), KEY_SOURCE: self.source}
        if self.rate_date:
            values[KEY_RATE_DATE] = self.rate_date
        return values

    @classmethod
    def from_settings(cls, stored: dict[str, str]) -> Optional["FxSnapshot"]:
        try:
            usd, eur = float(stored[KEY_USD]), float(stored[KEY_EUR])
            fetched = int(float(stored.get(KEY_UPDATED_AT, "0")))
        except (KeyError, ValueError):
            return None
        if not (_sane(usd) and _sane(eur)):
            return None
        return cls(usd, eur, stored.get(KEY_SOURCE, SOURCE_NBK), fetched, stored.get(KEY_RATE_DATE))


def _sane(rate: float) -> bool:
    return MIN_RATE <= rate <= MAX_RATE


def parse_nbk_xml(text: str) -> tuple[dict[str, float], Optional[str]]:
    """`<item><title>USD</title><pubDate>..</pubDate><description>487.12</description><quant>1</quant>` -> per-unit rates."""
    if "<!DOCTYPE" in text or "<!ENTITY" in text:       # an RSS rate list never needs them; refuse entity tricks
        raise ValueError("unexpected DTD in the rates feed")
    try:
        root = ET.fromstring(text.strip())
    except ET.ParseError as exc:
        raise ValueError(f"rates feed is not valid XML: {exc}") from exc
    rates: dict[str, float] = {}
    rate_date: Optional[str] = None
    for item in root.iter("item"):
        code = (item.findtext("title") or "").strip().upper()
        if code not in ("USD", "EUR"):
            continue
        try:
            value = float((item.findtext("description") or "").strip().replace(",", "."))
            quant = float((item.findtext("quant") or "1").strip().replace(",", ".") or 1)
        except ValueError as exc:
            raise ValueError(f"unreadable {code} rate") from exc
        per_unit = value / quant if quant else 0.0
        if not _sane(per_unit):
            raise ValueError(f"{code} rate {per_unit} is outside the sane range")
        rates[code] = per_unit
        rate_date = rate_date or (item.findtext("pubDate") or "").strip() or None
    if set(rates) != {"USD", "EUR"}:
        raise ValueError("USD and EUR are both required in the rates feed")
    return rates, rate_date


def parse_er_api(payload: Any) -> dict[str, float]:
    """open.er-api.com answers with units of each currency per 1 USD: USD/KZT = KZT, EUR/KZT = KZT / EUR."""
    if not isinstance(payload, dict) or payload.get("result") != "success":
        raise ValueError("fallback feed reported an error")
    table = payload.get("rates") or {}
    try:
        kzt, eur = float(table["KZT"]), float(table["EUR"])
    except (KeyError, TypeError, ValueError) as exc:
        raise ValueError("fallback feed lacks KZT or EUR") from exc
    if eur <= 0:
        raise ValueError("bad EUR value in the fallback feed")
    rates = {"USD": kzt, "EUR": kzt / eur}
    if not all(_sane(v) for v in rates.values()):
        raise ValueError("fallback rates are outside the sane range")
    return rates


class FxRateService:
    def __init__(self, http: httpx.AsyncClient, *, nbk_url: str = NBK_URL, fallback_url: str = FALLBACK_URL,
                 timeout_s: float = TIMEOUT_S, ttl_s: int = TTL_S, clock: Callable[[], float] = time.time) -> None:
        self._http = http
        self.nbk_url, self.fallback_url = nbk_url, fallback_url
        self.timeout_s = min(float(timeout_s), TIMEOUT_S)     # never more than 4 s per source
        self.ttl_s = ttl_s
        self._clock = clock
        self._lock = asyncio.Lock()
        self.snapshot: Optional[FxSnapshot] = None
        self.last_error: Optional[str] = None

    def restore(self, snapshot: Optional[FxSnapshot]) -> None:
        """Seed from the database after a restart; a fresher in-memory snapshot is never replaced by an older one."""
        if snapshot and (self.snapshot is None or snapshot.fetched_at > self.snapshot.fetched_at):
            self.snapshot = snapshot

    def is_fresh(self) -> bool:
        return self.snapshot is not None and self._clock() - self.snapshot.fetched_at < self.ttl_s

    async def _get(self, url: str) -> httpx.Response:
        response = await asyncio.wait_for(self._http.get(url, timeout=self.timeout_s, headers={"Accept": "*/*"},
                                                         follow_redirects=True), timeout=self.timeout_s)
        response.raise_for_status()
        return response

    async def fetch(self) -> FxSnapshot:
        """One attempt per source: National Bank first, then the fallback. Raises FxUnavailable when both fail."""
        problems: list[str] = []
        try:
            rates, rate_date = parse_nbk_xml((await self._get(self.nbk_url)).text)
            return FxSnapshot(rates["USD"], rates["EUR"], SOURCE_NBK, int(self._clock()), rate_date)
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError) as exc:
            problems.append(f"nbk: {type(exc).__name__}")
            logger.warning("fx_nbk_failed error=%s detail=%s", type(exc).__name__, str(exc)[:120])
        try:
            rates = parse_er_api((await self._get(self.fallback_url)).json())
            return FxSnapshot(rates["USD"], rates["EUR"], SOURCE_FALLBACK, int(self._clock()), None)
        except (httpx.HTTPError, asyncio.TimeoutError, ValueError) as exc:
            problems.append(f"fallback: {type(exc).__name__}")
            logger.warning("fx_fallback_failed error=%s detail=%s", type(exc).__name__, str(exc)[:120])
        raise FxUnavailable("; ".join(problems))

    async def refresh(self, *, force: bool = False) -> Optional[FxSnapshot]:
        """Cached for `ttl_s`; `force` skips the cache. Returns the new snapshot, or None when the cache was still fresh.
        On failure the previous snapshot stays in place and FxUnavailable propagates."""
        async with self._lock:
            if not force and self.is_fresh():
                return None
            try:
                snapshot = await self.fetch()
            except FxUnavailable as exc:
                self.last_error = str(exc)
                raise
            self.snapshot, self.last_error = snapshot, None
            logger.info("fx_updated source=%s usd=%.2f eur=%.2f date=%s", snapshot.source, snapshot.usd_kzt,
                        snapshot.eur_kzt, snapshot.rate_date)
            return snapshot
