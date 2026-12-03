"""iOS Safari scrolling rules and the "your selection is below" hint (static checks; the browser run is in Playwright)."""

import re
from pathlib import Path

STATIC = Path(__file__).resolve().parent.parent / "static"
JS = (STATIC / "app.js").read_text(encoding="utf-8")
CSS = (STATIC / "styles.css").read_text(encoding="utf-8")
I18N = (STATIC / "i18n.js").read_text(encoding="utf-8")


def test_no_scroll_hooks_on_input_focus_or_viewport_changes():
    for banned in ("visualViewport", "window.scrollTo", "scrollTo(", "scrollBy(", "'resize'", '"resize"'):
        assert banned not in JS, banned
    assert not re.search(r"inputEl\.addEventListener\(\s*['\"](input|focus|blur|keydown)['\"]", JS)
    assert not re.search(r"addEventListener\(\s*['\"]focus", JS)


def test_chat_follows_new_messages_only_at_the_bottom_or_after_sending():
    assert "stickToBottom" in JS and "BOTTOM_SLACK_PX" in JS
    assert "scrollChatToEnd(role === 'user')" in JS                          # forced only for the user's own message
    assert "messagesEl.scrollTop = messagesEl.scrollHeight" in JS and JS.count("messagesEl.scrollTop = messagesEl.scrollHeight") == 1


def test_focus_is_never_pulled_back_on_touch_screens():
    block = JS[JS.index("async function sendMessage"):JS.index("$('search-form')")]
    assert "inputEl.focus" in block and "canHover" in block                  # only for a mouse / fine pointer
    assert "canHover" in JS[JS.index("heroCta"):JS.index("// ── results")]


def test_results_hint_and_jump_button_exist_in_every_language():
    for key in ("results_hint", "view_results"):
        assert len(re.findall(rf"\n\s+{key}: '", I18N)) == 3, key
    assert "прокрутите вниз, чтобы выбрать отель и оставить заявку" in I18N and "Смотреть подборку" in I18N
    assert "addResultsHint();" in JS and "data-action=\"view-results\"" in JS
    assert "scrollIntoView({ behavior: reducedMotion.matches ? 'auto' : 'smooth', block: 'start' })" in JS
    assert ".jump-results" in CSS and re.search(r"\.jump-results \{[^}]*min-height: 44px", CSS)
    assert not re.search("[\U0001F000-\U0001FAFF←-⇿]", I18N[I18N.index("results_hint"):I18N.index("results_hint") + 200])   # SVG arrow, no glyph/emoji


def test_first_reveal_respects_manual_scrolling_typing_and_the_keyboard():
    block = JS[JS.index("function maybeRevealResultsOnce"):JS.index("async function sendMessage") if "function maybeRevealResultsOnce" in JS else None]
    for guard in ("revealedOnce", "narrowScreen.matches", "touch.active", "inputEl.value", "pageYAtSend"):
        assert guard in block, guard


def test_ios_friendly_css():
    assert not re.search(r"^html \{ scroll-behavior: smooth; \}", CSS, re.M)               # smooth only for a real mouse
    assert "(hover: hover) and (pointer: fine)" in CSS
    mobile = CSS[CSS.index("@media (max-width: 640px)"):]
    assert "min(60dvh, 520px)" in mobile
