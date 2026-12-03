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


def test_logo_is_the_original_reference_silhouette_smoothed_into_bezier_curves():
    import json

    fav = (STATIC / "favicon.svg").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    sprite = html[html.index('<symbol id="logo-mark"'):html.index("</symbol>")]
    trace = json.loads((ROOT / "tools" / "mark_path.json").read_text(encoding="utf-8"))
    assert (ROOT / "tools" / "reference" / "altolite-reference.png").read_bytes()[:8] == b"\x89PNG\r\n\x1a\n"
    assert (ROOT / "tools" / "vectorize_logo.py").exists() and trace["wing_scale"] == 1.0          # original wing, not redrawn / resized
    for part in ("wing", "body"):
        d = trace[part]
        assert d.count("Z") == d.count("M") >= 1 and d.count("C") > 80 and "L" not in d           # smooth cubic curves only, no pixel staircase
    assert trace["body"].count("M") >= 2                                                           # A + swoosh, right leg, head
    for svg in (fav, sprite):
        assert svg.count('href="#altolite-wing"') == 1 and svg.count('href="#altolite-a"') == 1
        assert f'd="{trace["wing"]}"' in svg and f'd="{trace["body"]}"' in svg and 'fill-rule="evenodd"' in svg
        assert "#0EA5E9" in svg and "#0284C7" in svg and "altolite-grad" in svg                    # brand-gradient tile
        assert "<text" not in svg and "altolite-mark" not in svg and "altolite-bird" not in svg and "stroke" not in svg
    assert "foreignObject" not in fav and 'viewBox="0 0 32 32"' not in html.split("</svg>")[0]


def test_whole_silhouette_is_centred_in_the_circle_with_10_to_12_percent_free_field():
    import json
    import numpy as np
    from PIL import Image

    m = json.loads((ROOT / "tools" / "mark_metrics.json").read_text(encoding="utf-8"))
    assert m["mark_center_px"] == [512, 512] and "circle enclosing" in m["centre_of"]
    assert 0.10 <= m["circle_free_share"] <= 0.12 and min(m["box_free_share"].values()) >= 0.10
    brand = STATIC / "brand"

    dark = np.array(Image.open(brand / "avatar-dark.png").convert("RGB")).astype(int)
    mask = dark.min(axis=2) > 235                                                              # the pure-white mark on #0F172A
    ys, xs = np.nonzero(mask)
    assert len(xs) > 30_000
    far = np.hypot(xs - 512, ys - 512)
    assert 512 * 0.87 <= far.max() <= 512 * 0.91                                               # farthest point: ~11% from the circle edge
    angles = np.degrees(np.arctan2(ys - 512, xs - 512))
    near = far > far.max() - 6                                                                 # the extreme points touch the circle from several sides
    assert (np.ptp(angles[near]) > 60) or near.sum() > 10
    assert abs((xs.min() + xs.max()) / 2 - 512) < 45 and abs((ys.min() + ys.max()) / 2 - 512) < 45   # balanced, not shifted to one side
    assert abs(xs.min() / 1024 - m["box_free_share"]["left"]) < 0.01 and abs(1 - (xs.max() + 1) / 1024 - m["box_free_share"]["right"]) < 0.01
    assert (dark[mask].max(axis=1) - dark[mask].min(axis=1)).max() < 20                       # flat neutral white, no second colour
    assert dark[8, 8].sum() < 150 and dark[1015, 1015].sum() < 150                            # deep navy ground
    light = np.array(Image.open(brand / "avatar-light.png").convert("RGB")).astype(int)
    navy = np.abs(light - np.array([15, 23, 42])).sum(axis=2) < 12
    assert abs(int(navy.sum()) - int(mask.sum())) / mask.sum() < 0.03                          # same mark in navy #0F172A
    grad = np.array(Image.open(brand / "avatar-gradient.png").convert("RGB")).astype(int)
    white = grad.min(axis=2) > 245
    assert abs(int(white.sum()) - int(mask.sum())) / mask.sum() < 0.03                         # same mark in white on the gradient


def test_standalone_svg_marks_exist_for_light_and_dark_backgrounds():
    light = (STATIC / "brand" / "logo-mark-light.svg").read_text(encoding="utf-8")
    white = (STATIC / "brand" / "logo-mark-white.svg").read_text(encoding="utf-8")
    assert 'color="#0F172A"' in light and 'color="#FFFFFF"' not in light
    assert 'color="#FFFFFF"' in white and 'color="#0F172A"' not in white
    for svg in (light, white):
        assert "<rect" not in svg and "<text" not in svg                                    # transparent, text-free mark


def test_favicon_routes_serve_the_new_logo(client):
    svg = client.get("/static/favicon.svg")
    assert svg.status_code == 200 and "svg" in svg.headers["content-type"] and "#0EA5E9" in svg.text
    ico = client.get("/favicon.ico")
    assert ico.status_code == 200 and ico.headers["content-type"].startswith("image/x-icon") and ico.content[:4] == b"\x00\x00\x01\x00"
    assert client.get("/static/apple-touch-icon.png").headers["content-type"] == "image/png"
    assert 'href="/favicon.ico"' in (STATIC / "index.html").read_text(encoding="utf-8")


def test_social_avatar_pack_is_present_square_and_unrounded():
    from PIL import Image

    brand = STATIC / "brand"
    for name in ("avatar-light", "avatar-dark", "avatar-gradient"):
        img = Image.open(brand / f"{name}.png").convert("RGB")
        assert img.size == (1024, 1024), name
        corners = [img.getpixel(p) for p in ((0, 0), (1023, 0), (0, 1023), (1023, 1023))]   # opaque to the corners: not rounded
        assert all(c != (255, 255, 255) or name == "avatar-light" for c in corners)
    light, dark, grad = (Image.open(brand / f"avatar-{n}.png").convert("RGB") for n in ("light", "dark", "gradient"))
    assert sum(light.getpixel((8, 8))) > 700                                        # #F8FAFC-ish
    assert dark.getpixel((1000, 1000))[0] < 40 and dark.getpixel((1000, 1000))[2] < 70   # deep navy
    assert grad.getpixel((8, 8))[2] > 200 and grad.getpixel((8, 8))[0] < 40         # sky-blue gradient start
    show = Image.open(brand / "logo-showcase.png")
    assert show.size[0] >= 1200 and show.size[1] >= 600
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


def test_backdrop_uses_the_light_veil_and_loads_images_safely():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    assert "rgba(241, 245, 249, 0.88)" not in css
    mobile = css[css.index(".results-band::before"):css.index(".results-band.has-country::before")]
    assert "--country-image" in mobile and "mask-image" in mobile
    veils = [float(x) for x in re.findall(r"rgba\(248, 250, 252, (0\.\d+)\)", mobile)]
    assert veils and all(0.72 <= v <= 0.86 for v in veils)             # light veil: the landscape stays visible
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert "probe.onload" in js and "probe.onerror" in js and "setCountryBackdrop(null)" in js
    assert "['jpg', 'svg']" in js                                       # photo first, vector landscape as the fallback
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert 'id="results-band"' in html and html.index('id="results-band"') < html.index('id="results-section"')


def test_desktop_side_landscapes_are_fixed_and_fade_with_the_results_section():
    css = (STATIC / "styles.css").read_text(encoding="utf-8")
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert 'id="country-side"' in html and 'class="cs cs-left"' in html and 'class="cs cs-right"' in html
    desktop = css[css.index("@media (min-width: 1024px)"):css.index("@media (prefers-reduced-motion: reduce) { .results-band::before")]
    side = re.search(r"\.country-side \{[^}]*position: fixed[^}]*\}", desktop)
    assert side and all(token in side.group(0) for token in ("top: 0", "bottom: 0", "z-index: 0", "pointer-events: none", "opacity: 0", "0.4s"))
    assert ".country-side.has-country.in-view { opacity: 1; }" in desktop       # hidden over the hero/chat, shown over the cards
    assert "scaleX(-1)" in desktop and "mask-composite: intersect" in desktop and "transparent 96%" in desktop   # mirrored, dissolves to the centre/bottom
    assert re.search(r"main, \.site-footer \{ position: relative; z-index: 1; \}", desktop)   # content paints above the fixed layer
    assert ".results-band::before { display: none; }" in desktop                 # no scrolling duplicate on desktop
    assert ".country-side { display: none; }" in css                             # phones: top banner only, no fixed layer
    assert "IntersectionObserver" in js and "'in-view'" in js and "results-section" in js
    assert "overflow-x: clip" not in css or "results-band" not in css[css.index("overflow-x: clip") - 60:css.index("overflow-x: clip")]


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
