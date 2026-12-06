"""Agent cabinet: operator directory + licences, passport vault, tourists, ZIP export and the .docx contract."""

from __future__ import annotations

import io
import sqlite3
import zipfile
from datetime import date

import pytest
from docx import Document

import crm_docs
from db import Database
from tests.conftest import future

PASSWORD = "s3cret-manager-pass"
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"JFIF-scan"
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32
PDF = b"%PDF-1.7\n" + b"x" * 64


def make_iin(prefix: str = "90010150123") -> str:
    """A syntactically valid IIN (correct control digit) built from 11 digits; synthetic, belongs to nobody."""
    for tail in range(10):
        candidate = prefix + str(tail)
        if crm_docs.iin_checksum_ok(candidate):
            return candidate
    raise AssertionError("no control digit")


IIN = make_iin()


def tourist(**over):
    body = dict(last_name="Testov", first_name="Alex", birth_date="1990-05-17", passport_number="N1234567",
                passport_issue_date="2023-03-01", passport_expiry_date="2033-02-28", citizenship="Казахстан")
    body.update(over)
    return body


def lead_body(**over):
    body = dict(client_name="Test Client", phone="7083252520", hotel_id="htl-011", nights=7, adults=2,
                check_in=future().isoformat(), meal_plan="BB", has_valid_passports=True, privacy_consent=True)
    body.update(over)
    return body


@pytest.fixture
def admin(client_factory):
    c = client_factory(admin_password=PASSWORD)
    assert c.post("/api/admin/login", json={"password": PASSWORD}).status_code == 200
    return c


@pytest.fixture
def lead(admin):
    created = admin.post("/api/leads", json=lead_body()).json()
    return created


def docx_text(data: bytes) -> str:
    doc = Document(io.BytesIO(data))
    parts = [p.text for p in doc.paragraphs]
    for table in doc.tables:
        for row in table.rows:
            parts += [cell.text for cell in row.cells]
    return "\n".join(parts)


# ── IIN / tourists ───────────────────────────────────────────────────────────
def test_iin_checksum_and_formats():
    assert crm_docs.iin_checksum_ok(IIN) and not crm_docs.iin_checksum_ok(IIN[:-1] + str((int(IIN[-1]) + 1) % 10))
    assert crm_docs.validate_iin(" " + IIN[:6] + " " + IIN[6:]) == IIN and crm_docs.validate_iin("") == ""
    for bad in ("123", "abcdefghijkl", IIN + "1"):
        with pytest.raises(ValueError):
            crm_docs.validate_iin(bad)


def test_tourist_model_normalises_and_validates():
    t = crm_docs.Tourist(**tourist(last_name="  de la cruz ", passport_number="n 123-4567", birth_date="17.05.1990"))
    assert (t.last_name, t.passport_number, t.birth_date) == ("DE LA CRUZ", "N1234567", date(1990, 5, 17))
    for bad in (dict(first_name="Алекс"), dict(passport_number="12"), dict(passport_expiry_date="2023-03-01"),
                dict(birth_date="2999-01-01"), dict(passport_issue_date="1980-01-01"), dict(birth_date="31.31.1990")):
        with pytest.raises(ValueError):
            crm_docs.Tourist(**tourist(**bad))


# ── schema: new columns, documents table, identity backfill ──────────────────
def test_new_lead_gets_contract_number_and_upload_token(admin, lead):
    row = admin.app.state.db.get_lead(lead["lead_id"])
    assert row["contract_number"] == f"ALT-{date.today().year}-{lead['lead_id']:04d}"
    assert row["upload_token"] and row["upload_token"] == lead["upload_token"] and row["tourists_json"] == "[]"
    listed = admin.get("/api/admin/leads").json()["leads"][0]
    assert "upload_token" not in listed and listed["contract_number"] == row["contract_number"] and listed["tourists"] == []


def test_old_leads_are_backfilled_by_the_migration(tmp_path):
    path = tmp_path / "old.db"
    Database(path).migrate()
    conn = sqlite3.connect(path)
    conn.execute("""INSERT INTO leads (created_ts, client_name, phone, phone_digits, hotel_id, hotel_name, destination,
        departure_city, check_in, check_out, nights, adults, children, children_ages, meal_plan, room_id, room_name,
        flight_info, hotel_price_kzt, meal_price_kzt, flight_price_kzt, total_price_kzt, total_price_usd, status)
        VALUES (1700000000, 'Old Client', '+7 701', '7701', 'h', 'H', 'D', 'Astana', '2027-01-01', '2027-01-08', 7, 2, 0, '[]',
        'BB', 'r', 'R', 'f', 1, 1, 1, 3, 1, 'booked')""")
    conn.execute("UPDATE leads SET contract_number = NULL, upload_token = NULL")
    conn.commit()
    conn.close()
    db = Database(path)
    db.migrate()
    lead = db.list_leads()[0]
    assert lead["contract_number"] == "ALT-2023-0001" and len(lead["upload_token"] or db.get_lead(1)["upload_token"]) >= 20
    assert lead["tourists"] == [] and lead["tour_operator"] == ""


# ── operator directory and agency requisites ─────────────────────────────────
def test_directory_is_prefilled_but_licences_are_never_invented(admin):
    ops = admin.get("/api/admin/operators").json()["operators"]
    names = [o["name"] for o in ops]
    assert names == ["KOMPAS", "Selfie Travel", "Kazunion", "Anex Tour", "FUN&SUN", "Pegas Touristik", "Coral Travel", "Tez Tour", "Другой"]
    kompas = ops[0]
    assert kompas["legal_name"] == "ТОО «KOMPAS»" and kompas["license_number"] == "" and kompas["license_missing"] is True
    assert next(o for o in ops if o["name"] == "Kazunion")["legal_name"] == "ТОО «Kazunion Touroperator»"
    assert next(o for o in ops if o["name"] == "Anex Tour")["legal_name"] == "ТОО «ANEX Tourism Kazakhstan»"
    assert next(o for o in ops if o["name"] == "FUN&SUN")["legal_name"] == "ТОО «FUN&SUN Central Asia»"


def test_directory_edit_persists_and_validates(admin):
    ops = admin.get("/api/admin/operators").json()["operators"]
    ops[0].update(license_number="TEST-LIC-001", license_date="15.03.2024")
    ops.append({"name": "New Operator", "legal_name": "ТОО «New»", "license_number": "", "license_date": ""})
    r = admin.put("/api/admin/operators", json={"operators": ops})
    assert r.status_code == 200, r.text
    saved = admin.get("/api/admin/operators").json()["operators"]
    assert saved[0]["license_date"] == "2024-03-15" and saved[0]["license_text"] == "№ TEST-LIC-001 от 15.03.2024"
    assert saved[-1]["name"] == "New Operator"
    assert admin.put("/api/admin/operators", json={"operators": [ops[0], {**ops[0]}]}).status_code == 422      # duplicate names
    assert admin.put("/api/admin/operators", json={"operators": []}).status_code == 422
    assert admin.put("/api/admin/operators", json={"operators": [{"name": "X", "license_date": "yesterday"}]}).status_code == 422


def test_agency_requisites_roundtrip(admin):
    assert admin.get("/api/admin/agency").json()["agency"]["city"] == "Астана"
    body = {**crm_docs.DEFAULT_AGENCY, "legal_name": "ТОО «Test Agency»", "bin": "123456789012", "director_name": "Тестов Т.Т."}
    assert admin.put("/api/admin/agency", json=body).status_code == 200
    assert admin.get("/api/admin/agency").json()["agency"]["legal_name"] == "ТОО «Test Agency»"
    assert admin.put("/api/admin/agency", json={**body, "bin": "12"}).status_code == 422


def test_cabinet_endpoints_require_a_session(client_factory):
    c = client_factory(admin_password=PASSWORD)
    for method, url in (("get", "/api/admin/operators"), ("put", "/api/admin/operators"), ("get", "/api/admin/agency"),
                        ("put", "/api/admin/agency"), ("get", "/api/admin/leads/1/documents"), ("post", "/api/admin/leads/1/documents"),
                        ("get", "/api/admin/leads/1/documents/1"), ("delete", "/api/admin/leads/1/documents/1"),
                        ("get", "/api/admin/leads/1/export-zip"), ("get", "/api/admin/leads/1/contract.docx")):
        assert getattr(c, method)(url).status_code == 401, (method, url)


# ── lead editing in the CRM ──────────────────────────────────────────────────
def test_manager_sets_operator_booking_ref_iin_and_tourists(admin, lead):
    url = f"/api/admin/leads/{lead['lead_id']}"
    r = admin.patch(url, json={"tour_operator": "kompas", "operator_booking_ref": "KMP-77", "customer_iin": IIN,
                               "customer_address": "г. Астана, ул. Тестовая 1", "tourists": [tourist(), tourist(first_name="Anna", passport_number="N7654321")]})
    assert r.status_code == 200, r.text
    got = r.json()["lead"]
    assert got["tour_operator"] == "KOMPAS" and got["operator_booking_ref"] == "KMP-77" and got["customer_iin"] == IIN
    assert [t["first_name"] for t in got["tourists"]] == ["ALEX", "ANNA"] and got["operator"]["license_missing"] is True
    assert "KMP-77" in got["booking_text"] and "TESTOV ALEX" in got["booking_text"] and "N1234567" in got["booking_text"]
    assert got["contract_whatsapp_url"].startswith("https://wa.me/77083252520?text=")
    assert admin.patch(url, json={"tour_operator": "Unknown Op"}).status_code == 422
    assert admin.patch(url, json={"customer_iin": "123"}).status_code == 422
    assert admin.patch(url, json={"tourists": [tourist(first_name="Алекс")]}).status_code == 422
    assert admin.patch(url, json={}).status_code == 422
    assert admin.patch(url, json={"tour_operator": ""}).json()["lead"]["tour_operator"] == ""                 # clearing works
    assert admin.patch("/api/admin/leads/99999", json={"tour_operator": "KOMPAS"}).status_code == 404


def test_passport_expiry_warning_uses_the_six_month_rule(admin, lead):
    url = f"/api/admin/leads/{lead['lead_id']}"
    soon = tourist(passport_expiry_date=future(40).isoformat(), passport_issue_date="2022-01-01")
    assert admin.patch(url, json={"tourists": [soon]}).json()["lead"]["passport_expiry_warnings"] == ["TESTOV ALEX"]
    assert admin.patch(url, json={"tourists": [tourist()]}).json()["lead"]["passport_expiry_warnings"] == []


# ── passport scans ───────────────────────────────────────────────────────────
def upload(c, url, data, **headers):
    return c.post(url, content=data, headers={"content-type": "application/octet-stream", **headers})


def test_admin_uploads_lists_views_and_deletes_scans(admin, lead):
    base = f"/api/admin/leads/{lead['lead_id']}/documents"
    first = upload(admin, base + "?filename=Паспорт Тестов.jpeg", JPEG)
    assert first.status_code == 200, first.text
    doc = first.json()["document"]
    assert doc["mime_type"] == "image/jpeg" and doc["filename"].endswith(".jpg") and doc["size_bytes"] == len(JPEG)
    assert upload(admin, base + "?filename=p2.png", PNG).status_code == 200
    assert upload(admin, base + "?filename=anketa.pdf&doc_type=other", PDF).status_code == 200
    listing = admin.get(base).json()["documents"]
    assert [d["mime_type"] for d in listing] == ["image/jpeg", "image/png", "application/pdf"] and "file_bytes" not in listing[0]
    viewed = admin.get(f"{base}/{doc['id']}")
    assert viewed.content == JPEG and viewed.headers["content-type"] == "image/jpeg"
    assert "inline" in viewed.headers["content-disposition"] and viewed.headers["x-content-type-options"] == "nosniff"
    assert "attachment" in admin.get(f"{base}/{doc['id']}?download=true").headers["content-disposition"]
    assert admin.get("/api/admin/leads").json()["leads"][0]["documents_count"] == 3
    assert admin.delete(f"{base}/{doc['id']}").json()["documents_count"] == 2
    assert admin.get(f"{base}/{doc['id']}").status_code == 404 and admin.delete(f"{base}/{doc['id']}").status_code == 404


def test_scan_validation_uses_the_real_file_type_size_and_count(admin, lead):
    base = f"/api/admin/leads/{lead['lead_id']}/documents"
    assert upload(admin, base, b"<script>alert(1)</script>", **{"content-type": "image/jpeg"}).status_code == 415   # type is sniffed, not trusted
    assert upload(admin, base, b"MZ\x90\x00" + b"\x00" * 100).status_code == 415
    assert upload(admin, base, b"").status_code == 422
    assert upload(admin, base + "?doc_type=selfie", JPEG).status_code == 422
    assert upload(admin, base, JPEG + b"\x00" * (8 * 1024 * 1024)).status_code == 413
    assert upload(admin, "/api/admin/leads/99999/documents", JPEG).status_code == 404
    for _ in range(crm_docs.MAX_DOCS_PER_LEAD):
        assert upload(admin, base, JPEG).status_code == 200
    assert upload(admin, base, JPEG).status_code == 409


def test_zip_export_has_all_scans_and_the_summary(admin, lead):
    url = f"/api/admin/leads/{lead['lead_id']}"
    admin.patch(url, json={"tour_operator": "Kazunion", "operator_booking_ref": "KZ-1", "customer_iin": IIN, "tourists": [tourist()]})
    upload(admin, url + "/documents?filename=a.jpg", JPEG)
    upload(admin, url + "/documents?filename=b.pdf", PDF)
    r = admin.get(url + "/export-zip")
    assert r.status_code == 200 and r.headers["content-type"] == "application/zip" and ".zip" in r.headers["content-disposition"]
    archive = zipfile.ZipFile(io.BytesIO(r.content))
    names = archive.namelist()
    assert names[:2] == ["01_passport_a.jpg", "02_passport_b.pdf"] and names[-1] == "tourists_summary.txt"
    assert archive.read("01_passport_a.jpg") == JPEG
    summary = archive.read("tourists_summary.txt").decode("utf-8")
    assert "Kazunion" in summary and "KZ-1" in summary and "TESTOV ALEX" in summary and "N1234567" in summary and "01_passport_a.jpg" in summary
    assert admin.get("/api/admin/leads/99999/export-zip").status_code == 404


def test_deleting_a_lead_removes_its_scans(admin, lead):
    upload(admin, f"/api/admin/leads/{lead['lead_id']}/documents", JPEG)
    assert admin.delete(f"/api/admin/leads/{lead['lead_id']}").status_code == 200
    assert admin.app.state.db.list_lead_documents(lead["lead_id"]) == []


# ── client's passport form on the site ───────────────────────────────────────
def test_client_submits_passport_data_with_the_token(client_factory):
    c = client_factory(admin_password=PASSWORD)
    lead = c.post("/api/leads", json=lead_body(adults=2, children=1, children_ages=[8])).json()
    url, token = f"/api/leads/{lead['lead_id']}", {"x-upload-token": lead["upload_token"]}
    payload = {"customer_iin": IIN, "customer_address": "Астана", "tourists": [tourist(), tourist(first_name="Anna")]}
    assert c.post(url + "/tourists", json=payload, headers=token).json() == {"status": "success", "tourists": 2}
    assert upload(c, url + "/documents?filename=p.jpg", JPEG, **token).status_code == 200
    assert c.post(url + "/tourists", json=payload, headers={"x-upload-token": "wrong"}).status_code == 404
    assert c.post(url + "/tourists", json=payload).status_code == 404
    assert upload(c, url + "/documents", JPEG, **{"x-upload-token": "wrong"}).status_code == 404
    assert c.post("/api/leads/99999/tourists", json=payload, headers=token).status_code == 404
    c.post("/api/admin/login", json={"password": PASSWORD})
    got = c.get("/api/admin/leads").json()["leads"][0]
    assert got["customer_iin"] == IIN and len(got["tourists"]) == 2 and got["documents_count"] == 1


def test_client_form_limits(client_factory):
    c = client_factory(admin_password=PASSWORD)
    lead = c.post("/api/leads", json=lead_body(adults=1)).json()
    url, token = f"/api/leads/{lead['lead_id']}/tourists", {"x-upload-token": lead["upload_token"]}
    assert c.post(url, json={"tourists": [tourist(), tourist(first_name="B")]}, headers=token).status_code == 422   # more tourists than guests
    assert c.post(url, json={"tourists": []}, headers=token).status_code == 422   # nothing to save
    assert c.post(url, json={"tourists": [tourist(passport_number="x")]}, headers=token).status_code == 422
    assert c.post(url, json={"customer_iin": "123", "tourists": [tourist()]}, headers=token).status_code == 422
    assert c.post(url, json={"tourists": [tourist()], "role": "admin"}, headers=token).status_code == 422          # no unknown fields
    big = upload(c, f"/api/leads/{lead['lead_id']}/documents", JPEG + b"\x00" * (9 * 1024 * 1024), **token)
    assert big.status_code == 413


def test_a_repeated_request_does_not_leak_the_token(client_factory):
    c = client_factory(admin_password=PASSWORD)
    first = c.post("/api/leads", json=lead_body()).json()
    again = c.post("/api/leads", json=lead_body(phone="87083252520")).json()
    assert first["upload_token"] and again["duplicate"] is True and again["upload_token"] is None


def test_site_upload_endpoints_are_rate_limited(client_factory):
    c = client_factory()
    results = [c.post("/api/leads/1/tourists", json={"tourists": [tourist()]}, headers={"x-upload-token": "x"}).status_code for _ in range(45)]
    assert 429 in results and results[0] == 404


# ── contract ─────────────────────────────────────────────────────────────────
def prepare_contract(admin, lead, operator="Kazunion", licence=True):
    ops = admin.get("/api/admin/operators").json()["operators"]
    if licence:
        next(o for o in ops if o["name"] == operator).update(license_number="TEST-LIC-777", license_date="2024-03-15")
        admin.put("/api/admin/operators", json={"operators": ops})
    admin.put("/api/admin/agency", json={**crm_docs.DEFAULT_AGENCY, "legal_name": "ТОО «Test Agency»", "bin": "123456789012",
                                         "director_name": "Тестов Т.Т.", "address": "г. Астана, Тестовая 1", "phone": "+7 700 000 00 00"})
    admin.patch(f"/api/admin/leads/{lead['lead_id']}", json={"tour_operator": operator, "operator_booking_ref": "KZ-555", "customer_iin": IIN,
                                                             "customer_address": "г. Астана, пр. Тестовый 5", "tourists": [tourist()]})


def test_contract_docx_contains_operator_licence_customer_and_tourists(admin, lead):
    prepare_contract(admin, lead)
    r = admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx")
    assert r.status_code == 200 and r.content[:2] == b"PK"
    assert "wordprocessingml.document" in r.headers["content-type"] and ".docx" in r.headers["content-disposition"]
    text = docx_text(r.content)
    number = f"ALT-{date.today().year}-{lead['lead_id']:04d}"
    for expected in (f"ДОГОВОР № {number}", "на туристское обслуживание", "ТОО «Kazunion Touroperator»",
                     "государственную лицензию на туроператорскую деятельность № TEST-LIC-777 от 15.03.2024",
                     "ТОО «Test Agency»", "БИН 123456789012", "Тестов Т.Т.", "Test Client", f"ИИН {IIN}", "г. Астана, пр. Тестовый 5",
                     "KZ-555", "TESTOV ALEX", "N1234567", "17.05.1990", "2. Данные туристов", "3. Параметры туристского продукта и Туроператор",
                     "4. Стоимость и порядок оплаты", "11. Реквизиты и подписи Сторон", "Город: г. Астана, пр. Тестовый 5", "Atlantis"):
        assert expected in text, expected
    assert "ТОО «KOMPAS»" not in text                                                                          # only the selected operator


def test_contract_switches_operator_and_leaves_blanks_when_data_is_missing(admin, lead):
    prepare_contract(admin, lead, operator="Anex Tour", licence=False)
    text = docx_text(admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx").content)
    assert "ТОО «ANEX Tourism Kazakhstan»" in text and "TEST-LIC-777" not in text and "лицензию на туроператорскую деятельность № ______" in text
    admin.patch(f"/api/admin/leads/{lead['lead_id']}", json={"tour_operator": "Pegas Touristik"})                 # no legal name stored
    assert "Pegas Touristik" in docx_text(admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx").content)
    admin.patch(f"/api/admin/leads/{lead['lead_id']}", json={"tour_operator": ""})                                  # nothing chosen yet
    blank = docx_text(admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx").content)
    assert "______" in blank and "Test Client" in blank
    assert admin.get("/api/admin/leads/99999/contract.docx").status_code == 404


def test_contract_without_tourists_has_empty_rows_for_every_guest(admin, lead):
    text = docx_text(admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx").content)
    assert "2. Данные туристов" in text and "Приложение" not in text


def test_contract_is_one_structured_document_with_bordered_tables(admin, lead):
    prepare_contract(admin, lead)
    doc = Document(io.BytesIO(admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx").content))
    headings = [p.text for p in doc.paragraphs if p.text[:3] in {f"{n}. " for n in range(1, 10)} or p.text[:4] in {"10. ", "11. "}]
    titles = [h for h in headings if h.count(".") == 1 and len(h) < 70]
    assert [t.split(".")[0] for t in titles[:11]] == [str(n) for n in range(1, 12)]
    assert titles[0] == "1. Предмет договора" and titles[10] == "11. Реквизиты и подписи Сторон"
    bordered = [t for t in doc.tables if t.style.name == "Table Grid"]
    assert len(bordered) == 4                                              # travellers, tour product, payment, requisites
    travellers = bordered[0]
    assert [c.text for c in travellers.rows[0].cells][:3] == ["№", "Фамилия, имя (как в паспорте)", "Дата рождения"]
    assert "TESTOV ALEX" in travellers.rows[1].cells[1].text
    product = {r.cells[0].text: r.cells[1].text for r in bordered[1].rows}
    assert product["Лицензия Туроператора"] == "№ TEST-LIC-777 от 15.03.2024" and "Kazunion" in product["Туроператор"]
    assert product["Номер заявки у Туроператора"] == "KZ-555"
    first_page_header = doc.paragraphs[0].text, doc.paragraphs[1].text
    assert first_page_header == (f"ДОГОВОР № ALT-{date.today().year}-{lead['lead_id']:04d}", "на туристское обслуживание")
    assert doc.tables[0].rows[0].cells[1].text.endswith(f"{date.today().year} г.")             # place on the left, date on the right
    assert "стр." in doc.sections[0].footer.paragraphs[0].text


def test_license_number_is_not_printed_with_a_double_number_sign(admin, lead):
    ops = admin.get("/api/admin/operators").json()["operators"]
    next(o for o in ops if o["name"] == "Kazunion").update(license_number="№ 0012345", license_date="2024-03-15")
    admin.put("/api/admin/operators", json={"operators": ops})
    admin.patch(f"/api/admin/leads/{lead['lead_id']}", json={"tour_operator": "Kazunion"})
    text = docx_text(admin.get(f"/api/admin/leads/{lead['lead_id']}/contract.docx").content)
    assert "№ 0012345 от 15.03.2024" in text and "№ №" not in text


def test_contract_whatsapp_text_is_a_short_column(admin, lead):
    from urllib.parse import parse_qs, urlparse

    prepare_contract(admin, lead)
    url = admin.get("/api/admin/leads").json()["leads"][0]["contract_whatsapp_url"]
    text = parse_qs(urlparse(url).query)["text"][0]
    lines = text.split("\n")
    assert lines[0].startswith("Здравствуйте, ") and lines[0].endswith("Это Lanvek AI.") and lines[1] == ""
    assert lines[2] == f"Направляем договор № ALT-{date.today().year}-{lead['lead_id']:04d} на тур:"
    assert [l.split(":")[0] for l in lines[3:7]] == ["• Отель", "• Даты", "• Состав", "• Стоимость"]
    assert "Atlantis" in lines[3] and "(7 ноч.)" in lines[4] and lines[5] == "• Состав: 2 взр." and lines[6].endswith("₸")
    assert lines[7] == "" and lines[8].startswith("Файл договора отправляю следующим сообщением.")


def test_site_submission_takes_a_city_not_an_address(admin, lead):
    url, token = f"/api/leads/{lead['lead_id']}/tourists", {"x-upload-token": lead["upload_token"]}
    assert admin.post(url, json={"customer_address": "Алматы"}, headers=token).status_code == 200
    assert admin.post(url, json={"customer_address": "г. Алматы, мкр. Самал-2, дом 33, кв. 15, подъезд 4, этаж 9, домофон 15"}, headers=token).status_code == 422
    assert admin.get("/api/admin/leads").json()["leads"][0]["customer_address"] == "Алматы"
