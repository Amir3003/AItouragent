"""Keep-alive ping and the cheap /health answers; plus the softened passport copy on the site."""

import asyncio
import re
from pathlib import Path

import httpx
import pytest

from config import Settings
from main import keep_alive_loop

STATIC = Path(__file__).resolve().parent.parent / "static"


# ── /health ──────────────────────────────────────────────────────────────────
def test_health_answers_get_and_head(client):
    got = client.get("/health")
    assert got.status_code == 200 and got.json()["status"] == "ok"
    head = client.head("/health")
    assert head.status_code == 200 and head.content == b""


# ── settings ─────────────────────────────────────────────────────────────────
@pytest.mark.parametrize("kwargs,expected", [
    ({}, ""),
    ({"render_external_url": "https://voyage.onrender.com/"}, "https://voyage.onrender.com"),
    ({"keep_alive_url": "https://own.example/", "render_external_url": "https://voyage.onrender.com"}, "https://own.example"),
    ({"keep_alive_url": "not-a-url"}, ""),
])
def test_keep_alive_target(kwargs, expected):
    assert Settings(_env_file=None, **kwargs).keep_alive_target == expected


def test_no_url_means_no_background_ping(client_factory):
    c = client_factory()
    assert c.app.state.settings.keep_alive_target == ""


# ── the loop ─────────────────────────────────────────────────────────────────
def _run(loop_coro_factory, seconds):
    async def go():
        task = asyncio.create_task(loop_coro_factory())
        await asyncio.sleep(seconds)
        task.cancel()
        await asyncio.gather(task, return_exceptions=True)
    asyncio.run(go())


def test_loop_pings_health_with_a_short_timeout():
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append((request.method, str(request.url), request.extensions["timeout"]["read"]))
        return httpx.Response(200)

    async def factory():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            await keep_alive_loop(http, "https://voyage.onrender.com", 0.01)

    _run(factory, 0.15)
    assert len(seen) >= 2
    assert all(m == "GET" and u == "https://voyage.onrender.com/health" and to == 5.0 for m, u, to in seen)


def test_loop_survives_network_errors_silently():
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(1)
        raise httpx.ConnectError("down")

    async def factory():
        async with httpx.AsyncClient(transport=httpx.MockTransport(handler)) as http:
            await keep_alive_loop(http, "https://x.example", 0.01)

    _run(factory, 0.15)
    assert len(calls) >= 2           # kept going after the first failure


# ── site copy ────────────────────────────────────────────────────────────────
def test_success_text_never_shows_the_internal_lead_number():
    i18n = (STATIC / "i18n.js").read_text(encoding="utf-8")
    app = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "res.lead_id, kzt" not in app and "t('pp_resume', lead.id)" not in app
    for lang_start in ("  en: {", "  ru: {", "  kk: {"):
        block = i18n[i18n.index(lang_start):]
        ref = re.search(r"booking_success_ref: \(total\) => `([^`]*)`", block).group(1)
        assert "#" not in ref and "№" not in ref and "${total}" in ref
    assert "booking_success_ref: (total) => `Индикативная сумма: ${total}. Менеджер свяжется с вами для подтверждения тарифа, мест и номера. Пока ничего не забронировано и не оплачено.`" in i18n
    assert "№" not in re.search(r"pp_resume: [^\n]*", i18n).group(0)


def test_passport_step_is_explained_as_optional_in_all_languages():
    i18n = (STATIC / "i18n.js").read_text(encoding="utf-8")
    assert "pp_open: 'Заполнить данные для договора (по желанию)'" in i18n
    assert "Необязательно прямо сейчас — при желании вы можете заранее указать данные для быстрого оформления договора" in i18n
    assert "pp_open: 'Fill in contract details (optional)'" in i18n and "pp_open: 'Шарт үшін деректерді толтыру (қалауыңызша)'" in i18n
    assert i18n.count("pp_optional:") == 3 and i18n.count("pp_resume:") == 3
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="passport-optional"' in html and html.count('data-i18n="pp_open"') == 2
