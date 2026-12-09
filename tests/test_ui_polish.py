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
        "• Направление", "• Даты и длительность", "• Состав", "• Питание", "• Стоимость полного пакета", "• Главная рекомендация",
        "• Проверка паспортов",
    ]
    assert bullets[0] == "• Направление: Вьетнам (вылет из Астаны)"
    assert "(6 ночей)" in bullets[1] and bullets[2] == "• Состав: 2 взрослых"
    assert bullets[3].startswith("• Питание: базовое для каждого отеля")                       # no plan asked for: the hotel's base plan
    assert "(перелёт + отель + питание)" in bullets[4] and "₸" in bullets[5] and "зв., рейтинг" in bullets[5]
    # the passport rule is a statement inside the key facts, and the reply closes with the invitation to pick a hotel, never with a question
    assert bullets[6].startswith("• Проверка паспортов: Для вылета загранпаспорта должны действовать")
    assert not any(p.startswith("Для вылета загранпаспорта") for p in paragraphs)
    assert paragraphs[-1].startswith("Выберите подходящий отель ниже и нажмите «Оставить заявку»") and "?" not in paragraphs[-1]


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
    assert "Lanvek AI.<" not in html and "Lanvek AI.<br>" not in i18n


def test_hero_photo_extends_underneath_the_chat_heading():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    hero = css[css.index(".hero-section {"):css.index(".hero-section::after")]
    assert re.search(r"margin-bottom:\s*-\d{3}px", hero)                      # the hero box reaches into the chat section
    assert "url('/static/hero-resort.jpg')" in hero                           # static hero photo
    fade = css[css.index(".hero-section::after"):css.index(".hero-copy {")]
    assert int(re.search(r"height:\s*(\d+)px", fade).group(1)) >= 420          # long fade, dissolves inside the chat area
    assert fade.count("rgba(248, 250, 252") >= 6 and "#F8FAFC 100%" in fade   # eased multi-stop gradient to the page colour
    assert re.search(r"\.ai-section \{[^}]*position: relative[^}]*z-index: 1", css)  # heading stays above the photo


# ── logo ─────────────────────────────────────────────────────────────────────
def test_lanvek_vector_logo_in_header_footer_and_favicon():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert ">V<" not in html and html.count('<use href="#logo-mark"/>') == 2   # header + footer
    assert "<title>Lanvek AI |" in html and len(re.search(r"<title>(.*?)</title>", html).group(1)) <= 32
    assert "ltolite" not in re.sub(r"og:url\" content=\"[^\"]*\"", "", html)   # no leftover old brand (only the canonical URL is kept until the new domain is live)
    assert (STATIC / "apple-touch-icon.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert 'rel="apple-touch-icon"' in html
    fav = (STATIC / "favicon.svg").read_text(encoding="utf-8")
    sprite = html[html.index('<symbol id="logo-mark"'):html.index("</symbol>")]
    for svg in (fav, sprite):
        for colour in ("#4F46E5", "#2563EB", "#FF5E3A", "#FF9500"):    # bright indigo-to-blue L + coral-to-orange arrow, nothing else
            assert colour in svg
        assert svg.count("lanvek-l") >= 2 and svg.count("lanvek-a") >= 2 and "<circle" not in svg and "lanvek-dot" not in svg   # two shapes, no dot
        assert "<text" not in svg and "foreignObject" not in svg and "ltolite" not in svg
        assert 'translate(24 24)' in svg.replace("\n", "")  # artwork centred on the 48-unit tile


def test_lanvek_brand_files_are_consistent():
    brand = STATIC / "brand"
    for name in ("logo-mark-light.svg", "logo-mark-white.svg"):
        svg = (brand / name).read_text(encoding="utf-8")
        assert "<title>Lanvek AI</title>" in svg and 'viewBox="6 7.5 104 104"' in svg and "ltolite" not in svg
    assert 'fill="#FFFFFF"' in (brand / "logo-mark-white.svg").read_text(encoding="utf-8")
    from PIL import Image

    for n in ("light", "dark"):
        im = Image.open(brand / f"avatar-{n}.png")
        assert im.size == (1024, 1024)
    assert not (brand / "avatar-gradient.png").exists() and not (brand / "logo-showcase.png").exists()   # old-logo images are gone
    ico = (STATIC / "favicon.ico").read_bytes()
    assert ico[:4] == b"\x00\x00\x01\x00" and int.from_bytes(ico[4:6], "little") == 3               # 16 / 32 / 48 px


def test_standalone_svg_marks_exist_for_light_and_dark_backgrounds():
    light = (STATIC / "brand" / "logo-mark-light.svg").read_text(encoding="utf-8")
    white = (STATIC / "brand" / "logo-mark-white.svg").read_text(encoding="utf-8")
    assert "url(#lanvek-a)" in light and 'fill="#FFFFFF"' not in light               # full-colour mark for light grounds
    assert 'fill="#FFFFFF"' in white and "url(#" not in white                            # flat white mark for dark grounds
    for svg in (light, white):
        assert "<rect" not in svg and "<text" not in svg                                    # transparent, text-free mark


def test_favicon_routes_serve_the_new_logo(client):
    svg = client.get("/static/favicon.svg")
    assert svg.status_code == 200 and "svg" in svg.headers["content-type"] and "#FF5E3A" in svg.text and "Lanvek AI" in svg.text
    ico = client.get("/favicon.ico")
    assert ico.status_code == 200 and ico.headers["content-type"].startswith("image/x-icon") and ico.content[:4] == b"\x00\x00\x01\x00"
    assert client.get("/static/apple-touch-icon.png").headers["content-type"] == "image/png"
    assert 'href="/favicon.ico"' in (STATIC / "index.html").read_text(encoding="utf-8")


def test_social_avatar_pack_is_present_square_and_unrounded():
    from PIL import Image

    brand = STATIC / "brand"
    for name in ("avatar-light", "avatar-dark"):
        img = Image.open(brand / f"{name}.png").convert("RGB")
        assert img.size == (1024, 1024), name
    light, dark = (Image.open(brand / f"avatar-{n}.png").convert("RGB") for n in ("light", "dark"))
    assert sum(light.getpixel((8, 8))) > 700                                        # #F8FAFC-ish
    assert dark.getpixel((1000, 1000))[0] < 40 and dark.getpixel((1000, 1000))[2] < 90   # deep navy
    for img in (light, dark):                                                         # the mark is centred: coral/orange pixels around the middle
        px = [img.getpixel((x, y)) for x in range(350, 700, 25) for y in range(350, 700, 25)]
        assert any(r > 200 and b < 120 for r, g, b in px)
    assert (STATIC / "apple-touch-icon.png").stat().st_size > 1000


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


def test_backdrop_loads_images_safely_and_crossfades():
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "probe.onload" in js and "probe.onerror" in js and "setCountryBackdrop(null)" in js
    assert "['jpg', 'svg']" in js                                       # photo first, vector landscape as the fallback
    assert "showBackdrop(null)" in js                                   # «Новый маршрут» / failed image: the canvas fades out
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    assert "transition: opacity 0.45s ease" in css[css.index(".cb {"):css.index(".cb.on")]


def test_the_country_photo_is_a_fixed_full_width_canvas_behind_the_cards_and_the_hero_stays_static():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    # one layer pair INSIDE the results band, before the results section; nothing country-related in the hero
    band = html.index('id="results-band"')
    assert band < html.index('id="country-bg"') < html.index('id="results-section"')
    assert 'class="cb"' in html and html.count('class="cb"') == 2
    hero_html = html[html.index('<section class="hero-section">'):html.index('id="ai-chat-section"')]
    assert "country" not in hero_html and "cb" not in hero_html
    # FIXED to the viewport: 100vw x 100vh, never scrolls with the cards, below the content, hidden until the observer shows it
    box = css[css.index(".country-bg {"):css.index("}", css.index(".country-bg {"))]
    for needle in ("position: fixed", "inset: 0", "width: 100vw", "height: 100vh", "z-index: -1", "pointer-events: none", "opacity: 0",
                   "transition: opacity 0.45s ease"):
        assert needle in box, needle
    assert ".country-bg.in-view { opacity: 1; }" in css
    # the band clips the fixed canvas (it must not paint over the hero or the chat) and isolates the stacking context
    band_rule = css[css.index(".results-band {"):css.index("}", css.index(".results-band {"))]
    assert "isolation: isolate" in band_rule and "clip-path: inset(0)" in band_rule and "background: #f8fafc" in band_rule
    layer = css[css.index(".cb {"):css.index("}", css.index(".cb {"))]
    assert ("linear-gradient(to bottom, #F8FAFC 0%, rgba(248, 250, 252, 0.72) 22%, rgba(248, 250, 252, 0.62) 50%, "
            "rgba(248, 250, 252, 0.72) 78%, #F8FAFC 100%)") in layer
    assert "--cb-image" in layer
    # the band's own edges dissolve into the page colour as well
    edge = css[css.index(".results-band::after {"):css.index("}", css.index(".results-band::after {"))]
    assert "linear-gradient(to bottom, #F8FAFC 0%" in edge and "linear-gradient(to top, #F8FAFC 0%, #F8FAFC 22%" in edge
    assert "rgba(248, 250, 252, 0) 100%" in edge and "z-index: -1" in edge
    # the IntersectionObserver on #results-section drives the visibility; the hero is never touched
    assert "initBackdropVisibility();" in js
    vis = js[js.index("function initBackdropVisibility"):js.index("function renderEmpty")]
    assert "IntersectionObserver" in vis and ".observe($('results-section'))" in vis and "'in-view'" in vis
    assert "hero" not in vis.lower()
    func = js[js.index("function showBackdrop"):js.index("function setCountryBackdrop")]
    assert "#country-bg .cb" in func and "hero" not in func.lower() and "country-top" not in func
    # the old top backdrop and side strips are gone
    for gone in ("country-top", ".ct ", "country-side", ".cs-left", "--ct-image", "--country-image", "top-stage"):
        assert gone not in css and gone not in js and gone not in html


def test_claude_md_records_the_architecture_invariants():
    text = (STATIC.parent / "CLAUDE.md").read_text(encoding="utf-8")
    for needle in ("hero-resort.jpg", "position: fixed", "#F8FAFC", "only light", "Co-Authored-By", "srv-dc8jiguq1p3s738asg50",
                   "20 стран", "110 отелей", "64"):
        assert needle in text, needle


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


def test_public_passport_form_collects_text_only_and_has_a_city_field():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "static"
    html = (root / "index.html").read_text(encoding="utf-8")
    start = html.index('id="passport-modal"')
    modal = html[start: html.index("</form>", start)]
    assert 'type="file"' not in modal and "pp-files" not in modal and "pp-file-list" not in modal
    assert 'id="pp-city"' in modal and 'id="pp-address"' not in modal
    js = (root / "app.js").read_text(encoding="utf-8")
    assert "/documents?filename" not in js and "ppFiles" not in js                       # scans are taken in WhatsApp and added in /admin
    i18n = (root / "i18n.js").read_text(encoding="utf-8")
    assert "pp_city: 'Город'" in i18n and "pp_city: 'City'" in i18n and "Город, улица, дом" not in i18n
    css = (root / "styles.css").read_text(encoding="utf-8")
    assert ".booking-modal.passport-modal { width: 92vw; max-width: 680px; }" in css and "gap: 12px 16px" in css


def test_admin_keeps_scan_upload_and_zip_export_and_asks_for_a_city():
    from pathlib import Path

    js = (Path(__file__).resolve().parent.parent / "static" / "admin.js").read_text(encoding="utf-8")
    assert "Загрузить сканы паспортов" in js and "export-zip" in js and "data-upload" in js
    assert "Город заказчика" in js and "Адрес заказчика" not in js


# ── iOS Safari: no auto-zoom on field focus ──────────────────────────────────
STATIC = Path(__file__).resolve().parent.parent / "static"


@pytest.mark.parametrize("css", ["styles.css", "admin.css"])
def test_phone_fields_are_16px_so_ios_safari_does_not_zoom(css):
    text = (STATIC / css).read_text(encoding="utf-8")
    assert re.search(r"@media \(max-width: 768px\)\s*\{\s*input, textarea, select, \.chat-input \{ font-size: 16px !important; \}", text)
    assert re.search(r"@supports \(-webkit-touch-callout: none\)\s*\{\s*input, textarea, select, \.chat-input \{ font-size: 16px !important; \}", text)


def test_booking_comment_field_is_not_below_16px():
    text = (STATIC / "styles.css").read_text(encoding="utf-8")
    rule = re.search(r"\.booking-comment textarea \{[^}]*\}", text).group(0)
    assert "font-size: 16px" in rule


@pytest.mark.parametrize("page", ["index.html", "admin.html"])
def test_pages_load_the_zoom_reset_and_keep_pinch_zoom(page):
    html = (STATIC / page).read_text(encoding="utf-8")
    assert re.search(r'/static/ios-zoom\.js\?v=\d{8}-\d+', html)
    viewport = re.search(r'<meta name="viewport" content="([^"]*)"', html).group(1)
    assert "maximum-scale" not in viewport and "user-scalable" not in viewport     # manual zoom stays possible


def test_zoom_reset_only_touches_ios_and_restores_the_viewport_tag():
    js = (STATIC / "ios-zoom.js").read_text(encoding="utf-8")
    assert "iP(hone|ad|od)" in js and "visualViewport" in js
    assert "'focusout'" in js and "maximum-scale=1" in js
    assert "meta.setAttribute('content', original)" in js                          # the tag is put back right after
