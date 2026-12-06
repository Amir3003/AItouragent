"""Kazakhstan / CIS phone normalisation: validators.py, POST /api/leads, wa.me links, the shared browser helper."""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

from admin import whatsapp_digits, whatsapp_url
from tests.conftest import future
from validators import PHONE_ERROR, PhoneError, normalize_phone, parse_phone, phone_digits, whatsapp_link

PASSWORD = "s3cret-manager-pass"
STATIC = Path(__file__).resolve().parent.parent / "static"


@pytest.mark.parametrize("raw", [
    "7083252520", "87083252520", "+77083252520", "77083252520", "+7 708 325 25 20", "8 (708) 325-25-20",
    "7 708 325-25-20", " +7(708)3252520 ", "708 325 25 20",
])
def test_every_way_of_typing_a_kz_number_gives_the_same_clean_number(raw):
    p = parse_phone(raw)
    assert p.display == "+7 708 325 25 20" and p.digits == "77083252520" and p.wa_url == "https://wa.me/77083252520"


def test_the_reported_bug_is_gone():
    assert normalize_phone("7083252520") == "+7 708 325 25 20"          # used to be stored as "+7 083 252 52 0"
    assert phone_digits("87083252520") == "77083252520"


@pytest.mark.parametrize("raw,display", [
    ("+998 90 123 45 67", "+998 90 123 45 67"), ("375291234567", "+375 29 123 45 67"),
    ("+996 555 123 456", "+996 55 512 34 56"), ("+380 50 123 45 67", "+380 50 123 45 67"),
    ("9161234567", "+7 916 123 45 67"),                                    # a Russian mobile typed without +7
])
def test_cis_numbers_are_accepted(raw, display):
    assert normalize_phone(raw) == display


@pytest.mark.parametrize("raw", [
    "", "   ", "abc", "123", "708325252", "+7 708 325 25 2", "1234567890123456", "0083252520", "+7 (701) 99; DROP TABLE",
    "708 325 25 20 ext 5", "88083252520555", "97083252520", None,
])
def test_wrong_numbers_are_rejected_with_a_clear_message(raw):
    with pytest.raises(PhoneError) as exc:
        normalize_phone(raw)
    assert str(exc.value) == PHONE_ERROR and "+7 708 325 25 20" in PHONE_ERROR


def test_whatsapp_helpers_never_raise_and_use_eleven_digits():
    assert whatsapp_digits("87083252520") == "77083252520" and whatsapp_digits("7083252520") == "77083252520"
    assert whatsapp_digits("+7 708 325 25 20") == "77083252520" and whatsapp_digits("garbage 12") == "12"
    assert whatsapp_link("7083252520") == "https://wa.me/77083252520"
    assert whatsapp_link("7083252520", "Привет").endswith("?text=%D0%9F%D1%80%D0%B8%D0%B2%D0%B5%D1%82")
    lead = {"client_name": "A", "phone_digits": "87083252520", "hotel_name": "H", "destination": "D", "check_in": "2027-01-01",
            "check_out": "2027-01-08", "nights": 7, "adults": 2, "children": 0, "departure_city": "Astana", "meal_plan": "BB",
            "total_price_kzt": 1_000_000}
    assert whatsapp_url(lead).startswith("https://wa.me/77083252520?text=")


def lead_body(**over):
    body = dict(client_name="Aliya Nurova", phone="7083252520", hotel_id="htl-011", nights=7, adults=2,
                check_in=future().isoformat(), meal_plan="BB", has_valid_passports=True, privacy_consent=True)
    body.update(over)
    return body


@pytest.mark.parametrize("raw", ["7083252520", "87083252520", "+77083252520", "+7 (708) 325-25-20"])
def test_api_stores_the_clean_number_and_the_crm_links_to_wa_me(client_factory, raw):
    c = client_factory(admin_password=PASSWORD)
    r = c.post("/api/leads", json=lead_body(phone=raw))
    assert r.status_code == 200, r.text
    c.post("/api/admin/login", json={"password": PASSWORD})
    lead = c.get("/api/admin/leads").json()["leads"][0]
    assert lead["phone"] == "+7 708 325 25 20" and lead["phone_digits"] == "77083252520"
    assert lead["whatsapp_url"].startswith("https://wa.me/77083252520?text=")


def test_the_same_person_typing_the_number_two_ways_is_one_lead(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert c.post("/api/leads", json=lead_body(phone="7083252520")).status_code == 200
    c.post("/api/leads", json=lead_body(phone="87083252520"))
    c.post("/api/admin/login", json={"password": PASSWORD})
    assert len(c.get("/api/admin/leads").json()["leads"]) == 1            # duplicate protection works on the normalised digits


@pytest.mark.parametrize("raw", ["123", "abc", "708325252", "+7 708 325 25 2", "1234567890123456", ""])
def test_api_answers_422_with_the_russian_hint(client_factory, raw):
    r = client_factory().post("/api/leads", json=lead_body(phone=raw))
    assert r.status_code == 422
    err = next(e for e in r.json()["errors"] if e["field"] == "phone")
    assert err["message"] == PHONE_ERROR or err["message"].startswith("String should")


def test_booking_form_uses_the_shared_mask_and_blocks_short_numbers():
    html = (STATIC / "index.html").read_text(encoding="utf-8")
    js = (STATIC / "app.js").read_text(encoding="utf-8")
    assert html.index("/static/phone.js") < html.index("/static/app.js")
    assert 'placeholder="+7 (7XX) XXX-XX-XX"' in html and 'type="tel"' in html
    assert "AltolitePhone.attach($('guest-phone'))" in js and "AltolitePhone.toDigits(phone)" in js
    assert "aria-invalid" in js and "'+' + phoneDigits" in js
    assert not (STATIC / "phone.js").read_text().count("window.scroll")


@pytest.mark.skipif(shutil.which("node") is None, reason="node is not installed")
def test_browser_helper_formats_like_the_server():
    script = """
      const P = require(process.argv[1]);
      const out = {};
      for (const v of JSON.parse(process.argv[2])) out[v] = [P.mask(v), P.toDigits(v), P.display(v), P.isValid(v)];
      out.del = P.mask('+7 (', true); out.short = P.isValid('+7 (708) 325-25-2'); out.typed7 = P.mask('7');
      console.log(JSON.stringify(out));
    """
    values = ["7083252520", "87083252520", "+77083252520", "+7 708 325 25 20", "708", "+998 90 123 45 67"]
    res = subprocess.run(["node", "-e", script, str(STATIC / "phone.js"), json.dumps(values)], capture_output=True, text=True, check=True)
    out = json.loads(res.stdout)
    for v in values[:4]:
        assert out[v] == ["+7 (708) 325-25-20", "77083252520", "+7 708 325 25 20", True]
    assert out["708"][0] == "+7 (708" and out["708"][3] is False
    assert out["+998 90 123 45 67"][1] == "998901234567" and out["del"] == "" and out["short"] is False and out["typed7"] == "+7 ("
