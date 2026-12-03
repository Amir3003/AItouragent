"""Minimal OpenAI-compatible chat client with a shared deadline, exponential
backoff on 429/5xx/timeouts and a per-provider circuit breaker.

Nothing here swallows errors silently: every failure is logged (without URLs
or credentials) and surfaces as `LLMUnavailable` so callers can fall back with
an explicit reason.
"""

from __future__ import annotations

import asyncio
import logging
import random
import time
from dataclasses import dataclass, field
from typing import Any, Awaitable, Callable, Optional

import httpx

logger = logging.getLogger("altolite_ai.llm")

RETRYABLE_STATUS = {408, 425, 429, 500, 502, 503, 504}


class LLMUnavailable(Exception):
    """No provider could produce a response within budget."""


class Deadline:
    """Shared wall-clock budget for one pipeline run."""

    def __init__(self, total_s: float, clock: Callable[[], float] = time.monotonic) -> None:
        self._clock = clock
        self._end = clock() + total_s

    def remaining(self) -> float:
        return max(0.0, self._end - self._clock())


@dataclass(frozen=True)
class Provider:
    name: str
    url: str
    api_key: str = field(repr=False)
    model: str


class CircuitBreaker:
    def __init__(self, threshold: int = 3, cooldown_s: float = 30.0, clock: Callable[[], float] = time.monotonic) -> None:
        self.threshold = threshold
        self.cooldown_s = cooldown_s
        self._clock = clock
        self._failures = 0
        self._opened_at: Optional[float] = None

    @property
    def is_open(self) -> bool:
        return self._opened_at is not None and (self._clock() - self._opened_at) < self.cooldown_s

    def allow(self) -> bool:
        """Closed -> allow; open -> deny until the cooldown passes, then allow a trial call."""
        if self._opened_at is None:
            return True
        if (self._clock() - self._opened_at) >= self.cooldown_s:
            return True  # half-open trial
        return False

    def record_success(self) -> None:
        self._failures = 0
        self._opened_at = None

    def record_failure(self) -> None:
        self._failures += 1
        if self._failures >= self.threshold or self._opened_at is not None:
            self._opened_at = self._clock()


@dataclass
class LLMResponse:
    content: str
    provider: str
    total_tokens: Optional[int] = None


def providers_from_settings(settings: Any) -> list[Provider]:
    providers: list[Provider] = []
    if settings.gemini_api_key:
        providers.append(Provider(
            "gemini",
            "https://generativelanguage.googleapis.com/v1beta/openai/chat/completions",
            settings.gemini_api_key,
            settings.gemini_model,
        ))
    if settings.openrouter_api_key:
        providers.append(Provider(
            "openrouter",
            "https://openrouter.ai/api/v1/chat/completions",
            settings.openrouter_api_key,
            settings.openrouter_model,
        ))
    return providers


class LLMClient:
    def __init__(
        self,
        providers: list[Provider],
        *,
        http: Optional[httpx.AsyncClient] = None,
        timeout_s: float = 5.0,
        max_retries: int = 2,
        backoff_base_s: float = 0.4,
        sleep: Callable[[float], Awaitable[None]] = asyncio.sleep,
        clock: Callable[[], float] = time.monotonic,
        jitter: Callable[[], float] = random.random,
    ) -> None:
        self.providers = providers
        self._http = http or httpx.AsyncClient()
        self._owns_http = http is None
        self.timeout_s = timeout_s
        self.max_retries = max_retries
        self.backoff_base_s = backoff_base_s
        self._sleep = sleep
        self.breakers = {p.name: CircuitBreaker(clock=clock) for p in providers}
        self._jitter = jitter

    @property
    def enabled(self) -> bool:
        return bool(self.providers)

    async def aclose(self) -> None:
        if self._owns_http:
            await self._http.aclose()

    async def complete_json(self, messages: list[dict[str, str]], deadline: Deadline) -> LLMResponse:
        if not self.providers:
            raise LLMUnavailable("no_provider_configured")
        last_reason = "unknown"
        for provider in self.providers:
            breaker = self.breakers[provider.name]
            if not breaker.allow():
                last_reason = f"{provider.name}:circuit_open"
                logger.warning("llm_skipped provider=%s reason=circuit_open", provider.name)
                continue
            try:
                response = await self._call_with_retries(provider, messages, deadline)
            except LLMUnavailable as exc:
                last_reason = f"{provider.name}:{exc}"
                if "deadline" in str(exc):
                    raise
                breaker.record_failure()
                continue
            breaker.record_success()
            return response
        raise LLMUnavailable(last_reason)

    async def _call_with_retries(self, provider: Provider, messages: list[dict[str, str]], deadline: Deadline) -> LLMResponse:
        last_reason = "unknown"
        for attempt in range(self.max_retries + 1):
            remaining = deadline.remaining()
            if remaining < 0.4:
                raise LLMUnavailable("deadline_exhausted")
            timeout = min(self.timeout_s, remaining)
            retry_after: Optional[float] = None
            try:
                resp = await self._http.post(
                    provider.url,
                    headers={"Authorization": f"Bearer {provider.api_key}", "Content-Type": "application/json"},
                    json={
                        "model": provider.model,
                        "messages": messages,
                        "temperature": 0,
                        "max_tokens": 500,
                        "response_format": {"type": "json_object"},
                    },
                    timeout=timeout,
                )
            except httpx.TimeoutException:
                last_reason = "timeout"
            except httpx.HTTPError as exc:
                last_reason = f"transport_error:{type(exc).__name__}"
            else:
                if resp.status_code == 200:
                    return self._parse_ok(provider, resp)
                last_reason = f"http_{resp.status_code}"
                if resp.status_code not in RETRYABLE_STATUS:
                    logger.warning("llm_failed provider=%s reason=%s retryable=false", provider.name, last_reason)
                    raise LLMUnavailable(last_reason)
                header = resp.headers.get("retry-after", "")
                retry_after = float(header) if header.replace(".", "", 1).isdigit() else None

            logger.warning("llm_attempt_failed provider=%s attempt=%d reason=%s", provider.name, attempt + 1, last_reason)
            if attempt >= self.max_retries:
                break
            delay = self.backoff_base_s * (2 ** attempt) * (0.75 + 0.5 * self._jitter())
            if retry_after is not None:
                delay = max(delay, min(retry_after, 2.0))
            if delay >= deadline.remaining():
                raise LLMUnavailable("deadline_before_retry")
            await self._sleep(delay)
        raise LLMUnavailable(last_reason)

    @staticmethod
    def _parse_ok(provider: Provider, resp: httpx.Response) -> LLMResponse:
        try:
            body = resp.json()
            content = body["choices"][0]["message"]["content"]
            if not isinstance(content, str) or not content.strip():
                raise ValueError("empty content")
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            logger.warning("llm_bad_response provider=%s error=%s", provider.name, type(exc).__name__)
            raise LLMUnavailable("bad_response") from exc
        usage = body.get("usage") or {}
        total = usage.get("total_tokens") if isinstance(usage, dict) else None
        logger.info("llm_ok provider=%s total_tokens=%s", provider.name, total)
        return LLMResponse(content=content, provider=provider.name, total_tokens=total)
