"""Official KZT rates: National Bank XML parsing, fallback, cache, operator spread, admin fields and persistence."""

from __future__ import annotations

import asyncio
import json
import time

import httpx
import pytest
from fastapi.testclient import TestClient

import pricing_engine as pe
from main import create_app
from providers.fx_rates import (FxRateService, FxSnapshot, FxUnavailable, parse_er_api, parse_nbk_xml, KEY_USD)
from tests.conftest import future, make_settings

PASSWORD = "s3cret-manager-pass"


def nbk_xml(usd="487.12", eur="571.40", usd_quant="1", extra="") -> str:
    def item(code, value, quant="1", date="04.12.2026"):
        return (f"<item><title>{code}</title><pubDate>{date}</pubDate><description>{value}</description>"
                f"<quant>{quant}</quant><index>UP</index><change>+1.0</change><link></link></item>")
    return ('<?xml version="1.0" encoding="utf-8"?><rss version="2.0"><channel><title>Official exchange rates</title>'
            + item("AMD", "12.7", "10") + item("EUR", eur) + item("USD", usd, usd_quant) + extra + "</channel></rss>")


ER_API = {"result": "success", "base_code": "USD", "rates": {"USD": 1, "KZT": 490.0, "EUR": 0.86}}


class Upstream:
    """httpx mock transport: counts calls per host and serves canned answers."""

    def __init__(self, nbk=None, er=None, delay=0.0):
        self.nbk, self.er, self.delay, self.calls = nbk, er, delay, []

    async def __call__(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.host)
        if self.delay:
            await asyncio.sleep(self.delay)
        if request.url.host == "nationalbank.kz":
            if self.nbk is None:
                return httpx.Response(503)
            return httpx.Response(200, text=self.nbk, headers={"content-type": "application/xml"})
        if request.url.host == "open.er-api.com":
            return httpx.Response(200, json=self.er) if self.er is not None else httpx.Response(500)
        return httpx.Response(404)

    def client(self) -> httpx.AsyncClient:
        return httpx.AsyncClient(transport=httpx.MockTransport(self))


# ── parsing ──────────────────────────────────────────────────────────────────
def test_nbk_xml_is_parsed_per_unit_with_the_published_date():
    rates, date = parse_nbk_xml(nbk_xml())
    assert rates == {"USD": 487.12, "EUR": 571.40} and date == "04.12.2026"


def test_nbk_quant_divides_the_rate_and_commas_are_accepted():
    rates, _ = parse_nbk_xml(nbk_xml(usd="4871,2", usd_quant="10"))
    assert rates["USD"] == pytest.approx(487.12)


@pytest.mark.parametrize("text", ["", "not xml", nbk_xml(eur="").replace("<item><title>EUR</title>", "<item><title>GBP</title>"),
                                  nbk_xml(usd="abc"), nbk_xml(usd="0.5"), nbk_xml(usd="999999"),
                                  '<!DOCTYPE x [<!ENTITY a "b">]>' + nbk_xml()])
def test_broken_nbk_feeds_are_rejected(text):
    with pytest.raises(ValueError):
        parse_nbk_xml(text)


def test_er_api_gives_usd_and_cross_eur():
    rates = parse_er_api(ER_API)
    assert rates["USD"] == 490.0 and rates["EUR"] == pytest.approx(490.0 / 0.86)
    for bad in (None, {}, {"result": "error"}, {"result": "success", "rates": {}}, {"result": "success", "rates": {"KZT": 490, "EUR": 0}}):
        with pytest.raises(ValueError):
            parse_er_api(bad)


# ── service: fallback, cache, timeout ────────────────────────────────────────
def run(coro):
    return asyncio.run(coro)


def test_nbk_is_preferred_and_the_fallback_is_not_called():
    up = Upstream(nbk=nbk_xml(), er=ER_API)

    async def go():
        async with up.client() as http:
            return await FxRateService(http).refresh()

    snap = run(go())
    assert snap.source == "nbk" and snap.usd_kzt == 487.12 and snap.eur_kzt == 571.40 and up.calls == ["nationalbank.kz"]


@pytest.mark.parametrize("nbk", [None, "<rss><channel></channel></rss>", "garbage"])
def test_fallback_is_used_when_the_national_bank_is_down_or_unreadable(nbk):
    up = Upstream(nbk=nbk, er=ER_API)

    async def go():
        async with up.client() as http:
            return await FxRateService(http).refresh()

    snap = run(go())
    assert snap.source == "er-api" and snap.usd_kzt == 490.0 and up.calls == ["nationalbank.kz", "open.er-api.com"]


def test_nothing_changes_when_both_sources_fail():
    async def go():
        async with Upstream().client() as http:
            service = FxRateService(http)
            service.restore(FxSnapshot(480.0, 560.0, "nbk", 1))
            with pytest.raises(FxUnavailable):
                await service.refresh(force=True)
            return service

    service = run(go())
    assert service.snapshot.usd_kzt == 480.0 and service.last_error                          # the last good rate stays


def test_result_is_cached_for_six_hours_and_force_skips_the_cache():
    up, now = Upstream(nbk=nbk_xml()), [1_000_000.0]

    async def go():
        async with up.client() as http:
            service = FxRateService(http, clock=lambda: now[0])
            assert await service.refresh() is not None
            assert await service.refresh() is None and len(up.calls) == 1                      # fresh: no request
            now[0] += 6 * 3600 - 1
            assert await service.refresh() is None and len(up.calls) == 1
            now[0] += 2                                                                         # older than 6 h
            assert await service.refresh() is not None and len(up.calls) == 2
            assert await service.refresh(force=True) is not None and len(up.calls) == 3

    run(go())


def test_each_source_is_cut_off_at_the_timeout_and_never_longer_than_four_seconds():
    up = Upstream(nbk=nbk_xml(), er=ER_API, delay=5)

    async def go():
        async with up.client() as http:
            service = FxRateService(http, timeout_s=60)
            assert service.timeout_s == 4.0
            service.timeout_s = 0.2                                                             # keep the test fast
            started = time.monotonic()
            with pytest.raises(FxUnavailable):
                await service.refresh()
            return time.monotonic() - started

    assert run(go()) < 2


def test_snapshot_roundtrips_through_app_settings_values():
    snap = FxSnapshot(487.12, 571.4, "nbk", 1_800_000_000, "04.12.2026")
    assert FxSnapshot.from_settings(snap.to_settings()) == snap
    assert FxSnapshot.from_settings({}) is None and FxSnapshot.from_settings({KEY_USD: "x"}) is None
    assert FxSnapshot.from_settings({**snap.to_settings(), KEY_USD: "1"}) is None             # out of range: ignored


# ── pricing engine: official rate + spread ───────────────────────────────────
def test_auto_mode_adds_the_spread_in_tenge_to_the_official_rate():
    pe.set_fx("auto", 9.0, 487.12, 571.40)
    assert pe.usd_kzt(500) == 496 and pe.eur_kzt(500) == 580                                   # 487.12 + 9 and 571.40 + 9, whole tenge
    pe.set_fx("auto", 0.0, 487.12, 571.40)
    assert pe.usd_kzt(500) == 487
    pe.set_fx("auto", 20.0, 487.12, 571.40)
    assert pe.usd_kzt(500) == 507


def test_manual_mode_and_missing_official_rate_use_the_manual_values():
    pe.set_rates(520, 600)
    pe.set_fx("manual", 9.0, 487.12, 571.40)
    assert (pe.usd_kzt(500), pe.eur_kzt(500)) == (520, 600)
    pe.set_fx("auto", 9.0, None, None)                                                          # nothing fetched yet
    assert (pe.usd_kzt(500), pe.eur_kzt(500)) == (520, 600)
    pe.set_rates(None, None)
    assert pe.usd_kzt(500) == 500 and pe.eur_kzt(500) == round(500 * pe.DEFAULT_EUR_PER_USD)


# ── admin API ────────────────────────────────────────────────────────────────
def admin_client(client_factory, upstream=None, **settings):
    http = upstream.client() if upstream else None
    c = client_factory(admin_password=PASSWORD, http_client=http, **settings)
    assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
    return c


def test_settings_expose_the_new_fields_with_sane_defaults(client_factory):
    c = admin_client(client_factory)
    s = c.get("/api/admin/settings").json()
    assert s["fx_mode"] == "auto" and s["fx_spread_kzt"] == 9.0
    assert s["nbk_usd_kzt"] is None and s["nbk_eur_kzt"] is None and s["fx_updated_at"] is None
    assert s["effective_usd_kzt"] == 500 and s["effective_eur_kzt"] == 540                     # nothing fetched: configured default
    assert s["fx_sync_enabled"] is False


def test_sync_endpoint_pulls_the_official_rate_and_prices_follow_it(client_factory):
    up = Upstream(nbk=nbk_xml())
    c = admin_client(client_factory, up)
    body = dict(hotel_id="htl-011", nights=7, adults=2, check_in=future().isoformat(), meal_plan="BB")
    before = c.post("/api/v1/reprice", json=body).json()["price"]
    r = c.post("/api/admin/settings/sync-nbk")
    assert r.status_code == 200, r.text
    s = r.json()
    assert (s["nbk_usd_kzt"], s["nbk_eur_kzt"]) == (487.12, 571.4) and s["fx_source"] == "nbk" and s["fx_rate_date"] == "04.12.2026"
    assert s["fx_updated_at"].endswith("+00:00") and s["fx_error"] is None
    assert (s["effective_usd_kzt"], s["effective_eur_kzt"]) == (496, 580)                      # +9 KZT spread
    after = c.post("/api/v1/reprice", json=body).json()["price"]
    assert after["total_price_kzt"] == before["total_price_kzt"]
    assert after["total_price_usd"] == round(before["total_price_kzt"] / 496)
    assert c.get("/api/admin/hotels").json()["rate_usd_kzt"] == 496


def test_spread_and_mode_changes_apply_instantly(client_factory):
    c = admin_client(client_factory, Upstream(nbk=nbk_xml()))
    c.post("/api/admin/settings/sync-nbk")
    s = c.patch("/api/admin/settings", json={"fx_spread_kzt": 10}).json()
    assert s["fx_spread_kzt"] == 10 and s["effective_usd_kzt"] == 497 and s["effective_eur_kzt"] == 581
    s = c.patch("/api/admin/settings", json={"fx_spread_kzt": 0}).json()
    assert s["effective_usd_kzt"] == 487
    s = c.patch("/api/admin/settings", json={"fx_mode": "manual", "usd_kzt": 530, "eur_kzt": 610}).json()
    assert s["fx_mode"] == "manual" and (s["effective_usd_kzt"], s["effective_eur_kzt"]) == (530, 610)
    assert s["nbk_usd_kzt"] == 487.12                                                            # the official rate is still shown
    s = c.patch("/api/admin/settings", json={"fx_mode": "auto"}).json()
    assert s["effective_usd_kzt"] == 487 and s["usd_kzt"] == 530                                 # manual values are kept for later


@pytest.mark.parametrize("body", [{}, {"fx_mode": "mixed"}, {"fx_spread_kzt": -1}, {"fx_spread_kzt": 51}, {"fx_spread_kzt": "a"}, {"nbk_usd_kzt": 5}])
def test_new_settings_are_validated(client_factory, body):
    assert admin_client(client_factory).patch("/api/admin/settings", json=body).status_code == 422


def test_failed_sync_keeps_the_last_rate_and_reports_502(client_factory):
    up = Upstream(nbk=nbk_xml())
    c = admin_client(client_factory, up)
    c.post("/api/admin/settings/sync-nbk")
    up.nbk = None                                                                                # the bank goes down, no fallback either
    r = c.post("/api/admin/settings/sync-nbk")
    assert r.status_code == 502 and r.json()["status"] == "error" and r.json()["effective_usd_kzt"] == 496
    assert c.get("/api/admin/settings").json()["fx_error"]


def test_fallback_source_is_reported(client_factory):
    c = admin_client(client_factory, Upstream(nbk=None, er=ER_API))
    s = c.post("/api/admin/settings/sync-nbk").json()
    assert s["fx_source"] == "er-api" and s["nbk_usd_kzt"] == 490.0 and s["effective_usd_kzt"] == 499


def test_sync_requires_a_session(client_factory):
    assert client_factory(admin_password=PASSWORD).post("/api/admin/settings/sync-nbk").status_code == 401


# ── persistence and startup ──────────────────────────────────────────────────
def test_rate_mode_and_spread_survive_a_restart_without_network(tmp_path):
    settings = make_settings(tmp_path, admin_password=PASSWORD)
    with TestClient(create_app(settings, http_client=Upstream(nbk=nbk_xml()).client())) as c:
        c.post("/api/admin/login", json={"password": PASSWORD})
        c.post("/api/admin/settings/sync-nbk")
        c.patch("/api/admin/settings", json={"fx_spread_kzt": 8.5})
        before = c.get("/api/admin/settings").json()
    pe.reset_rates()                                                                             # a fresh process
    with TestClient(create_app(settings, http_client=Upstream().client())) as c2:                # and every source is down
        c2.post("/api/admin/login", json={"password": PASSWORD})
        after = c2.get("/api/admin/settings").json()
    assert after["effective_usd_kzt"] == before["effective_usd_kzt"] == 496 and after["fx_spread_kzt"] == 8.5
    assert after["nbk_usd_kzt"] == 487.12 and after["fx_updated_at"] == before["fx_updated_at"]


def test_startup_refreshes_a_stale_rate_in_the_background(tmp_path):
    settings = make_settings(tmp_path, admin_password=PASSWORD, fx_sync_enabled=True)
    with TestClient(create_app(settings, http_client=Upstream(nbk=nbk_xml()).client())) as c:
        c.post("/api/admin/login", json={"password": PASSWORD})
        for _ in range(50):
            s = c.get("/api/admin/settings").json()
            if s["nbk_usd_kzt"]:
                break
            time.sleep(0.1)
        assert s["nbk_usd_kzt"] == 487.12 and s["effective_usd_kzt"] == 496 and s["fx_sync_enabled"] is True


def test_the_synced_rate_changes_chat_budgets_in_dollars(client_factory):
    c = admin_client(client_factory, Upstream(nbk=nbk_xml()))
    c.post("/api/admin/settings/sync-nbk")
    res = c.post("/api/agent/chat", json={"message": f"Dubai for 7 nights, 2 adults, check in {future().isoformat()}, budget $7000", "lang": "en"}).json()
    assert res["slots"]["budget_kzt"] == 7000 * 496
