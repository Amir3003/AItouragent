"""Application settings for Lanvek AI (pydantic-settings + python-dotenv)."""

from __future__ import annotations

import logging
import re
import secrets
from functools import lru_cache
from pathlib import Path
from typing import Literal, Optional

from dotenv import load_dotenv
from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

load_dotenv()  # populate os.environ from `.env` (never overrides real env vars)

logger = logging.getLogger("altolite_ai.config")

BASE_DIR = Path(__file__).resolve().parent
SESSION_SECRET_PLACEHOLDER = "change-me-to-random-32-bytes-hex"
LOCAL_ADMIN_PASSWORD = "altolite-admin-local"  # development only; production needs ADMIN_PASSWORD


class Settings(BaseSettings):
    """Typed runtime configuration, read from environment variables / `.env`."""

    model_config = SettingsConfigDict(env_file=".env", extra="ignore", case_sensitive=False)

    app_name: str = "Lanvek AI"
    environment: str = "development"
    # Public origin used in canonical URLs, robots.txt and sitemap.xml (no trailing slash).
    base_url: str = "https://lanvek-ai.com"
    # Google Search Console "HTML tag" token: rendered as <meta name="google-site-verification"> on the home page.
    google_site_verification: str = ""
    database_url: str = "sqlite:///./altolite_ai.db"
    session_secret_key: str = SESSION_SECRET_PLACEHOLDER

    openrouter_api_key: str = ""
    gemini_api_key: str = ""
    gemini_model: str = "gemini-2.5-flash"
    openrouter_model: str = "google/gemini-2.5-flash-lite"

    telegram_bot_token: str = ""
    telegram_chat_id: str = ""

    amadeus_client_id: str = ""
    amadeus_client_secret: str = ""
    amadeus_base_url: str = "https://test.api.amadeus.com"

    # Live flight data (Travelpayouts / Aviasales Data API). Without a token the app keeps its indicative tariffs.
    live_data_enabled: bool = True
    flight_providers: str = "travelpayouts,amadeus"
    travelpayouts_token: Optional[str] = None
    travelpayouts_marker: Optional[str] = None
    provider_timeout_s: float = Field(default=3.5, gt=0, le=30)
    provider_cache_ttl_s: int = Field(default=1800, ge=1)

    kzt_per_usd: int = Field(default=500, ge=1, le=100_000)

    # Manager CRM (/admin). Unset in production = the panel is disabled; in development a local default is used.
    admin_password: str = ""
    admin_session_days: int = Field(default=30, ge=1, le=90)

    # Pluggable live hotel prices (Hotellook-compatible `cache.json` API). OFF by default: Travelpayouts closed
    # Hotellook on 2025-10-20, so there is no public endpoint to point this at today.
    # Exchange rates: official National Bank of Kazakhstan feed + operator spread (see providers/fx_rates.py)
    fx_sync_enabled: bool = True
    fx_nbk_url: str = "https://nationalbank.kz/rss/rates_all.xml"
    fx_fallback_url: str = "https://open.er-api.com/v6/latest/USD"
    fx_timeout_s: float = Field(default=4.0, gt=0, le=4.0)
    fx_ttl_s: int = Field(default=21600, ge=60)

    hotels_live_enabled: bool = False
    hotels_live_base_url: str = ""
    hotels_live_ttl_s: int = Field(default=1800, ge=1)
    hotels_live_timeout_s: float = Field(default=3.0, gt=0, le=3.0)
    allowed_origins: str = "http://localhost:8000,http://127.0.0.1:8000"

    # Embedding (e.g. the Hugging Face Space page shows the app in an iframe). Strict by default.
    frame_ancestors: str = "'none'"
    cookie_samesite: Literal["lax", "strict", "none"] = "lax"

    # Operational limits (not exposed in .env.example on purpose).
    session_ttl_hours: int = Field(default=24, ge=1, le=24 * 30)
    session_cleanup_interval_s: int = Field(default=600, ge=1)

    # Keep-alive ping: a free Render instance sleeps after ~15 minutes without traffic. When the public URL is known
    # (Render sets RENDER_EXTERNAL_URL itself, KEEP_ALIVE_URL overrides it) the app calls its own /health.
    keep_alive_url: str = ""
    render_external_url: str = ""
    keep_alive_interval_s: int = Field(default=600, ge=1)
    max_body_bytes: int = Field(default=64 * 1024, ge=1024)
    chat_rate_limit: int = 25
    chat_rate_window_s: int = 60
    lead_rate_limit: int = 5
    lead_rate_window_s: int = 600
    upload_rate_limit: int = 40
    upload_rate_window_s: int = 600
    passport_rate_limit: int = 5          # POST /api/leads/{id}/tourists: passport data attempts per IP
    passport_rate_window_s: int = 600
    admin_login_max_failures: int = 5     # failed /api/admin/login attempts in a row ...
    admin_login_lock_s: int = 900         # ... lock that IP out for 15 minutes
    upload_token_max_failures: int = 10   # wrong passport-link tokens per IP before a 15 minute lock
    # Per-IP limits read X-Forwarded-For only behind a real proxy. None = decide by environment (production: yes).
    trust_forwarded_for: Optional[bool] = None
    api_rate_limit: int = 60
    api_rate_window_s: int = 60
    llm_timeout_s: float = 5.0
    pipeline_deadline_s: float = 8.0

    @field_validator("environment")
    @classmethod
    def _normalize_env(cls, value: str) -> str:
        return value.strip().lower() or "development"

    @field_validator("frame_ancestors")
    @classmethod
    def _safe_frame_ancestors(cls, value: str) -> str:
        value = value.strip() or "'none'"
        source = r"(?:'none'|'self'|[A-Za-z0-9:/*.\-]+)"
        if not re.fullmatch(rf"{source}(?: {source})*", value):
            raise ValueError("FRAME_ANCESTORS may contain only 'none', 'self' or space-separated origins")
        return value

    @property
    def keep_alive_target(self) -> str:
        """Base URL to ping, or "" when keep-alive is off (no URL configured, or not an http(s) URL)."""
        url = (self.keep_alive_url or self.render_external_url).strip().rstrip("/")
        return url if url.lower().startswith(("http://", "https://")) else ""

    @property
    def is_production(self) -> bool:
        return self.environment == "production"

    @property
    def forwarded_for_trusted(self) -> bool:
        return self.is_production if self.trust_forwarded_for is None else self.trust_forwarded_for

    @property
    def origins(self) -> list[str]:
        return [o.strip() for o in self.allowed_origins.split(",") if o.strip() and o.strip() != "*"]

    @property
    def uses_postgres(self) -> bool:
        return self.database_url.startswith(("postgres://", "postgresql://"))

    @property
    def database_target(self) -> Path | str:
        """What `Database` opens: the PostgreSQL URL as is, or the resolved SQLite file path."""
        return self.database_url if self.uses_postgres else self.database_path

    @property
    def database_path(self) -> Path:
        prefix = "sqlite:///"
        if not self.database_url.startswith(prefix):
            raise ValueError("DATABASE_URL must start with sqlite:/// or postgresql://")
        raw = self.database_url[len(prefix):]
        path = Path(raw)
        return path if path.is_absolute() else (BASE_DIR / path).resolve()

    @property
    def flight_provider_names(self) -> list[str]:
        return [n.strip().lower() for n in self.flight_providers.split(",") if n.strip()]

    @property
    def telegram_enabled(self) -> bool:
        return bool(self.telegram_bot_token and self.telegram_chat_id)

    @property
    def hotels_live_active(self) -> bool:
        return bool(self.hotels_live_enabled and self.hotels_live_base_url.strip() and self.travelpayouts_token)

    def resolve_admin_password(self) -> str:
        """The manager password; empty means "admin disabled" (production without ADMIN_PASSWORD)."""
        if self.admin_password.strip():
            return self.admin_password.strip()
        return "" if self.is_production else LOCAL_ADMIN_PASSWORD

    def resolve_secret(self) -> str:
        """Return the HMAC secret; refuse weak secrets in production."""
        secret = self.session_secret_key
        weak = secret == SESSION_SECRET_PLACEHOLDER or len(secret) < 32
        if weak and self.is_production:
            raise RuntimeError("SESSION_SECRET_KEY must be a random value of >= 32 characters in production")
        if weak:
            logger.warning("SESSION_SECRET_KEY is not set; using an ephemeral key (sessions reset on restart)")
            return secrets.token_hex(32)
        return secret


@lru_cache
def get_settings() -> Settings:
    return Settings()
