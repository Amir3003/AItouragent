"""Public legal pages (/privacy, /terms in RU/KK/EN), robots.txt, sitemap.xml and Google Search Console verification."""

from __future__ import annotations

import re
from pathlib import Path
from xml.etree import ElementTree as ET

import pytest

import legal_content as lc
import site_pages

ROOT = Path(__file__).resolve().parent.parent
CSS = (ROOT / "static" / "styles.css").read_text(encoding="utf-8")
HTML = (ROOT / "static" / "index.html").read_text(encoding="utf-8")
JS = (ROOT / "static" / "app.js").read_text(encoding="utf-8")
EMOJI = re.compile("[\U0001F300-\U0001FAFF☀-➿⭐⬆⬇]")

KEY_PHRASES = {
    ("privacy", "ru"): ["персональных данных", "94-V", "privacy@lanvek-ai.com"],
    ("privacy", "kk"): ["деректер", "94-V", "privacy@lanvek-ai.com"],
    ("privacy", "en"): ["personal data", "94-V", "privacy@lanvek-ai.com"],
    ("terms", "ru"): ["395", "Гражданск", "не является публичной офертой"],
    ("terms", "kk"): ["395", "Азаматтық", "оферта"],
    ("terms", "en"): ["395", "Civil Code", "public offer"],
}


@pytest.mark.parametrize("kind", ["privacy", "terms"])
@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
def test_legal_pages_are_served_in_every_language(client, kind, lang):
    r = client.get(f"/{kind}?lang={lang}")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/html")
    html = r.text
    assert f'<html lang="{lang}">' in html
    for phrase in KEY_PHRASES[(kind, lang)]:
        assert phrase in html, phrase
    assert "https://lanvek-ai.com" in html and "{site}" not in html and "{email}" not in html
    assert not EMOJI.search(html)
    assert 'name="robots" content="index, follow"' in html
    # language switcher, back button, links to the sibling document and a canonical URL
    assert len(re.findall(r'class="lp-lang[ "]', html)) == 3 and 'data-home' in html and f'/{"terms" if kind == "privacy" else "privacy"}?lang={lang}' in html
    expected = f"https://lanvek-ai.com/{kind}" + ("" if lang == "ru" else f"?lang={lang}")
    assert f'<link rel="canonical" href="{expected}">' in html
    for code in ("ru", "kk", "en", "x-default"):
        assert f'hreflang="{code}"' in html
    assert "/static/legal.css?v=" in html and "/static/legal.js?v=" in html
    assert "<script>" not in html                                      # no inline script: the CSP stays strict


@pytest.mark.parametrize("kind", ["privacy", "terms"])
def test_legal_default_language_is_russian_and_unknown_lang_falls_back(client, kind):
    assert '<html lang="ru">' in client.get(f"/{kind}").text
    assert '<html lang="ru">' in client.get(f"/{kind}?lang=zz").text
    assert client.head(f"/{kind}").status_code == 200


def test_privacy_covers_what_the_law_requires():
    ru = " ".join(str(b) for _, blocks in lc.DOCS["privacy"]["ru"]["sections"] for b in blocks)
    for needle in ("ФИО", "телефон", "паспорт", "cookie", "TLS", "отзыв", "удален", "срок"):
        assert needle.lower() in ru.lower(), needle
    terms = " ".join(str(b) for _, blocks in lc.DOCS["terms"]["ru"]["sections"] for b in blocks)
    for needle in ("бета", "туроператор", "Wikimedia", "Unsplash", "интеллект", "карт"):
        assert needle.lower() in terms.lower(), needle


def test_every_language_has_the_same_structure():
    for kind in ("privacy", "terms"):
        counts = {lang: len(lc.DOCS[kind][lang]["sections"]) for lang in lc.LANGS}
        assert len(set(counts.values())) == 1, counts


def test_robots_txt(client):
    r = client.get("/robots.txt")
    assert r.status_code == 200 and r.headers["content-type"].startswith("text/plain")
    lines = r.text.splitlines()
    for line in ("User-agent: *", "Allow: /", "Allow: /privacy", "Allow: /terms", "Disallow: /admin", "Disallow: /api/",
                 "Sitemap: https://lanvek-ai.com/sitemap.xml"):
        assert line in lines, line
    assert client.head("/robots.txt").status_code == 200


def test_sitemap_is_valid_xml_with_all_public_pages(client):
    r = client.get("/sitemap.xml")
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/xml")
    ns = {"s": "http://www.sitemaps.org/schemas/sitemap/0.9"}
    root = ET.fromstring(r.content)
    urls = {u.find("s:loc", ns).text: u for u in root.findall("s:url", ns)}
    assert set(urls) == {"https://lanvek-ai.com/", "https://lanvek-ai.com/privacy", "https://lanvek-ai.com/terms"}
    for u in urls.values():
        assert re.fullmatch(r"\d{4}-\d{2}-\d{2}", u.find("s:lastmod", ns).text)
        assert u.find("s:changefreq", ns).text and 0 < float(u.find("s:priority", ns).text) <= 1
    assert urls["https://lanvek-ai.com/"].find("s:priority", ns).text == "1.0"


def test_base_url_setting_drives_canonical_robots_sitemap(client_factory):
    c = client_factory(base_url="https://staging.example.com/")
    assert "Sitemap: https://staging.example.com/sitemap.xml" in c.get("/robots.txt").text
    assert "<loc>https://staging.example.com/</loc>" in c.get("/sitemap.xml").text
    home = c.get("/").text
    assert '<link rel="canonical" href="https://staging.example.com/">' in home and "https://lanvek-ai.com" not in home
    assert 'href="https://staging.example.com/privacy?lang=en"' in c.get("/privacy?lang=en").text


def test_google_site_verification_meta(client_factory, client):
    assert "google-site-verification" not in client.get("/").text and "gsc-verification" not in client.get("/").text
    c = client_factory(google_site_verification='abc123_XYZ"><script>')
    html = c.get("/").text
    assert '<meta name="google-site-verification" content="abc123_XYZ&quot;&gt;&lt;script&gt;">' in html
    assert html.index("google-site-verification") < html.index("</head>")


def test_google_site_verification_is_read_from_the_environment(monkeypatch, client_factory):
    monkeypatch.setenv("GOOGLE_SITE_VERIFICATION", "token-from-env")
    c = client_factory()
    assert '<meta name="google-site-verification" content="token-from-env">' in c.get("/").text


def test_home_head_has_canonical_open_graph_and_json_ld(client):
    import json
    html = client.get("/").text
    head = html[html.index("<head>"):html.index("</head>")]
    assert '<link rel="canonical" href="https://lanvek-ai.com/">' in head
    assert 'property="og:url" content="https://lanvek-ai.com/"' in head and 'property="og:image"' in head
    assert 'name="description"' in head and 'property="og:title"' in head and "altolite" not in head.lower()
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', head, re.S)
    data = json.loads(m.group(1))
    assert {node["@type"] for node in data["@graph"]} == {"TravelAgency", "WebApplication"}
    assert client.head("/").status_code == 200
    assert "'unsafe-inline'" not in client.get("/").headers["content-security-policy"].split("script-src")[1].split(";")[0]


def test_footer_links_are_real_pages_that_keep_the_language():
    assert 'id="open-privacy-link"' in HTML and 'href="/privacy"' in HTML and 'href="/terms"' in HTML
    assert "legal-modal" not in HTML and "legal-modal" not in CSS
    assert "`/${a.dataset.legal}?lang=${state.lang}`" in JS


def test_system_scrollbar_is_hidden_but_scrolling_stays():
    assert "scrollbar-width: none" in CSS and "-ms-overflow-style: none" in CSS
    for sel in ("html::-webkit-scrollbar", "body::-webkit-scrollbar"):
        assert sel in CSS
    head = CSS[CSS.index("html, body { overflow-y: auto"):]
    head = head[:head.index("}")]
    assert "overflow-y: auto" in head and "overflow: hidden" not in head


def test_background_fades_into_the_page_colour_before_the_footer():
    edge = CSS[CSS.index(".results-band::after {"):CSS.index("}", CSS.index(".results-band::after {"))]
    assert "linear-gradient(to top, #F8FAFC 0%, #F8FAFC 22%" in edge          # opaque margin: no hard line at the band edge
    assert "bottom / 100% 380px no-repeat" in edge


def test_legal_assets_are_light_and_scrollbar_free():
    css = (ROOT / "static" / "legal.css").read_text(encoding="utf-8")
    assert "color-scheme: only light" in css and "scrollbar-width: none" in css and not EMOJI.search(css)
    assert "<select" not in site_pages.render_legal_page("privacy", "ru", "https://lanvek-ai.com")


def test_new_domain_and_mailboxes_everywhere():
    for path in ("config.py", "legal_content.py", "site_pages.py", "static/index.html"):
        text = (ROOT / path).read_text(encoding="utf-8")
        assert "lanvek.com" not in text.replace("lanvek-ai.com", ""), path
    assert "https://lanvek-ai.com" in (ROOT / "CLAUDE.md").read_text(encoding="utf-8")
    assert lc.PRIVACY_EMAIL == "privacy@lanvek-ai.com" and lc.SUPPORT_EMAIL == "support@lanvek-ai.com"
    from config import Settings
    assert Settings(_env_file=None).base_url == "https://lanvek-ai.com"


@pytest.mark.parametrize("lang", ["ru", "kk", "en"])
def test_terms_show_the_support_mailbox_and_privacy_shows_the_privacy_one(client, lang):
    terms = client.get(f"/terms?lang={lang}").text
    privacy = client.get(f"/privacy?lang={lang}").text
    assert "mailto:support@lanvek-ai.com" in terms and "mailto:privacy@lanvek-ai.com" in terms
    assert "mailto:privacy@lanvek-ai.com" in privacy and "support@lanvek-ai.com" not in privacy
    assert "{support}" not in terms and "lanvek.com" not in terms.replace("lanvek-ai.com", "")
