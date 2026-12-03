"""Security primitives: signed session cookies, rate limiting, ASGI middlewares, PII masking."""

from __future__ import annotations

import base64
import hashlib
import hmac
import json
import re
import secrets
import time
from collections import deque
from typing import Any, Callable, Optional

SESSION_COOKIE = "altolite_session"
_SID_RE = re.compile(r"^[A-Za-z0-9_-]{43}$")


# ── session cookie ───────────────────────────────────────────────────────────


class SessionSigner:
    """Cookie value = `<token>.<HMAC-SHA256(token)>`; the token itself is 256 random bits."""

    def __init__(self, secret: str) -> None:
        self._key = secret.encode()

    @staticmethod
    def new_session_id() -> str:
        return secrets.token_urlsafe(32)  # 43 url-safe chars

    def _mac(self, session_id: str) -> str:
        digest = hmac.new(self._key, session_id.encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

    def sign(self, session_id: str) -> str:
        return f"{session_id}.{self._mac(session_id)}"

    def verify(self, cookie: Optional[str]) -> Optional[str]:
        if not cookie or len(cookie) > 128 or "." not in cookie:
            return None
        session_id, _, tag = cookie.partition(".")
        if not _SID_RE.match(session_id):
            return None
        if not hmac.compare_digest(tag, self._mac(session_id)):
            return None
        return session_id


# ── manager (admin) session ──────────────────────────────────────────────────

ADMIN_COOKIE = "altolite_admin"


class AdminSigner:
    """Stateless admin session: cookie = `<expires_at>.<HMAC-SHA256>`. The key is derived from the server secret AND
    the admin password, so changing ADMIN_PASSWORD signs every manager out."""

    def __init__(self, secret: str, password: str) -> None:
        self._key = hashlib.sha256(f"admin|{secret}|{password}".encode()).digest()

    def _mac(self, expires_at: int) -> str:
        digest = hmac.new(self._key, f"admin:{expires_at}".encode(), hashlib.sha256).digest()
        return base64.urlsafe_b64encode(digest).rstrip(b"=").decode()

    def issue(self, ttl_s: int, now: Optional[float] = None) -> str:
        expires_at = int((time.time() if now is None else now) + ttl_s)
        return f"{expires_at}.{self._mac(expires_at)}"

    def verify(self, cookie: Optional[str], now: Optional[float] = None) -> bool:
        if not cookie or len(cookie) > 128 or "." not in cookie:
            return False
        raw, _, tag = cookie.partition(".")
        if not raw.isdigit():
            return False
        expires_at = int(raw)
        if expires_at <= (time.time() if now is None else now):
            return False
        return hmac.compare_digest(tag, self._mac(expires_at))


# ── rate limiting ────────────────────────────────────────────────────────────


class RateLimiter:
    """In-memory sliding-window limiter (per process; put nginx `limit_req` in front for multi-worker)."""

    def __init__(self, limit: int, window_s: float, *, max_keys: int = 50_000,
                 clock: Callable[[], float] = time.monotonic) -> None:
        self.limit = limit
        self.window_s = window_s
        self.max_keys = max_keys
        self._clock = clock
        self._hits: dict[str, deque[float]] = {}

    def check(self, key: str) -> tuple[bool, int]:
        """Record a hit. Returns (allowed, retry_after_seconds)."""
        now = self._clock()
        if key not in self._hits and len(self._hits) >= self.max_keys:
            self.prune()
            if len(self._hits) >= self.max_keys:
                return False, int(self.window_s)
        hits = self._hits.setdefault(key, deque())
        cutoff = now - self.window_s
        while hits and hits[0] <= cutoff:
            hits.popleft()
        if len(hits) >= self.limit:
            return False, max(1, int(hits[0] + self.window_s - now) + 1)
        hits.append(now)
        return True, 0

    def prune(self) -> None:
        cutoff = self._clock() - self.window_s
        for key in [k for k, h in self._hits.items() if not h or h[-1] <= cutoff]:
            del self._hits[key]


# ── ASGI middlewares ─────────────────────────────────────────────────────────


class _BodyTooLarge(BaseException):
    """Control-flow signal (BaseException so framework handlers cannot swallow it)."""


async def _json_response(send, status: int, payload: dict, extra_headers: Optional[list[tuple[bytes, bytes]]] = None) -> None:
    body = json.dumps(payload).encode()
    headers = [(b"content-type", b"application/json"), (b"content-length", str(len(body)).encode())]
    await send({"type": "http.response.start", "status": status, "headers": headers + (extra_headers or [])})
    await send({"type": "http.response.body", "body": body})


class BodySizeLimitMiddleware:
    """Rejects bodies above `max_bytes` — by Content-Length and while streaming."""

    def __init__(self, app, max_bytes: int, path_limits: tuple[tuple[Any, int], ...] = ()) -> None:
        self.app = app
        self.max_bytes = max_bytes
        self.path_limits = path_limits          # ((compiled path regex, larger limit), …): file upload endpoints only

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return
        headers = dict(scope["headers"])
        declared = headers.get(b"content-length")
        too_large = {"status": "error", "message": "Request body too large."}
        limit = next((larger for pattern, larger in self.path_limits if pattern.match(scope.get("path", ""))), self.max_bytes)
        if declared is not None:
            try:
                size = int(declared)
            except ValueError:
                await _json_response(send, 400, {"status": "error", "message": "Invalid Content-Length."})
                return
            if size > limit:
                await _json_response(send, 413, too_large)
                return

        received = 0
        started = False

        async def limited_receive():
            nonlocal received
            message = await receive()
            if message["type"] == "http.request":
                received += len(message.get("body", b""))
                if received > limit:
                    raise _BodyTooLarge()
            return message

        async def tracking_send(message):
            nonlocal started
            if message["type"] == "http.response.start":
                started = True
            await send(message)

        try:
            await self.app(scope, limited_receive, tracking_send)
        except _BodyTooLarge:
            if not started:
                await _json_response(send, 413, too_large)


def build_csp(frame_ancestors: str = "'none'") -> str:
    return "; ".join([
        "default-src 'self'",
        "script-src 'self' https://unpkg.com",
        "style-src 'self' https://fonts.googleapis.com",
        "style-src-attr 'unsafe-inline'",  # inline style="" attributes only; scripts stay strict
        "font-src 'self' https://fonts.gstatic.com data:",
        "img-src 'self' data: blob: https://images.unsplash.com",
        "connect-src 'self' https://prod.spline.design https://unpkg.com",
        f"frame-ancestors {frame_ancestors}",
        "object-src 'none'",
        "base-uri 'self'",
        "form-action 'self'",
    ])


class SecurityHeadersMiddleware:
    def __init__(self, app, *, production: bool, frame_ancestors: str = "'none'") -> None:
        self.app = app
        self.headers: list[tuple[bytes, bytes]] = [
            (b"content-security-policy", build_csp(frame_ancestors).encode()),
            (b"x-content-type-options", b"nosniff"),
            (b"referrer-policy", b"strict-origin-when-cross-origin"),
            (b"permissions-policy", b"geolocation=(), microphone=(), camera=()"),
            (b"cross-origin-opener-policy", b"same-origin"),
        ]
        if frame_ancestors == "'none'":
            # X-Frame-Options cannot express an allow-list, so it is sent only when framing is fully forbidden.
            self.headers.append((b"x-frame-options", b"DENY"))
        if production:
            self.headers.append((b"strict-transport-security", b"max-age=31536000; includeSubDomains"))

    async def __call__(self, scope, receive, send) -> None:
        if scope["type"] != "http":
            await self.app(scope, receive, send)
            return

        async def send_with_headers(message):
            if message["type"] == "http.response.start":
                existing = {k.lower() for k, _ in message.get("headers", [])}
                message = {**message, "headers": [*message.get("headers", []),
                                                  *[h for h in self.headers if h[0] not in existing]]}
            await send(message)

        await self.app(scope, receive, send_with_headers)


# ── PII masking for logs ─────────────────────────────────────────────────────


def mask_phone(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    if len(digits) < 6:
        return "***"
    return f"+{digits[:1]}{'*' * (len(digits) - 3)}{digits[-2:]}"


def mask_name(name: str) -> str:
    return " ".join(f"{part[0]}***" for part in name.split() if part) or "***"
