"""In-memory TTL cache for provider results.

* positive entries live `ttl` seconds; if a refresh fails they are served as `stale=True` until `2 * ttl`;
* empty / failed lookups are negatively cached for 60 s so a dead API is not hammered;
* concurrent requests for the same key share ONE upstream call (stampede protection);
* at most `max_entries` entries are kept (oldest evicted first).
"""

from __future__ import annotations

import asyncio
import time
from collections import OrderedDict
from dataclasses import dataclass
from typing import Any, Awaitable, Callable, Hashable, Optional

from providers.schemas import ProviderResult

NEGATIVE_TTL_S = 60.0
FAILURES = ("error", "timeout", "circuit_open")


@dataclass
class _Entry:
    result: ProviderResult
    fresh_until: float
    stale_until: float
    stale_served: bool = False


def _mark(result: ProviderResult, *, stale: bool, from_cache: bool = True) -> ProviderResult:
    """Copy of a cached result flagged as cached/stale (cached live fares become `cached_live`)."""
    items = []
    for item in result.items:
        update: dict[str, Any] = {}
        if hasattr(item, "stale"):
            update["stale"] = stale or getattr(item, "stale", False)
        if getattr(item, "price_source", None) == "live":
            update["price_source"] = "cached_live"
        items.append(item.model_copy(update=update) if update else item)
    return result.model_copy(update={"items": items, "from_cache": from_cache, "latency_ms": 0})


class TTLCache:
    def __init__(
        self,
        max_entries: int = 2000,
        *,
        negative_ttl_s: float = NEGATIVE_TTL_S,
        stale_factor: float = 2.0,
        clock: Callable[[], float] = time.monotonic,
    ) -> None:
        self.max_entries = max_entries
        self.negative_ttl_s = negative_ttl_s
        self.stale_factor = stale_factor
        self._clock = clock
        self._store: OrderedDict[Hashable, _Entry] = OrderedDict()
        self._inflight: dict[Hashable, asyncio.Future] = {}
        self.upstream_calls = 0

    def __len__(self) -> int:
        return len(self._store)

    def clear(self) -> None:
        self._store.clear()

    # ── storage ──────────────────────────────────────────────────────────────
    def _put(self, key: Hashable, entry: _Entry) -> None:
        self._store[key] = entry
        self._store.move_to_end(key)
        if len(self._store) > self.max_entries:
            now = self._clock()
            for k in [k for k, e in self._store.items() if e.stale_until <= now and e.fresh_until <= now]:
                del self._store[k]
            while len(self._store) > self.max_entries:
                self._store.popitem(last=False)

    def peek(self, key: Hashable) -> Optional[ProviderResult]:
        entry = self._store.get(key)
        return None if entry is None else entry.result

    # ── main entry ───────────────────────────────────────────────────────────
    async def get_or_fetch(
        self, key: Hashable, fetch: Callable[[], Awaitable[ProviderResult]], ttl_s: float
    ) -> ProviderResult:
        now = self._clock()
        entry = self._store.get(key)
        if entry is not None and now < entry.fresh_until:
            self._store.move_to_end(key)
            return _mark(entry.result, stale=entry.stale_served)

        pending = self._inflight.get(key)
        if pending is not None:  # follower: wait for the leader's result instead of calling upstream again
            return _copy_for_follower(await asyncio.shield(pending))

        loop = asyncio.get_running_loop()
        future: asyncio.Future = loop.create_future()
        self._inflight[key] = future
        final: ProviderResult = ProviderResult(status="error", provider="")
        try:
            self.upstream_calls += 1
            try:
                result = await fetch()
            except asyncio.CancelledError:
                raise
            except Exception:
                result = ProviderResult(status="error")
            final = self._store_result(key, entry, result, ttl_s)
            return final
        finally:
            self._inflight.pop(key, None)
            if not future.done():
                future.set_result(final)

    def _store_result(self, key: Hashable, entry: Optional[_Entry], result: ProviderResult, ttl_s: float) -> ProviderResult:
        now = self._clock()
        if result.status == "ok" and result.items:
            self._put(key, _Entry(result, now + ttl_s, now + self.stale_factor * ttl_s))
            return result
        if result.status in FAILURES and entry is not None and now < entry.stale_until:
            # provider failed: keep serving the last good answer (flagged stale) and back off for a minute
            entry.fresh_until = now + self.negative_ttl_s
            entry.stale_served = True
            self._store.move_to_end(key)
            return _mark(entry.result, stale=True)
        if result.status == "circuit_open":
            return result  # the breaker has its own cool-down; do not cache that
        self._put(key, _Entry(result, now + self.negative_ttl_s, now))  # negative cache (empty / error / timeout)
        return result


def _copy_for_follower(result: ProviderResult) -> ProviderResult:
    return result.model_copy(update={"latency_ms": 0})
