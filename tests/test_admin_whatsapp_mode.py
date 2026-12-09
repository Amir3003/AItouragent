"""/admin: WhatsApp opens in WhatsApp Web on a computer by default, in the app on request, and via api.whatsapp.com on phones."""
import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "static"
JS = (STATIC / "admin.js").read_text(encoding="utf-8")
HTML = (STATIC / "admin.html").read_text(encoding="utf-8")
CSS = (STATIC / "admin.css").read_text(encoding="utf-8")


def test_links_are_built_for_web_app_and_mobile():
    assert "https://web.whatsapp.com/send?phone=${m[1]}${tail}" in JS
    assert "https://api.whatsapp.com/send?phone=${m[1]}${tail}" in JS
    assert "lanvek_wa_mode" in JS
    assert "whatsapp://" not in JS                                           # never the protocol that wakes the desktop app
    assert re.search(r"Android\|iPhone\|iPad\|iPod", JS) and "maxTouchPoints" in JS      # iPadOS reports itself as a Mac
    assert re.search(r"waModeNow === 'app' \? serverUrl", JS)                # the app mode keeps the server's wa.me link


def test_both_whatsapp_buttons_use_the_mode_aware_link():
    assert JS.count("${waLink(") == 2
    assert "${waLink(l.whatsapp_url)}" in JS and "${waLink(l.contract_whatsapp_url)}" in JS
    assert 'href="${esc(l.whatsapp_url)}"' not in JS and 'href="${esc(l.contract_whatsapp_url)}"' not in JS
    assert "data-contract-wa" in JS                                          # the contract still downloads alongside


def test_toggle_is_a_light_svg_control_without_native_select():
    assert 'id="wa-mode"' in HTML and 'role="radiogroup"' in HTML
    assert "Браузер (Web)" in HTML and "Приложение" in HTML and 'data-wa-mode="web"' in HTML and 'data-wa-mode="app"' in HTML
    assert 'class="wa-opt active"' in HTML and 'aria-checked="true"' in HTML          # Web is the default
    assert "<select" not in HTML.lower() and "<select" not in JS.lower()
    assert ".wa-mode" in CSS and "flex: 1 1 100%" in CSS                      # its own row on 390px, no horizontal scroll
    assert not re.search(r"[\U0001F300-\U0001FAFF☀-➿]", HTML.split("<main")[0] + CSS)   # no system emoji


def test_admin_assets_were_cache_busted():
    versions = set(re.findall(r"/static/admin\.(?:css|js)\?v=([\w-]+)", HTML))
    assert versions == {"20261209-1"}
