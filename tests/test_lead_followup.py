"""Chat clarifications flow into the booking form; the passport entry survives duplicates and reloads."""

from datetime import date

from agents import advisor
from schemas import TravelContext
from tests.conftest import future, search_message
from tests.test_leads import lead


def _chat(client, text, lang="ru"):
    r = client.post("/api/agent/chat", json={"message": text, "lang": lang})
    assert r.status_code == 200
    return r.json()


# ── chat clarifications -> lead comment ──────────────────────────────────────
def test_context_clarifications_become_one_russian_line_for_the_manager():
    ctx = TravelContext(
        wishes=["warm", "calm"], meal_plan="AI", accommodation="two_rooms", rooms=[{"adults": 3, "children": 1}, {"adults": 2}],
        children=1, children_ages=[8], departure_city="Astana", departure_alt_cities=["Almaty"], budget_kzt=1_300_000,
        has_valid_passports=False, passport_notes="ребёнку оформляем", excluded_countries=["Thailand"],
        preferences=["beachfront"], latest_check_in=date(2027, 4, 12),
    )
    text = advisor.lead_comment(ctx)
    assert text.startswith("Из чата: ") and text.endswith(".")
    for part in ("тёплое море", "спокойное море без ветра", "питание: всё включено", "размещение: два номера",
                 "3 взр. + 1 дет.; 2 взр.", "возраст детей: 8", "вылет из Астаны; рассмотреть также: Алматы",
                 "бюджет: до", "загранпаспорта: нужна подготовка (ребёнку оформляем)", "не рассматривать: Таиланд",
                 "отель: первая линия", "заезд не позднее 12.04.2027"):
        assert part in text, part
    assert len(text) <= 500


_FULL_CTX = dict(
    wishes=["warm", "calm", "swim"], meal_plan="AI", accommodation="two_rooms", rooms=[{"adults": 3, "children": 1}, {"adults": 2}],
    children=1, children_ages=[8], departure_city="Astana", departure_alt_cities=["Almaty"], budget_kzt=1_300_000,
    preferences=["beachfront", "kids_club"], latest_check_in=date(2027, 4, 12), new_year=True, transfer_hub="dubai",
    date_is_approx=True, travel_month=1,
)
_RUSSIAN_ONLY = ("ё", "щ", "ъ", "э")   # letters this Kazakh line never uses


def test_comment_is_written_in_kazakh_for_a_kazakh_guest():
    text = advisor.lead_comment(TravelContext(**_FULL_CTX), "kk")
    assert text.startswith("Чаттан: тілектер: жылы теңіз, желсіз тыныш теңіз, шомылуға болатын") and text.endswith(".")
    for part in ("тамақтану: бәрі қосылған", "орналасу: екі нөмір", "3 ересек + 1 бала; 2 ересек", "балалардың жасы: 8",
                 "ұшу: Астанадан; мыналарды да қарастыру: Алматыдан", "бюджет: 1\u00a0300\u00a0000 ₸ дейін",
                 "қонақүй: бірінші жағалау сызығы, балалар клубы", "12.04.2027", "Жаңа жылға сапар"):
        assert part in text, part
    assert not [c for c in text.lower() if c in _RUSSIAN_ONLY], text


def test_comment_is_written_in_english_for_an_english_guest():
    text = advisor.lead_comment(TravelContext(**_FULL_CTX), "en")
    assert text.startswith("From chat: wishes: warm sea, calm sea without wind, swimming possible") and text.endswith(".")
    for part in ("meals: all inclusive", "accommodation: two rooms", "3 adults + 1 children; 2 adults", "children's ages: 8",
                 "departure from Astana; please also consider: Almaty", "budget: up to", "hotel: beachfront, kids club",
                 "check-in no later than 12.04.2027", "New Year trip", "connection via Dubai", "dates are approximate (in January)"):
        assert part in text, part
    assert not any("а" <= c.lower() <= "я" or c.lower() in "ёәғқңөұүһі" for c in text), text


def test_comment_language_follows_the_session_request(client):
    reply = _chat(client, search_message(future(40).isoformat()), "kk")
    comment = reply["meta"]["lead_comment"]
    assert comment is None or comment.startswith("Чаттан: ")
    assert client.get("/api/agent/session?lang=kk").json()["lead_comment"] == comment


def test_passport_and_exclusion_lines_are_translated():
    ctx = TravelContext(has_valid_passports=False, excluded_countries=["Thailand"], stars_min=4)
    kk, en = advisor.lead_comment(ctx, "kk"), advisor.lead_comment(ctx, "en")
    assert kk == "Чаттан: 4★ және одан жоғары қонақүй; қарастырмау: Тайланд; шетелдік паспорт: дайындау керек."
    assert en == "From chat: hotel 4★; do not consider: Thailand; passports: need preparation."


def test_name_placeholder_is_neutral_in_every_language():
    import re
    from pathlib import Path
    js = Path("static/i18n.js").read_text(encoding="utf-8")
    values = re.findall(r"booking_name_placeholder:\s*'([^']+)'", js)
    assert values == ["Full name", "Имя и фамилия", "Аты-жөніңіз"]
    assert "Айдар" not in js and "Сәрсенов" not in js


def test_nothing_said_means_no_comment():
    assert advisor.lead_comment(TravelContext()) is None


def test_comment_is_capped_to_what_a_lead_accepts():
    ctx = TravelContext(wishes=["warm", "calm", "swim", "city", "sea"], passport_notes="x" * 300, has_valid_passports=False,
                        excluded_countries=["Turkey", "Egypt", "UAE", "Thailand", "Maldives", "Vietnam", "Georgia", "Spain"])
    assert len(advisor.lead_comment(ctx)) <= 480


def test_selection_carries_what_the_guest_said_into_meta_and_session_restore(client):
    iso = future().isoformat()
    reply = _chat(client, search_message(iso, country="Dubai", budget="4 million tenge") + ", питание всё включено, нужен детский клуб", lang="ru")
    assert reply["state"] == "COMPLETE"
    comment = reply["meta"]["lead_comment"]
    assert comment and comment.startswith("Из чата: ") and "питание: всё включено" in comment and "бюджет: до" in comment
    restored = client.get("/api/agent/session").json()
    assert restored["lead_comment"] == comment                    # a page reload keeps the booking-form prefill


def test_no_lead_comment_before_a_selection_exists(client):
    reply = _chat(client, "Дубай на 7 ночей", lang="ru")
    assert reply["state"] == "INCOMPLETE" and reply["meta"]["lead_comment"] is None
    assert client.get("/api/agent/session").json()["lead_comment"] is None


def test_lead_accepts_the_prefilled_comment(client):
    comment = "Из чата: питание: всё включено; бюджет: до 4 000 000 ₸."
    r = client.post("/api/leads", json=lead(comment=comment))
    assert r.status_code == 200
    assert client.app.state.db.get_lead(r.json()["lead_id"])["comment"] == comment


# ── passport entry after the request ─────────────────────────────────────────
def test_new_lead_returns_a_token_and_the_status_endpoint_validates_it(client):
    data = client.post("/api/leads", json=lead(phone="+7 701 222 00 01")).json()
    assert data["upload_token"]
    ok = client.get(f"/api/leads/{data['lead_id']}/passport-status", headers={"X-Upload-Token": data["upload_token"]})
    assert ok.status_code == 200
    assert ok.json() == {"status": "ok", "lead_id": data["lead_id"], "guests": 2, "passport_data_sent": False}
    assert client.get(f"/api/leads/{data['lead_id']}/passport-status", headers={"X-Upload-Token": "wrong"}).status_code == 404
    assert client.get(f"/api/leads/{data['lead_id']}/passport-status").status_code == 404
    assert client.get("/api/leads/99999/passport-status", headers={"X-Upload-Token": data["upload_token"]}).status_code == 404


def test_status_turns_to_sent_once_passport_data_arrives(client):
    data = client.post("/api/leads", json=lead(phone="+7 701 222 00 02")).json()
    headers = {"X-Upload-Token": data["upload_token"]}
    r = client.post(f"/api/leads/{data['lead_id']}/tourists", headers=headers, json={"customer_iin": "900101501008"})
    assert r.status_code == 200
    assert client.get(f"/api/leads/{data['lead_id']}/passport-status", headers=headers).json()["passport_data_sent"] is True


def test_duplicate_request_in_the_same_browser_session_keeps_the_passport_entry(client):
    _chat(client, "привет")                                       # the browser gets its session cookie
    body = lead(phone="+7 701 222 00 03")
    first = client.post("/api/leads", json=body).json()
    again = client.post("/api/leads", json=body).json()
    assert again["duplicate"] is True and again["lead_id"] == first["lead_id"]
    assert again["upload_token"] == first["upload_token"] and again["upload_token"]


def test_duplicate_from_another_browser_never_receives_the_token(client):
    _chat(client, "привет")
    body = lead(phone="+7 701 222 00 04")
    first = client.post("/api/leads", json=body).json()
    client.cookies.clear()                                        # someone else typing the same phone, hotel and date
    stranger = client.post("/api/leads", json=body).json()
    assert stranger["duplicate"] is True and stranger["lead_id"] == first["lead_id"]
    assert stranger["upload_token"] is None
