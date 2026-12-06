"""Server-rendered public pages: /privacy, /terms, robots.txt, sitemap.xml and the home page `<head>` (canonical URL,
Google Search Console verification). The documents themselves live in `legal_content.py`."""

from __future__ import annotations

from datetime import date, datetime, timezone
from html import escape
from pathlib import Path
from typing import Optional
from urllib.parse import quote

import legal_content as lc

ASSET_VERSION = "20261207-1"          # cache-busting query of /static/legal.css and /static/legal.js
CANONICAL_HOST = "https://lanvek-ai.com"  # the literal in static/index.html that BASE_URL replaces
GSC_MARKER = "<!-- gsc-verification -->"
ROBOTS_DISALLOW = ("/admin", "/api/")


def normalize_lang(value: Optional[str]) -> Optional[str]:
    lang = (value or "").strip().lower()
    return lang if lang in lc.LANGS else None


def page_url(base: str, kind: str, lang: str) -> str:
    """Canonical URL of a document: the default language has the clean path, the others carry ?lang=."""
    return f"{base}/{kind}" if lang == lc.DEFAULT_LANG else f"{base}/{kind}?lang={lang}"


# ── home page ────────────────────────────────────────────────────────────────
def render_index(html: str, base_url: str, verification: str = "") -> str:
    if base_url != CANONICAL_HOST:
        html = html.replace(CANONICAL_HOST, base_url)
    tag = f'<meta name="google-site-verification" content="{escape(verification.strip(), quote=True)}">' if verification.strip() else ""
    return html.replace(GSC_MARKER, tag)


# ── legal pages ──────────────────────────────────────────────────────────────
def _fill(text: str, base: str) -> str:
    return escape(text.replace("{site}", base).replace("{email}", lc.PRIVACY_EMAIL).replace("{support}", lc.SUPPORT_EMAIL))


def _blocks(blocks: list, base: str) -> str:
    out = []
    for block in blocks:
        if isinstance(block, tuple):
            out.append("<ul>" + "".join(f"<li>{_fill(item, base)}</li>" for item in block[1]) + "</ul>")
        else:
            out.append(f"<p>{_fill(block, base)}</p>")
    return "\n".join(out)


def render_legal_page(kind: str, lang: str, base_url: str) -> str:
    doc = lc.DOCS[kind][lang]
    ui = lc.UI[lang]
    other_kind = "terms" if kind == "privacy" else "privacy"
    title = f"{doc['title']} | Lanvek AI"
    canonical = page_url(base_url, kind, lang)
    alternates = "\n".join(
        f'  <link rel="alternate" hreflang="{code}" href="{escape(page_url(base_url, kind, code))}">' for code in lc.LANGS
    ) + f'\n  <link rel="alternate" hreflang="x-default" href="{escape(page_url(base_url, kind, lc.DEFAULT_LANG))}">'
    current = ' aria-current="true"'
    lang_links = "".join(
        f'<a class="lp-lang{" active" if code == lang else ""}" href="/{kind}?lang={code}" hreflang="{code}" lang="{code}" data-lang="{code}"'
        f'{current if code == lang else ""}>{code.upper()}</a>'
        for code in lc.LANGS
    )
    mail = lambda addr: f'<a href="mailto:{addr}">{addr}</a>'  # noqa: E731
    contact_links = mail(lc.PRIVACY_EMAIL) if kind == "privacy" else f"{mail(lc.SUPPORT_EMAIL)} · {mail(lc.PRIVACY_EMAIL)}"
    sections = "\n".join(
        f'<section class="lp-section" id="s{i}"><h2>{escape(heading)}</h2>\n{_blocks(blocks, base_url)}\n</section>'
        for i, (heading, blocks) in enumerate(doc["sections"], start=1)
    )
    og_locale = {"ru": "ru_RU", "kk": "kk_KZ", "en": "en_US"}[lang]
    arrow = ('<svg viewBox="0 0 24 24" width="18" height="18" fill="none" stroke="currentColor" stroke-width="2.2" stroke-linecap="round" '
             'stroke-linejoin="round" aria-hidden="true"><path d="M15 5l-7 7 7 7"/></svg>')
    return f"""<!doctype html>
<html lang="{lang}">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <meta name="color-scheme" content="only light">
  <title>{escape(title)}</title>
  <meta name="description" content="{escape(doc['description'], quote=True)}">
  <meta name="robots" content="index, follow">
  <link rel="canonical" href="{escape(canonical)}">
{alternates}
  <meta property="og:type" content="article">
  <meta property="og:site_name" content="Lanvek AI">
  <meta property="og:title" content="{escape(title, quote=True)}">
  <meta property="og:description" content="{escape(doc['description'], quote=True)}">
  <meta property="og:url" content="{escape(canonical)}">
  <meta property="og:locale" content="{og_locale}">
  <link rel="icon" type="image/svg+xml" href="/static/favicon.svg">
  <link rel="icon" type="image/x-icon" sizes="16x16 32x32 48x48" href="/favicon.ico">
  <link rel="apple-touch-icon" href="/static/apple-touch-icon.png">
  <link rel="preconnect" href="https://fonts.googleapis.com">
  <link rel="preconnect" href="https://fonts.gstatic.com" crossorigin>
  <link href="https://fonts.googleapis.com/css2?family=DM+Sans:wght@400;500;600;700&family=Space+Grotesk:wght@500;600;700;800&display=swap" rel="stylesheet">
  <link rel="stylesheet" href="/static/legal.css?v={ASSET_VERSION}">
  <script src="/static/legal.js?v={ASSET_VERSION}" defer></script>
</head>
<body>
  <header class="lp-header">
    <a class="lp-brand" href="/" data-home><img src="/static/favicon.svg" alt="" width="40" height="40"><span>Lanvek <b>AI</b></span></a>
    <nav class="lp-langs" aria-label="{escape(ui['lang_label'], quote=True)}">{lang_links}</nav>
  </header>
  <main class="lp-main">
    <a class="lp-back" href="/" data-home>{arrow}<span>{escape(ui['home'])}</span></a>
    <article class="lp-doc">
      <p class="lp-eyebrow">Lanvek AI · {escape(base_url.split('://', 1)[-1])}</p>
      <h1>{escape(doc['title'])}</h1>
      <p class="lp-updated">{escape(ui['updated'])} {escape(lc.format_date(lc.UPDATED, lang))}</p>
      <p class="lp-lead">{_fill(doc['lead'], base_url)}</p>
{sections}
      <p class="lp-contact">{escape(ui['contact'])}: {contact_links}</p>
    </article>
    <nav class="lp-other" aria-label="{escape(ui['doc_nav'], quote=True)}">
      <a href="/{other_kind}?lang={lang}" data-legal="{other_kind}">{escape(ui['other'][kind])}</a>
    </nav>
  </main>
  <footer class="lp-footer">
    <span>{escape(ui['rights'])}</span>
    <span class="lp-footer-links"><a href="/privacy?lang={lang}" data-legal="privacy">{escape(ui['privacy'])}</a><span aria-hidden="true">·</span><a href="/terms?lang={lang}" data-legal="terms">{escape(ui['terms'])}</a></span>
  </footer>
</body>
</html>
"""


# ── robots.txt / sitemap.xml ─────────────────────────────────────────────────
def robots_txt(base_url: str) -> str:
    lines = ["User-agent: *", "Allow: /", "Allow: /privacy", "Allow: /terms"]
    lines += [f"Disallow: {path}" for path in ROBOTS_DISALLOW]
    lines += ["", f"Sitemap: {base_url}/sitemap.xml", ""]
    return "\n".join(lines)


def _iso(day: date) -> str:
    return day.isoformat()


def sitemap_xml(base_url: str, home_lastmod: Optional[date] = None) -> str:
    home_lastmod = home_lastmod or datetime.now(timezone.utc).date()
    entries = [("/", home_lastmod, "weekly", "1.0", None), ("/privacy", lc.UPDATED, "yearly", "0.3", "privacy"), ("/terms", lc.UPDATED, "yearly", "0.3", "terms")]
    out = ['<?xml version="1.0" encoding="UTF-8"?>',
           '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9" xmlns:xhtml="http://www.w3.org/1999/xhtml">']
    for path, lastmod, freq, prio, kind in entries:
        out.append("  <url>")
        out.append(f"    <loc>{escape(base_url + path if path != '/' else base_url + '/')}</loc>")
        if kind:
            for code in lc.LANGS:
                out.append(f'    <xhtml:link rel="alternate" hreflang="{code}" href="{escape(page_url(base_url, kind, code))}"/>')
            out.append(f'    <xhtml:link rel="alternate" hreflang="x-default" href="{escape(page_url(base_url, kind, lc.DEFAULT_LANG))}"/>')
        out.append(f"    <lastmod>{_iso(lastmod)}</lastmod>")
        out.append(f"    <changefreq>{freq}</changefreq>")
        out.append(f"    <priority>{prio}</priority>")
        out.append("  </url>")
    out.append("</urlset>")
    return "\n".join(out) + "\n"


def file_date(path: Path) -> date:
    return datetime.fromtimestamp(path.stat().st_mtime, tz=timezone.utc).date()
