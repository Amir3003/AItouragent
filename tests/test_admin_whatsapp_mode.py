"""/admin: no WhatsApp tabs. A card has two one-click copy buttons (phone, quote in a column), the quote carries no emoji."""
import re
from pathlib import Path

import pytest

import admin
from tests.test_admin import PASSWORD, make_lead

STATIC = Path(__file__).resolve().parent.parent / "static"
JS = (STATIC / "admin.js").read_text(encoding="utf-8")
HTML = (STATIC / "admin.html").read_text(encoding="utf-8")
CSS = (STATIC / "admin.css").read_text(encoding="utf-8")
APP_JS = (STATIC / "app.js").read_text(encoding="utf-8")
STYLES = (STATIC / "styles.css").read_text(encoding="utf-8")
INDEX = (STATIC / "index.html").read_text(encoding="utf-8")
EMOJI = re.compile("[\U0001F000-\U0001FAFF☀-➿⬀-⯿️]")

LEAD = dict(id=1, client_name="Aliya Nurova", hotel_id="htl-011", hotel_name="Atlantis The Royal Dubai", destination="UAE, Dubai",
            departure_city="Astana", check_in="2027-01-18", check_out="2027-01-25", nights=7, adults=2, children=1, children_ages=[5],
            meal_plan="BB", room_name="Superior City View", total_price_kzt=2808900,
            flight_info="Flydubai FZ-889 NQZ->DXB 2027-01-18 10:10; return 2027-01-25 15:20 [cached search fare, to be confirmed by a manager]")


# ── the CRM page ─────────────────────────────────────────────────────────────
def test_whatsapp_tabs_and_mode_toggle_are_gone():
    assert "wa-mode" not in HTML + CSS + JS and "lanvek_wa_mode" not in JS and "waLink" not in JS
    assert "web.whatsapp.com" not in JS and "api.whatsapp.com" not in JS and "Открыть в WhatsApp" not in JS
    assert "wa.me" not in JS and "whatsapp_url" not in JS
    assert not re.search(r'<a [^>]*target="_blank"[^>]*>[^<]*<svg[^>]*><use href="#i-wa"', JS)         # no link that opens a WhatsApp tab


def test_card_has_two_copy_buttons_with_svg_icons():
    assert "Копировать номер" in JS and "Копировать текст заявки" in JS
    assert "data-copy-phone" in JS and "data-copy-quote" in JS
    assert "navigator.clipboard.writeText" in JS and "Скопировано" in JS and "1500" in JS
    assert "lead.phone" in JS and "lead.quote_text" in JS
    assert "<select" not in HTML.lower() and "<select" not in JS.lower()
    assert not EMOJI.search(JS) and not EMOJI.search(HTML) and not EMOJI.search(CSS)


def test_admin_assets_were_cache_busted():
    versions = set(re.findall(r"/static/(?:admin\.css|admin\.js|phone\.js|ios-zoom\.js)\?v=([\w-]+)", HTML))
    assert versions == {"20261209-2"}                                    # the CRM assets did not change in this round
    assert "styles.css?v=20261210-1" in INDEX and "app.js?v=20261210-1" in INDEX


# ── the quote text ───────────────────────────────────────────────────────────
def test_quote_text_is_a_labelled_column_without_emoji():
    text = admin.quote_text(LEAD)
    assert text.splitlines() == [
        "Здравствуйте, Aliya Nurova! Подборка по вашей заявке в Lanvek AI:",
        "",
        "Отель: Atlantis The Royal Dubai, 5 звёзд",
        "Маршрут: Астана — ОАЭ, Дубай",
        "Вылет туда: 18.01.2027, 10:10, Flydubai FZ-889, NQZ → DXB",
        "Обратно: 25.01.2027, 15:20, Flydubai FZ-889, DXB → NQZ",
        "Даты и длительность: 18.01.2027 — 25.01.2027 (7 ночей)",
        "Номер и состав: Superior City View, 2 взрослых, 1 ребёнок (возраст детей: 5)",
        "Питание: Завтраки",
        "Стоимость пакета: 2 808 900 ₸ (ориентировочный расчёт, уточняем наличие у туроператора)",
        "",
        "Подскажите, актуальны ли для вас эти даты и нужно ли проверить наличие мест и сроки загранпаспортов?",
    ]
    assert not EMOJI.search(text) and "[" not in text            # the internal "[cached search fare…]" note never reaches the guest


@pytest.mark.parametrize("over", [{"flight_info": ""}, {"flight_info": "Some airline 2027-02-01"}, {"room_name": ""}, {"hotel_id": "none"},
                                  {"children": 0, "children_ages": []}, {"total_price_kzt": 0}, {"nights": 0}, {"departure_city": ""}])
def test_old_leads_skip_empty_facts_without_undefined_or_empty_brackets(over):
    text = admin.quote_text({**LEAD, **over})
    assert "undefined" not in text and "None" not in text and "()" not in text and "[]" not in text and ", ," not in text
    assert not re.search(r"^\S[^:\n]*:\s*$", "\n".join(text.splitlines()[1:]), re.M)          # no label without a value
    assert text.startswith("Здравствуйте, Aliya Nurova!") and text.rstrip().endswith("сроки загранпаспортов?")


def test_flight_lines_drop_missing_times():
    assert admin.flight_lines({"flight_info": "Air Astana KC-121 ALA->IST 2027-03-02"}) == ["Вылет туда: 02.03.2027, Air Astana KC-121, ALA → IST"]
    assert admin.flight_lines({"flight_info": ""}) == []


def test_api_gives_the_quote_and_contract_texts(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
    make_lead(c)
    lead = c.get("/api/admin/leads").json()["leads"][0]
    assert lead["quote_text"].startswith("Здравствуйте, Aliya Nurova! Подборка по вашей заявке в Lanvek AI:\n\nОтель: ")
    assert "\nВылет туда: " in lead["quote_text"] and "Стоимость пакета: " in lead["quote_text"] and not EMOJI.search(lead["quote_text"])
    assert lead["phone"] == "+7 701 999 88 77" and "Направляем договор" in lead["contract_text"]


# ── the assistant's key-facts card in the chat ───────────────────────────────
def test_chat_renders_key_facts_as_an_icon_card():
    for icon in ("rs-route", "rs-calendar", "rs-users", "rs-meal", "rs-price", "rs-star", "rs-shield"):
        assert f'id="{icon}"' in INDEX and f"'{icon}'" in APP_JS
    assert "reply-facts" in APP_JS and "createElementNS" in APP_JS and "textContent" in APP_JS
    assert "innerHTML" not in APP_JS.split("function renderReply")[1].split("function addMessage")[0]       # server text never becomes markup
    for token in ("#f8fafc", "#e2e8f0", "border-radius: 12px", "#0284c7", "#475569", "#0f172a", "font-weight: 600", "width: 15px"):
        assert token in STYLES.split(".reply-list.reply-facts")[1][:1600]
    assert not EMOJI.search(APP_JS) and not EMOJI.search(INDEX)


@pytest.mark.parametrize("lang,labels", [
    ("ru", ["Направление", "Даты и длительность", "Состав", "Питание", "Стоимость полного пакета", "Главная рекомендация", "Проверка паспортов"]),
    ("en", ["Destination", "Dates and length", "Party", "Meals", "Full package price", "Top pick", "Passport check"]),
    ("kk", ["Бағыт", "Күндері мен ұзақтығы", "Құрамы", "Тамақтану", "Толық пакет құны", "Басты ұсыныс", "Төлқұжатты тексеру"]),
])
def test_reply_block_has_all_seven_rows_in_every_language(client, lang, labels):
    from tests.conftest import future, search_message
    reply = client.post("/api/agent/chat", json={"message": search_message(future().isoformat(), country="Vietnam", nights=6, budget="2 million tenge"),
                                                 "lang": lang}).json()["reply"]
    block = next(p for p in reply.split("\n\n") if p.startswith("• "))
    assert [line[2:].split(":")[0] for line in block.split("\n")] == labels
    assert not EMOJI.search(reply)
