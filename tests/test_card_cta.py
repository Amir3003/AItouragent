"""Simplified hotel cards, direct booking CTA and iOS-Safari-safe modals (static-content checks)."""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "static"
JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")
I18N = (STATIC / "i18n.js").read_text(encoding="utf-8")


def _card() -> str:
    return JS[JS.index("function cardHtml"):JS.index("function renderResults")]


def test_card_keeps_only_the_essentials():
    card = _card()
    for gone in ("geo-badge", "hotel-geo-badges", "beach_dist", "center_dist", "guest-badge", "price-breakdown", "flight_indicative", "hfc-meta"):
        assert gone not in card, gone
    for kept in ("hotel-badge", "rating-badge", "hotel-flight-line", "flexPills(h, 'card')", "mealButtons(h)", "price-box", "price_total_for"):
        assert kept in card, kept


def test_card_has_primary_booking_and_secondary_details_buttons():
    card = _card()
    book = card.index('data-action="book"')
    explore = card.index('data-action="explore"')
    assert book < explore and "card_book_cta" in card and "explore_suites" in card
    assert 'class="primary-cta card-book"' in card and 'class="secondary-cta card-details"' in card
    # the results click handler opens the booking form straight from the card
    handler = JS[JS.index("resultsEl.addEventListener('click'"):JS.index("// ── hotel modal")]
    assert "=== 'book') openBooking(h)" in handler


def test_distances_and_long_captions_live_in_the_details_modal():
    modal = JS[JS.index("function renderHotelModal"):JS.index("function openHotelModal")]
    assert "beach_dist" in modal and "beach_front" in modal and "location_text" in modal and "modal_flight_title" in modal


def test_cta_and_total_label_translated_in_all_languages():
    assert "card_book_cta: 'Оставить заявку'" in I18N and "card_book_cta: 'Request booking'" in I18N and "card_book_cta: 'Өтінім қалдыру'" in I18N
    assert "price_total_for: (g) => `Итого за пакет (${g})`" in I18N and "guests_adults_short: (n) => `${n} взр.`" in I18N


def test_no_system_emoji_or_native_select_in_card_and_modal_code():
    block = JS[JS.index("function guestsShort"):JS.index("function openHotelModal")]
    assert not re.search("[\U0001F000-\U0001FAFF☀-➿⬀-⯿]", block)
    assert "<select" not in block


def test_modals_use_dynamic_viewport_and_touch_scrolling():
    overlay = re.search(r"\.overlay \{[^}]*\}", CSS).group(0)
    assert "100dvh" in overlay and "env(safe-area-inset-bottom)" in overlay
    for selector in (".detail-drawer {", ".booking-modal, .legal-modal-card {"):
        i = CSS.index(selector)
        rule = CSS[i:CSS.index("}", i)]
        assert "100dvh" in rule and "overflow-y: auto" in rule
        assert "-webkit-overflow-scrolling: touch" in rule and "overscroll-behavior: contain" in rule
    mobile = CSS[CSS.index("@media (max-width: 640px)"):CSS.index("/* Vector icons")]
    assert "100dvh" in mobile and "env(safe-area-inset-bottom)" in mobile
    assert re.search(r"#booking-submit \{[^}]*position: sticky", mobile)


def test_booking_inputs_use_16px_to_prevent_ios_zoom():
    m = re.search(r"\.booking-modal input[^{]*\{([^}]*)\}", CSS)
    assert m and "font-size: 16px" in m.group(1)
    assert "font-size: 1rem" in re.search(r"\.chat-form input \{[^}]*\}", CSS).group(0)


def test_assets_were_cache_busted():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    assert "styles.css?v=20261205-12" in html and "app.js?v=20261205-12" in html


def test_header_has_a_subtle_beta_badge_next_to_the_brand():
    from pathlib import Path

    root = Path(__file__).resolve().parent.parent / "static"
    html = (root / "index.html").read_text(encoding="utf-8")
    css = (root / "styles.css").read_text(encoding="utf-8")
    header = html.split('<header class="site-header">')[1].split("</header>")[0]
    assert header.index("<span>Lanvek <b>AI</b></span>") < header.index('class="beta-badge"') < header.index("header-badges")
    assert ">BETA<" in header and ".beta-badge" in css
