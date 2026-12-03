"""UX polish: structured assistant replies, hero copy, logo, country backdrops, collapsible examples."""

import re
from pathlib import Path

import pytest

import agents.messages as msg
from schemas import SUPPORTED_COUNTRIES
from tests.conftest import future, search_message

ROOT = Path(__file__).resolve().parent.parent
STATIC = ROOT / "static"
NB = " "


def _chat(client, text, lang="ru"):
    r = client.post("/api/agent/chat", json={"message": text, "lang": lang})
    assert r.status_code == 200
    return r.json()


def _slug(country: str) -> str:
    return country.lower().replace(" ", "-")


# ── structured replies ───────────────────────────────────────────────────────
def test_complete_reply_is_a_labelled_column_with_blank_lines(client):
    iso = future().isoformat()
    reply = _chat(client, search_message(iso, country="Vietnam", nights=6, budget="2 million tenge"), lang="ru")["reply"]
    paragraphs = reply.split("\n\n")
    assert re.fullmatch(r"Подборка готова — нашли \d (вариант|варианта|вариантов) в рамках бюджета до 2" + NB + "000" + NB + "000 ₸:", paragraphs[0])
    bullets = paragraphs[1].split("\n")
    assert [b.split(":")[0] for b in bullets] == [
        "• Направление", "• Даты и длительность", "• Состав", "• Стоимость полного пакета", "• Главная рекомендация",
    ]
    assert bullets[0] == "• Направление: Вьетнам (вылет из Астаны)"
    assert "(6 ночей)" in bullets[1] and bullets[2] == "• Состав: 2 взрослых"
    assert "(перелёт + отель + питание)" in bullets[3] and "₸" in bullets[4] and "зв., рейтинг" in bullets[4]
    # the passport question is its own paragraph at the very end
    assert paragraphs[-1].startswith("Подскажите, у всех ли туристов есть действующие загранпаспорта")


def test_structured_reply_in_english_and_kazakh(client_factory):
    iso = future().isoformat()
    en = _chat(client_factory(), search_message(iso, country="Vietnam", nights=6, budget="2 million tenge"), lang="en")["reply"]
    assert en.startswith("Your selection is ready — found ") and "\n\n• Destination: Vietnam (departing from Astana)\n" in en
    assert "• Dates and length:" in en and "• Party: 2 adults\n" in en and "• Top pick:" in en and "(6 nights)" in en
    kk = _chat(client_factory(), search_message(iso, country="Vietnam", nights=6, budget="2 million tenge"), lang="kk")["reply"]
    assert kk.startswith("Таңдау дайын — ") and "• Бағыт: Вьетнам (ұшу қаласы: Астана)" in kk and "(6 түн)" in kk


def test_reply_has_no_emoji_and_keeps_sums_unbreakable(client):
    reply = _chat(client, search_message(future().isoformat(), country="Vietnam", budget="2 million tenge"), lang="ru")["reply"]
    assert not re.search("[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", reply)
    assert not re.search(r"\d \d{3}", reply)  # thousands are joined by a non-breaking space
    assert msg.money(1513700) == f"1{NB}513{NB}700"


@pytest.mark.parametrize("n,expected", [(1, "1 ночь"), (2, "2 ночи"), (5, "5 ночей"), (11, "11 ночей"), (21, "21 ночь"), (24, "24 ночи")])
def test_russian_night_plurals(n, expected):
    assert msg.nights_label("ru", n) == expected


def test_option_party_and_departure_labels():
    assert [msg.options_label("ru", n) for n in (1, 3, 5)] == ["1 вариант", "3 варианта", "5 вариантов"]
    assert msg.options_label("en", 1) == "1 option" and msg.options_label("en", 3) == "3 options"
    assert msg.party_line("ru", 2, 0) == "2 взрослых" and msg.party_line("ru", 1, 1) == "1 взрослый, 1 ребёнок"
    assert msg.party_line("ru", 2, 3) == "2 взрослых, 3 ребёнка" and msg.party_line("en", 1, 2) == "1 adult, 2 children"
    assert msg.departure_label("ru", "Almaty") == "вылет из Алматы" and msg.departure_label("en", "Shymkent") == "departing from Shymkent"


def test_reply_renderer_never_uses_innerhtml_for_assistant_text():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    block = js[js.index("function renderReply"):js.index("function renderPrompts")]
    assert "innerHTML" not in block and "textContent" in block and "reply-list" in block


# ── hero copy ────────────────────────────────────────────────────────────────
def test_hero_titles_and_subtitles_do_not_end_with_a_period():
    i18n = (STATIC / "i18n.js").read_text(encoding="utf-8")
    for key in ("hero_eyebrow", "hero_title", "hero_desc", "hero_cta", "section_intro_title", "top5_heading", "bespoke_label"):
        values = re.findall(rf"\n\s+{key}: '((?:[^'\\]|\\.)*)'", i18n)
        assert len(values) >= 3, key
        for value in values:
            plain = re.sub(r"<[^>]+>", "", value).strip()
            assert not plain.endswith("."), f"{key}: {plain!r}"
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    hero = html[html.index('<section class="hero-section">'):html.index("</section>")]
    for tag in ("h1", "p"):
        for text in re.findall(rf"<{tag}[^>]*>(.*?)</{tag}>", hero, flags=re.S):
            assert not re.sub(r"<[^>]+>", "", text).strip().endswith(".")
    assert "Altolite AI.<" not in html and "Altolite AI.<br>" not in i18n


def test_hero_fades_smoothly_into_the_chat_section():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    fade = css[css.index(".hero-section::after"):css.index(".hero-copy {")]
    assert int(re.search(r"height:\s*(\d+)px", fade).group(1)) >= 240
    assert fade.count("rgba(241, 245, 249") >= 6 and "#f1f5f9 100%" in fade   # eased multi-stop gradient to the page colour


def test_hero_photo_extends_underneath_the_chat_heading():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    hero = css[css.index(".hero-section {"):css.index(".hero-section::after")]
    assert re.search(r"margin-bottom:\s*-\d{3}px", hero)                      # the hero box reaches into the chat section
    fade = css[css.index(".hero-section::after"):css.index(".hero-copy {")]
    assert int(re.search(r"height:\s*(\d+)px", fade).group(1)) >= 420          # long fade, dissolves inside the chat area
    assert re.search(r"\.ai-section \{[^}]*position: relative[^}]*z-index: 1", css)  # heading stays above the photo
    assert "0.99" in fade                                                       # practically solid under the heading text


# ── logo ─────────────────────────────────────────────────────────────────────
def test_new_vector_logo_replaces_the_letter_v():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert ">V<" not in html and html.count('<use href="#logo-mark"/>') == 2   # header + footer
    for colour in ("#0EA5E9", "#0284C7"):
        assert colour in (STATIC / "favicon.svg").read_text(encoding="utf-8") and colour in html
    assert "<title>Altolite AI |" in html and len(re.search(r"<title>(.*?)</title>", html).group(1)) <= 32
    assert (STATIC / "apple-touch-icon.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert 'rel="apple-touch-icon"' in html


def test_logo_is_a_bird_wing_monogram_a():
    fav = (STATIC / "favicon.svg").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    sprite = html[html.index('<symbol id="logo-mark"'):html.index("</symbol>")]
    for svg in (fav, sprite):
        assert svg.count('href="#altolite-wing"') == 2          # one wing definition used for both legs of the A
        assert 'transform="matrix(-1 0 0 1 32 0)"' in svg       # mirrored wing
        assert "#0F172A" in svg and "#0EA5E9" in svg and "#0284C7" in svg
        assert "<text" not in svg                                # a drawn mark, not a letter in a font
    assert "foreignObject" not in fav and len(fav) < 2000


def test_favicon_routes_serve_the_new_logo(client):
    for path in ("/favicon.ico", "/static/favicon.svg"):
        r = client.get(path)
        assert r.status_code == 200 and "svg" in r.headers["content-type"] and "#0EA5E9" in r.text
    assert client.get("/static/apple-touch-icon.png").headers["content-type"] == "image/png"


def test_narrow_screen_header_and_footer_cannot_overflow():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    assert re.search(r"\.brand \{[^}]*white-space: nowrap", css)
    assert re.search(r"\.footer-links \{[^}]*flex-wrap: wrap", css)


# ── country backdrops ────────────────────────────────────────────────────────
def test_every_supported_country_has_a_real_local_photo_and_a_vector_fallback(client):
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    for country in SUPPORTED_COUNTRIES:
        photo = STATIC / "countries" / f"{_slug(country)}.jpg"
        assert photo.is_file() and 40_000 < photo.stat().st_size < 400_000, country
        assert photo.read_bytes()[:3] == b"\xff\xd8\xff"                      # a genuine JPEG
        assert f"'{country}': '{_slug(country)}'" in js.replace('"', "'") or f"{country}: '{_slug(country)}'" in js
        r = client.get(f"/static/countries/{_slug(country)}.jpg")
        assert r.status_code == 200 and r.headers["content-type"] == "image/jpeg"
        svg = STATIC / "countries" / f"{_slug(country)}.svg"                    # offline fallback
        assert svg.is_file() and svg.stat().st_size < 12_000, country
        r = client.get(f"/static/countries/{_slug(country)}.svg")
        assert r.status_code == 200 and r.text.lstrip().startswith("<svg")
        assert "http" not in re.sub(r'xmlns="[^"]+"', "", r.text)   # self-contained: no external requests


def test_backdrop_uses_the_light_veil_and_loads_images_safely():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    band = css[css.index(".results-band::before"):css.index(".results-band.has-country::before")]
    assert "--country-image" in band and "mask-image" in band and "rgba(241, 245, 249, 0.88)" not in css
    veils = [float(x) for x in re.findall(r"rgba\(248, 250, 252, (0\.\d+)\)", band)]
    assert veils and all(0.40 <= v <= 0.86 for v in veils)             # light veil: the landscape stays visible
    assert "::after" in band and "scaleX(-1)" in band and "intersect" in band   # side strips: landmark beside the cards, centre stays clean
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "probe.onload" in js and "probe.onerror" in js and "setCountryBackdrop(null)" in js
    assert "['jpg', 'svg']" in js                                       # photo first, vector landscape as the fallback
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="results-band"' in html and html.index('id="results-band"') < html.index('id="results-section"')


# ── collapsible example requests ─────────────────────────────────────────────
def test_examples_are_hidden_behind_a_single_toggle_by_default():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="examples-toggle"' in html and 'aria-expanded="false"' in html and 'aria-controls="quick-prompts-wrap"' in html
    assert 'class="quick-prompts-wrap" id="quick-prompts-wrap"' in html          # no "open" class: collapsed on load
    i18n = (STATIC / "i18n.js").read_text(encoding="utf-8")
    assert "examples_toggle: 'Примеры запросов'" in i18n and "examples_toggle: 'Example requests'" in i18n
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert js.count("setExamples(false)") >= 1 and "function setExamples" in js
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    assert "grid-template-rows: 0fr" in css and "prefers-reduced-motion" in css
