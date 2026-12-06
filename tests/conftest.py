"""Shared fixtures. Every test gets its own temporary SQLite file: the real DB is never touched.

Set TEST_POSTGRES_URL (a throw-away PostgreSQL database) to run the same suite on PostgreSQL: each test then gets
its own schema instead of a file. Tests that open SQLite files directly are marked `sqlite_only` and skipped there.
"""

from __future__ import annotations

import asyncio
import hashlib
import os
import sys
from datetime import date, timedelta
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from config import Settings  # noqa: E402
from main import create_app  # noqa: E402

SECRET = "t" * 48
_ENV_KEYS = [
    "OPENROUTER_API_KEY", "GEMINI_API_KEY", "TELEGRAM_BOT_TOKEN", "TELEGRAM_CHAT_ID",
    "AMADEUS_CLIENT_ID", "AMADEUS_CLIENT_SECRET", "ENVIRONMENT", "DATABASE_URL", "SESSION_SECRET_KEY",
    "TRAVELPAYOUTS_TOKEN", "TRAVELPAYOUTS_MARKER", "LIVE_DATA_ENABLED", "FLIGHT_PROVIDERS", "PROVIDER_TIMEOUT_S",
    "PROVIDER_CACHE_TTL_S", "ADMIN_PASSWORD", "HOTELS_LIVE_ENABLED", "HOTELS_LIVE_BASE_URL",
    "BASE_URL", "GOOGLE_SITE_VERIFICATION",
]


@pytest.fixture(autouse=True)
def _clean_env(monkeypatch):
    for key in _ENV_KEYS:
        monkeypatch.delenv(key, raising=False)


@pytest.fixture(autouse=True)
def _reset_exchange_rates():
    """The manager's USD/EUR override lives in module state: every test starts and ends on the configured default."""
    import pricing_engine as pe

    pe.reset_rates()
    yield
    pe.reset_rates()


_PG_SCHEMAS: list[tuple[str, str]] = []


def _postgres_url_for(tmp_path) -> str:
    """A URL whose search_path is a private schema (created here, dropped when the session ends)."""
    import psycopg

    base = os.environ["TEST_POSTGRES_URL"]
    schema = "t_" + hashlib.sha1(str(tmp_path).encode()).hexdigest()[:16]
    with psycopg.connect(base, autocommit=True) as conn:
        conn.execute(f'CREATE SCHEMA IF NOT EXISTS "{schema}"')
    _PG_SCHEMAS.append((base, schema))
    return f"{base}{'&' if '?' in base else '?'}options=-csearch_path%3D{schema}"


def pytest_collection_modifyitems(config, items):
    if os.environ.get("TEST_POSTGRES_URL"):
        skip = pytest.mark.skip(reason="opens SQLite files directly (TEST_POSTGRES_URL is set)")
        for item in items:
            if "sqlite_only" in item.keywords:
                item.add_marker(skip)


def pytest_configure(config):
    config.addinivalue_line("markers", "sqlite_only: needs a SQLite file, skipped when TEST_POSTGRES_URL is set")


@pytest.fixture(scope="session", autouse=True)
def _drop_postgres_schemas():
    yield
    if _PG_SCHEMAS:
        import psycopg

        for base, schema in _PG_SCHEMAS:
            with psycopg.connect(base, autocommit=True) as conn:
                conn.execute(f'DROP SCHEMA IF EXISTS "{schema}" CASCADE')


def make_settings(tmp_path, **overrides) -> Settings:
    database_url = _postgres_url_for(tmp_path) if os.environ.get("TEST_POSTGRES_URL") else f"sqlite:///{tmp_path}/test.db"
    values = dict(
        fx_sync_enabled=False,          # tests never reach the network; FX tests switch it on with a mock transport
        database_url=database_url,
        session_secret_key=SECRET,
        environment="development",
    )
    values.update(overrides)
    return Settings(_env_file=None, **values)


@pytest.fixture
def settings(tmp_path) -> Settings:
    return make_settings(tmp_path)


@pytest.fixture
def client(settings):
    with TestClient(create_app(settings)) as c:
        yield c


@pytest.fixture
def client_factory(tmp_path):
    """Build clients with custom settings / transports (each with its own DB file)."""
    opened: list[TestClient] = []

    def factory(**kwargs):
        http_client = kwargs.pop("http_client", None)
        llm_client = kwargs.pop("llm_client", None)
        cl = TestClient(create_app(make_settings(tmp_path, **kwargs), http_client=http_client, llm_client=llm_client))
        cl.__enter__()
        opened.append(cl)
        return cl

    yield factory
    for cl in opened:
        cl.__exit__(None, None, None)


def future(days: int = 40) -> date:
    return date.today() + timedelta(days=days)


def run(coro):
    return asyncio.run(coro)


def search_message(iso: str, *, country="Dubai", nights=7, adults=2, budget="3 million tenge") -> str:
    return f"{country} for {nights} nights, {adults} adults, check in {iso}, budget {budget}"
