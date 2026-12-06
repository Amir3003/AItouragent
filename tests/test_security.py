"""Headers, docs exposure, CORS, config hardening and static-asset hygiene."""

import re
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

from main import create_app
from tests.conftest import make_settings

ROOT = Path(__file__).resolve().parent.parent
PROD = dict(environment="production", session_secret_key="p" * 48)


def test_security_headers_present_everywhere(client):
    for path in ("/", "/health", "/nope", "/static/favicon.svg"):
        h = client.get(path).headers
        assert h["x-content-type-options"] == "nosniff" and h["x-frame-options"] == "DENY"
        assert h["referrer-policy"] == "strict-origin-when-cross-origin"
        assert "frame-ancestors 'none'" in h["content-security-policy"]


def test_csp_has_no_unsafe_inline_for_scripts(client):
    csp = client.get("/").headers["content-security-policy"]
    script_src = next(p for p in csp.split(";") if p.strip().startswith("script-src"))
    assert "'unsafe-inline'" not in script_src and "'unsafe-eval'" not in script_src
    style_src = next(p for p in csp.split(";") if p.strip().startswith("style-src "))
    assert "'unsafe-inline'" not in style_src
    assert "openrouter" not in csp and "openai" not in csp


def test_error_responses_also_carry_headers_and_hide_internals(client):
    r = client.post("/api/leads", content=b"x" * 70_000, headers={"Content-Type": "application/json"})
    assert r.status_code == 413 and "content-security-policy" in r.headers
    r = client.get("/api/flights/search?depart_date=bad")
    assert r.status_code == 422 and "Traceback" not in r.text and "/home/" not in r.text


def test_unhandled_error_does_not_leak_stack_trace(settings):
    app = create_app(settings)

    @app.get("/boom")
    async def boom():
        raise RuntimeError("secret internal path /srv/app")

    with TestClient(app, raise_server_exceptions=False) as c:
        r = c.get("/boom")
    assert r.status_code == 500 and r.json() == {"status": "error", "message": "Internal server error."}


def test_docs_are_open_in_dev_and_closed_in_production(client, client_factory):
    assert client.get("/docs").status_code == 200
    prod = client_factory(**PROD)
    for path in ("/docs", "/redoc", "/openapi.json"):
        assert prod.get(path).status_code == 404


def test_production_headers_and_secure_cookie(client_factory):
    prod = client_factory(**PROD)
    r = prod.post("/api/agent/chat", json={"message": "Turkey", "lang": "en"})
    assert "strict-transport-security" in r.headers
    assert "Secure" in r.headers["set-cookie"] and "HttpOnly" in r.headers["set-cookie"]


def test_production_refuses_weak_secret(tmp_path):
    for secret in ("change-me-to-random-32-bytes-hex", "short"):
        with pytest.raises(RuntimeError):
            create_app(make_settings(tmp_path, environment="production", session_secret_key=secret))


def test_cors_allows_only_configured_origins(client_factory):
    c = client_factory(allowed_origins="https://altoliteai.com,*")
    ok = c.options("/api/agent/chat", headers={"Origin": "https://altoliteai.com", "Access-Control-Request-Method": "POST"})
    bad = c.options("/api/agent/chat", headers={"Origin": "https://evil.example", "Access-Control-Request-Method": "POST"})
    assert ok.headers.get("access-control-allow-origin") == "https://altoliteai.com"
    assert "access-control-allow-origin" not in bad.headers
    assert "*" not in c.app.state.settings.origins


def test_removed_endpoints_stay_removed(client):
    assert client.post("/api/v1/search", json={}).status_code in (404, 405)


def test_frontend_has_no_inline_handlers_or_unsafe_sinks():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert not re.search(r"\son[a-z]+\s*=", html), "inline event handler in index.html"
    assert "javascript:" not in html and "<script>" not in html
    assert not re.search(r"onclick\s*=", js) and "eval(" not in js and "document.write" not in js
    assert "dangerouslySetInnerHTML" not in js


def test_frontend_api_wrapper_has_timeout_and_abort():
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "AbortController" in js and "timeoutMs = 15000" in js and "res.ok" in js
    assert "/api/leads" in js and "/api/v1/reprice" in js and "/api/agent/session" in js


def test_index_is_served_and_static_dir_is_not_listable(client):
    assert client.get("/").status_code == 200 and "Lanvek AI" in client.get("/").text
    assert client.get("/static/").status_code == 404
    assert client.get("/static/../main.py").status_code in (400, 404)


# ── UI redesign contracts ────────────────────────────────────────────────────
ARROWS = "→↓↑↗↘←➔➜➝"


def test_no_arrow_glyphs_in_ui_sources():
    for name in ("static/index.html", "static/app.js", "static/i18n.js"):
        text = (ROOT / name).read_text(encoding="utf-8")
        assert not any(ch in text for ch in ARROWS), name
        assert "&rarr;" not in text and "cta-arrow" not in text


def test_hero_stats_are_three_cards_plus_banner():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    grid = html[html.index('class="stat-grid"'):html.index('class="stat-banner"')]
    assert grid.count('class="stat-card"') == 3
    assert html.index('class="stat-banner"') > html.index('class="stat-grid"')
    assert html.count('class="stat-banner"') == 1 and "stat_manager" in html
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert "grid-template-columns: repeat(3, 1fr)" in css
    mobile = css[css.index("@media (max-width: 640px)"):]
    assert ".stat-grid { grid-template-columns: 1fr; }" in mobile


def test_palette_is_light_and_chat_is_wide():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert "--bg: #f1f5f9" in css and "--ink: #0f172a" in css and "--surface: #ffffff" in css
    for dark in ("#070d18", "#060b14", "#0b1528", "rgba(7, 13, 24"):
        assert dark not in css
    chat = css[css.index(".ai-workspace {"):css.index("}", css.index(".ai-workspace {"))]
    assert "max-width: 1200px" in chat


def test_room_cards_have_photo_column_and_selected_tariff_label():
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert "grid-template-columns: minmax(0, 2fr) minmax(0, 1fr)" in css       # 66.7% / 33.3%
    assert "object-fit: cover" in css and "aspect-ratio" in css
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "room-photo" in js and "PHOTO_FALLBACK" in js and "data-fallback" in js and "room_selected" in js
    i18n = (ROOT / "static" / "i18n.js").read_text(encoding="utf-8")
    assert "room_selected: 'Выбранный тариф'" in i18n and "room_selected: 'Selected rate'" in i18n
    assert "Базовый тариф" not in i18n and "room_standard" not in i18n and "room_standard" not in js
    assert (ROOT / "static" / "photo-fallback.svg").is_file()


# ── browser dark-mode protection, hero backdrop, lightbox ────────────────────
def test_page_is_locked_to_the_light_color_scheme():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert '<meta name="color-scheme" content="only light">' in html
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    root_block = css[css.index(":root {"):css.index("}", css.index(":root {"))]
    assert "color-scheme: only light;" in root_block
    assert "html, body { color-scheme: only light; background-color: #f8fafc; }" in css


def test_hero_uses_the_self_hosted_resort_photo_in_the_shared_top_backdrop(client):
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    ct = css[css.index(".ct {"):css.index("}", css.index(".ct {"))]
    assert "var(--ct-image, url('/static/hero-resort.jpg'))" in ct                 # the hero photo is the default of the top backdrop
    assert "rgba(15, 23, 42, 0.58) 0%" in ct                                      # navy tint keeps the white hero text readable
    photo = client.get("/static/hero-resort.jpg")
    assert photo.status_code == 200 and photo.content[:3] == b"\xff\xd8\xff" and len(photo.content) > 50_000
    assert photo.headers["content-type"] == "image/jpeg"
    assert "unsplash" not in ct                                                   # no third-party hotlink for the hero
    assert "rgba(248, 250, 252, 0.25) 0%, rgba(248, 250, 252, 0.65) 60%, #F8FAFC 100%" in ct   # fades into the page colour


def test_lightbox_markup_logic_and_styles():
    html = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
    assert 'id="lightbox"' in html and 'id="lightbox-img"' in html and 'id="lightbox-caption"' in html
    assert 'data-close-modal="lightbox"' in html and 'role="dialog"' in html[html.index('id="lightbox"') - 80:html.index('id="lightbox"') + 120]
    js = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
    assert "function openLightbox" in js and "Modals.open(lightbox)" in js and "zoom-icon" in js and "room-zoom" in js and "main-zoom" in js
    assert js.count("addEventListener('keydown'") >= 2 and "closeTop()" in js            # one Escape handler, stack based
    css = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
    assert "cursor: zoom-in" in css and ".zoom-icon" in css and ".lightbox {" in css and "z-index: 10001" in css


# ── configurable embedding (Hugging Face Space page iframe) ──────────────────
HF_FRAMES = "https://huggingface.co https://*.huggingface.co"


def test_framing_is_forbidden_by_default(client):
    r = client.get("/")
    assert "frame-ancestors 'none'" in r.headers["content-security-policy"] and r.headers["x-frame-options"] == "DENY"
    assert client.app.state.settings.cookie_samesite == "lax"


def test_frame_ancestors_allow_list_replaces_x_frame_options(client_factory):
    c = client_factory(frame_ancestors=HF_FRAMES)
    r = c.get("/")
    assert f"frame-ancestors {HF_FRAMES};" in r.headers["content-security-policy"] + ";"
    assert "x-frame-options" not in r.headers                         # cannot express an allow-list: omitted, CSP rules
    assert "object-src 'none'" in r.headers["content-security-policy"]


def test_frame_ancestors_rejects_header_injection(tmp_path):
    with pytest.raises(ValueError):
        make_settings(tmp_path, frame_ancestors="https://a.example; script-src *")
    with pytest.raises(ValueError):
        make_settings(tmp_path, frame_ancestors="x\r\nSet-Cookie: a=b")


def test_cross_site_iframe_cookie_is_samesite_none_and_secure(client_factory):
    c = client_factory(**PROD, frame_ancestors=HF_FRAMES, cookie_samesite="none")
    cookie = c.post("/api/agent/chat", json={"message": "Turkey", "lang": "en"}).headers["set-cookie"]
    assert "SameSite=none" in cookie and "Secure" in cookie and "HttpOnly" in cookie


def test_frame_ancestors_accepts_self_plus_origins(tmp_path):
    assert make_settings(tmp_path, frame_ancestors="'self' https://huggingface.co").frame_ancestors == "'self' https://huggingface.co"
    assert make_settings(tmp_path, frame_ancestors="").frame_ancestors == "'none'"
