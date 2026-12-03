"""Agent cabinet building blocks: tour-operator directory, agency requisites, tourists, scans, ZIP and the contract (.docx).

Pure functions and pydantic models: no web framework, no database. The routes live in admin.py / main.py.
"""

from __future__ import annotations

import io
import json
import re
import zipfile
from datetime import date, datetime
from typing import Any, Optional

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

OPERATORS_KEY = "tour_operators_json"          # app_settings key: the operator directory (names + state licences)
AGENCY_KEY = "agency_requisites_json"          # app_settings key: the agency's own requisites for contracts
OTHER_OPERATOR = "Другой"
MAX_DOCS_PER_LEAD = 20
MAX_TOURISTS = 12

# Licence numbers and dates are NOT pre-filled: they are legal facts only the agency can supply. Until a manager fills
# them in, the contract shows blanks to complete by hand and the CRM flags the operator as "licence missing".
DEFAULT_OPERATORS: list[dict[str, str]] = [
    {"name": "KOMPAS", "legal_name": "ТОО «KOMPAS»", "license_number": "", "license_date": ""},
    {"name": "Selfie Travel", "legal_name": "ТОО «Selfie Travel»", "license_number": "", "license_date": ""},
    {"name": "Kazunion", "legal_name": "ТОО «Kazunion Touroperator»", "license_number": "", "license_date": ""},
    {"name": "Anex Tour", "legal_name": "ТОО «ANEX Tourism Kazakhstan»", "license_number": "", "license_date": ""},
    {"name": "FUN&SUN", "legal_name": "ТОО «FUN&SUN Central Asia»", "license_number": "", "license_date": ""},
    {"name": "Pegas Touristik", "legal_name": "", "license_number": "", "license_date": ""},
    {"name": "Coral Travel", "legal_name": "", "license_number": "", "license_date": ""},
    {"name": "Tez Tour", "legal_name": "", "license_number": "", "license_date": ""},
    {"name": OTHER_OPERATOR, "legal_name": "", "license_number": "", "license_date": ""},
]
DEFAULT_AGENCY: dict[str, str] = {
    "legal_name": "", "bin": "", "address": "", "phone": "", "email": "", "city": "Астана",
    "director_position": "Директор", "director_name": "", "bank_name": "", "iik": "", "bik": "",
}


# ── dates ────────────────────────────────────────────────────────────────────
def parse_any_date(value: Any) -> Optional[date]:
    """ISO `2027-01-31` or Russian `31.01.2027`; None for an empty value; ValueError for anything else."""
    if value in (None, ""):
        return None
    if isinstance(value, date):
        return value
    text = str(value).strip()
    for fmt in ("%Y-%m-%d", "%d.%m.%Y"):
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    raise ValueError("Укажите дату в формате ДД.ММ.ГГГГ")


def ru_date(value: Any) -> str:
    try:
        parsed = parse_any_date(value)
    except ValueError:
        return str(value)
    return parsed.strftime("%d.%m.%Y") if parsed else ""


RU_MONTHS = ("января", "февраля", "марта", "апреля", "мая", "июня", "июля", "августа", "сентября", "октября", "ноября", "декабря")


def ru_long_date(value: date) -> str:
    return f"«{value.day:02d}» {RU_MONTHS[value.month - 1]} {value.year} г."


# ── models ───────────────────────────────────────────────────────────────────
def _strip(value: Any) -> Any:
    return value.strip() if isinstance(value, str) else value


class TourOperator(BaseModel):
    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    name: str = Field(..., min_length=1, max_length=80)
    legal_name: str = Field(default="", max_length=200)
    license_number: str = Field(default="", max_length=80)
    license_date: str = Field(default="", max_length=10)       # stored as ISO YYYY-MM-DD

    @field_validator("license_date", mode="before")
    @classmethod
    def _date(cls, value: Any) -> str:
        parsed = parse_any_date(value)
        return parsed.isoformat() if parsed else ""


class OperatorDirectory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    operators: list[TourOperator] = Field(..., min_length=1, max_length=60)

    @model_validator(mode="after")
    def _unique(self) -> "OperatorDirectory":
        names = [o.name.casefold() for o in self.operators]
        if len(set(names)) != len(names):
            raise ValueError("Названия туроператоров не должны повторяться")
        return self


class Agency(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    legal_name: str = Field(default="", max_length=200)
    bin: str = Field(default="", max_length=12)
    address: str = Field(default="", max_length=300)
    phone: str = Field(default="", max_length=40)
    email: str = Field(default="", max_length=120)
    city: str = Field(default="Астана", max_length=60)
    director_position: str = Field(default="Директор", max_length=80)
    director_name: str = Field(default="", max_length=120)
    bank_name: str = Field(default="", max_length=120)
    iik: str = Field(default="", max_length=34)
    bik: str = Field(default="", max_length=11)

    @field_validator("bin")
    @classmethod
    def _bin(cls, value: str) -> str:
        if value and not re.fullmatch(r"\d{12}", value):
            raise ValueError("БИН состоит из 12 цифр")
        return value


def iin_checksum_ok(iin: str) -> bool:
    """Control digit of a Kazakhstan IIN/BIN (two weighting passes, the second one used when the first gives 10)."""
    if not re.fullmatch(r"\d{12}", iin):
        return False
    digits = [int(c) for c in iin]
    total = sum(d * w for d, w in zip(digits[:11], range(1, 12))) % 11
    if total == 10:
        weights = (3, 4, 5, 6, 7, 8, 9, 10, 11, 1, 2)
        total = sum(d * w for d, w in zip(digits[:11], weights)) % 11
        if total == 10:
            return False
    return total == digits[11]


def validate_iin(value: str) -> str:
    cleaned = re.sub(r"[\s-]", "", value or "")
    if not cleaned:
        return ""
    if not iin_checksum_ok(cleaned):
        raise ValueError("ИИН — 12 цифр, проверьте номер")
    return cleaned


_LATIN = re.compile(r"^[A-Za-z][A-Za-z '\-]{0,58}$")


class Tourist(BaseModel):
    """One traveller as written in the international passport."""

    model_config = ConfigDict(extra="ignore", str_strip_whitespace=True)
    last_name: str = Field(..., min_length=1, max_length=60)
    first_name: str = Field(..., min_length=1, max_length=60)
    birth_date: date
    passport_number: str = Field(..., min_length=5, max_length=12)
    passport_issue_date: date
    passport_expiry_date: date
    citizenship: str = Field(default="Казахстан", min_length=2, max_length=60)

    @field_validator("last_name", "first_name")
    @classmethod
    def _latin(cls, value: str) -> str:
        if not _LATIN.match(value):
            raise ValueError("Имя и фамилия — латинскими буквами, как в загранпаспорте")
        return re.sub(r"\s+", " ", value).upper()

    @field_validator("passport_number")
    @classmethod
    def _passport(cls, value: str) -> str:
        cleaned = re.sub(r"[\s-]", "", value).upper()
        if not re.fullmatch(r"[A-Z0-9]{5,12}", cleaned):
            raise ValueError("Номер паспорта: 5–12 латинских букв и цифр")
        return cleaned

    @field_validator("birth_date", "passport_issue_date", "passport_expiry_date", mode="before")
    @classmethod
    def _date(cls, value: Any) -> date:
        parsed = parse_any_date(value)
        if parsed is None:
            raise ValueError("Укажите дату")
        return parsed

    @model_validator(mode="after")
    def _consistent(self) -> "Tourist":
        if not (1900 <= self.birth_date.year and self.birth_date <= date.today()):
            raise ValueError("Проверьте дату рождения")
        if self.passport_issue_date < self.birth_date:
            raise ValueError("Паспорт не может быть выдан раньше даты рождения")
        if self.passport_expiry_date <= self.passport_issue_date or self.passport_expiry_date.year > 2100:
            raise ValueError("Срок действия паспорта должен быть позже даты выдачи")
        return self

    def to_json(self) -> dict[str, str]:
        return {"last_name": self.last_name, "first_name": self.first_name, "birth_date": self.birth_date.isoformat(),
                "passport_number": self.passport_number, "passport_issue_date": self.passport_issue_date.isoformat(),
                "passport_expiry_date": self.passport_expiry_date.isoformat(), "citizenship": self.citizenship}


class TouristList(BaseModel):
    model_config = ConfigDict(extra="forbid")
    tourists: list[Tourist] = Field(default_factory=list, max_length=MAX_TOURISTS)


class TouristsSubmission(BaseModel):
    """What the client sends from the site after booking: customer data + travellers (passport form)."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    customer_iin: Optional[str] = Field(default=None, max_length=20)
    customer_address: Optional[str] = Field(default=None, max_length=300)
    tourists: list[Tourist] = Field(default_factory=list, max_length=MAX_TOURISTS)

    @field_validator("customer_iin")
    @classmethod
    def _iin(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else validate_iin(value)

    @model_validator(mode="after")
    def _something(self) -> "TouristsSubmission":
        if not (self.tourists or self.customer_iin or self.customer_address):
            raise ValueError("Заполните данные хотя бы одного туриста или ИИН заказчика")
        return self


def tourists_to_json(tourists: list[Tourist]) -> list[dict[str, str]]:
    return [t.to_json() for t in tourists]


# ── directory helpers ────────────────────────────────────────────────────────
def load_operators(stored: dict[str, str]) -> list[dict[str, str]]:
    try:
        data = json.loads(stored.get(OPERATORS_KEY, ""))
        return [o.model_dump() for o in OperatorDirectory(operators=data).operators]
    except (ValueError, TypeError):
        return [dict(o) for o in DEFAULT_OPERATORS]


def load_agency(stored: dict[str, str]) -> dict[str, str]:
    try:
        return Agency(**json.loads(stored.get(AGENCY_KEY, ""))).model_dump()
    except (ValueError, TypeError):
        return dict(DEFAULT_AGENCY)


def find_operator(operators: list[dict[str, str]], name: str) -> Optional[dict[str, str]]:
    wanted = (name or "").strip().casefold()
    return next((o for o in operators if o["name"].casefold() == wanted), None) if wanted else None


def operator_view(op: Optional[dict[str, str]]) -> Optional[dict[str, Any]]:
    """What the cabinet shows next to the selected operator."""
    if op is None:
        return None
    number, issued = op.get("license_number", ""), op.get("license_date", "")
    shown = f"№ {number}" + (f" от {ru_date(issued)}" if issued else "") if number else ""
    return {**op, "license_text": shown, "license_missing": not number}


# ── scans ────────────────────────────────────────────────────────────────────
DOC_TYPES = ("passport", "other")
_EXT = {"image/jpeg": ".jpg", "image/png": ".png", "image/webp": ".webp", "image/heic": ".heic", "application/pdf": ".pdf"}


def sniff_mime(data: bytes) -> Optional[str]:
    """The real type from the file's first bytes (the client-sent Content-Type and extension are not trusted)."""
    if data[:3] == b"\xff\xd8\xff":
        return "image/jpeg"
    if data[:8] == b"\x89PNG\r\n\x1a\n":
        return "image/png"
    if data[:5] == b"%PDF-":
        return "application/pdf"
    if data[:4] == b"RIFF" and data[8:12] == b"WEBP":
        return "image/webp"
    if data[4:8] == b"ftyp" and data[8:12] in (b"heic", b"heix", b"heim", b"heis", b"hevc", b"mif1", b"msf1"):
        return "image/heic"
    return None


def safe_filename(name: str, mime: str, fallback: str = "scan") -> str:
    base = re.split(r"[\\/]", name or "")[-1]
    stem = re.sub(r"\.[A-Za-z0-9]{1,5}$", "", base)
    stem = re.sub(r"[^\w .\-]", "_", stem, flags=re.UNICODE).strip(" ._") or fallback
    return stem[:70] + _EXT.get(mime, ".bin")


# ── ZIP for the tour operator ────────────────────────────────────────────────
def _tourist_lines(lead: dict[str, Any]) -> list[str]:
    lines = []
    for n, t in enumerate(lead.get("tourists") or [], 1):
        lines.append(f"{n}. {t.get('last_name', '')} {t.get('first_name', '')}; дата рождения {ru_date(t.get('birth_date'))}; "
                     f"паспорт {t.get('passport_number', '')}, выдан {ru_date(t.get('passport_issue_date'))}, "
                     f"действителен до {ru_date(t.get('passport_expiry_date'))}; гражданство: {t.get('citizenship', '')}")
    return lines


def booking_text(lead: dict[str, Any]) -> str:
    """Plain text a manager pastes into the operator's booking system / messenger."""
    lines = [
        f"Заявка № {lead['id']} · договор {lead.get('contract_number') or ''}".strip(" ·"),
        f"Туроператор: {lead.get('tour_operator') or '—'}" + (f" · бронь № {lead['operator_booking_ref']}" if lead.get("operator_booking_ref") else ""),
        f"Тур: {lead['hotel_name']} ({lead['destination']}), номер: {lead.get('room_name', '')}",
        f"Даты: {ru_date(lead['check_in'])} – {ru_date(lead['check_out'])}, {lead['nights']} ноч.",
        f"Вылет: {lead['departure_city']}; питание: {lead.get('meal_label') or lead.get('meal_plan', '')}",
        f"Состав: {lead['adults']} взр." + (f" + {lead['children']} дет. ({', '.join(str(a) for a in lead.get('children_ages', []))} лет)" if lead.get("children") else ""),
        f"Заказчик: {lead['client_name']}, {lead['phone']}" + (f", ИИН {lead['customer_iin']}" if lead.get("customer_iin") else ""),
    ]
    tourists = _tourist_lines(lead)
    lines.append("Туристы:" if tourists else "Туристы: данные паспортов ещё не получены")
    return "\n".join(lines + tourists)


def tourists_summary_text(lead: dict[str, Any], documents: list[dict[str, Any]], names: list[str]) -> str:
    lines = [booking_text(lead), "", f"Файлов в архиве: {len(documents)}"]
    lines += [f"  {name}" for name in names]
    return "\n".join(lines) + "\n"


def build_export_zip(lead: dict[str, Any], documents: list[dict[str, Any]]) -> bytes:
    """Every passport scan of the lead plus tourists_summary.txt, in one archive."""
    buffer = io.BytesIO()
    names: list[str] = []
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_DEFLATED) as archive:
        for n, doc in enumerate(documents, 1):
            name = f"{n:02d}_{doc['doc_type']}_{safe_filename(doc['filename'], doc['mime_type'])}"
            names.append(name)
            archive.writestr(name, doc["file_bytes"])
        archive.writestr("tourists_summary.txt", tourists_summary_text(lead, documents, names))
    return buffer.getvalue()


# ── contract (.docx) ─────────────────────────────────────────────────────────
BLANK = "______________"


def _or_blank(value: Any) -> str:
    text = str(value or "").strip()
    return text or BLANK


def build_contract_docx(lead: dict[str, Any], operator: Optional[dict[str, str]], agency: dict[str, str], today: date) -> bytes:
    """Договор на туристское обслуживание (Республика Казахстан). Empty requisites are left as blanks to fill by hand."""
    from docx import Document
    from docx.enum.table import WD_TABLE_ALIGNMENT
    from docx.enum.text import WD_ALIGN_PARAGRAPH
    from docx.oxml.ns import qn
    from docx.shared import Cm, Pt

    doc = Document()
    section = doc.sections[0]
    section.left_margin, section.right_margin = Cm(2.2), Cm(1.8)
    section.top_margin = section.bottom_margin = Cm(2)
    normal = doc.styles["Normal"]
    normal.font.name = "Times New Roman"
    normal.font.size = Pt(11)
    normal.element.rPr.rFonts.set(qn("w:eastAsia"), "Times New Roman")
    normal.paragraph_format.space_after = Pt(4)

    def para(text: str = "", *, bold: bool = False, align=None, size: Optional[int] = None, space_after: Optional[int] = None):
        p = doc.add_paragraph()
        run = p.add_run(text)
        run.bold = bold
        if size:
            run.font.size = Pt(size)
        if align is not None:
            p.alignment = align
        if space_after is not None:
            p.paragraph_format.space_after = Pt(space_after)
        return p

    def clause(number: str, text: str):
        p = doc.add_paragraph()
        p.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
        p.add_run(f"{number} ").bold = False
        p.add_run(text)
        return p

    def heading(text: str):
        p = para(text, bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=4)
        p.paragraph_format.space_before = Pt(8)
        p.paragraph_format.keep_with_next = True

    def table(rows: list[list[str]], widths: list[float], header: bool = False):
        t = doc.add_table(rows=0, cols=len(widths))
        t.style = "Table Grid"
        t.alignment = WD_TABLE_ALIGNMENT.CENTER
        for r_index, row in enumerate(rows):
            cells = t.add_row().cells
            for c_index, text in enumerate(row):
                cells[c_index].width = Cm(widths[c_index])
                cell_p = cells[c_index].paragraphs[0]
                cell_p.paragraph_format.space_after = Pt(1)
                run = cell_p.add_run(text)
                run.font.size = Pt(10)
                run.bold = header and r_index == 0
        return t

    number = lead.get("contract_number") or f"ALT-{today.year}-{int(lead['id']):04d}"
    op_name = (operator or {}).get("legal_name") or (operator or {}).get("name") or lead.get("tour_operator") or ""
    op_name = op_name or BLANK
    license_no = _or_blank((operator or {}).get("license_number"))
    license_dt = ru_date((operator or {}).get("license_date")) or BLANK
    customer = lead["client_name"]
    iin = _or_blank(lead.get("customer_iin"))
    total = int(lead.get("total_price_kzt") or 0)
    total_text = f"{total:,}".replace(",", " ")

    para(f"ДОГОВОР № {number}", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=14, space_after=0)
    para("на туристское обслуживание", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, size=12, space_after=6)
    p = para(f"г. {agency.get('city') or 'Астана'}", space_after=0)
    p.add_run("\t\t\t\t\t\t\t" + ru_long_date(today))

    intro = doc.add_paragraph()
    intro.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    intro.add_run(
        f"{_or_blank(agency.get('legal_name'))}, БИН {_or_blank(agency.get('bin'))}, именуемое в дальнейшем «Турагент», "
        f"в лице {agency.get('director_position') or 'Директора'} {_or_blank(agency.get('director_name'))}, действующего на основании Устава, "
        f"с одной стороны, и {customer}, ИИН {iin}, именуемый(ая) в дальнейшем «Заказчик», с другой стороны, "
        f"совместно именуемые «Стороны», заключили настоящий Договор о нижеследующем.")
    intro2 = doc.add_paragraph()
    intro2.paragraph_format.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
    intro2.add_run(
        f"Туристский продукт формируется и реализуется туроператором — {op_name}, имеющим государственную лицензию "
        f"на туроператорскую деятельность № {license_no} от {license_dt} (далее — «Туроператор»). Турагент действует "
        f"по договору с Туроператором и доводит до Заказчика условия туристского продукта.")

    heading("1. Предмет договора")
    clause("1.1.", "Турагент по поручению Заказчика обязуется оказать услуги по подбору, бронированию и оплате туристского продукта, "
                   "сформированного Туроператором, а Заказчик обязуется принять эти услуги и оплатить туристский продукт в порядке, "
                   "установленном настоящим Договором.")
    clause("1.2.", "Параметры туристского продукта (направление, средства размещения, питание, даты, перевозка, состав группы) "
                   "указаны в Приложении № 1, список туристов — в Приложении № 2. Приложения являются неотъемлемой частью Договора.")
    clause("1.3.", f"Номер заявки (брони) у Туроператора: {_or_blank(lead.get('operator_booking_ref'))}.")

    heading("2. Права и обязанности Сторон")
    clause("2.1.", "Турагент обязан: предоставить Заказчику достоверную информацию о туристском продукте, условиях проживания, питания, "
                   "перевозки, страхования, правилах въезда и пребывания в стране назначения; передать Туроператору заявку и данные "
                   "туристов; выдать Заказчику подтверждающие документы (ваучер, билеты, страховой полис) не позднее, чем за 24 часа до начала поездки.")
    clause("2.2.", "Заказчик обязан: своевременно оплатить туристский продукт; предоставить Турагенту достоверные данные и копии документов "
                   "туристов; обеспечить действительность загранпаспортов (срок действия не менее 6 месяцев с даты окончания поездки) и "
                   "наличие необходимых виз; соблюдать законодательство страны пребывания и правила поведения туристов.")
    clause("2.3.", "Заказчик вправе получать информацию об услугах, входящих в туристский продукт, требовать их надлежащего оказания, "
                   "а также отказаться от Договора с возмещением Турагенту и Туроператору фактически понесённых расходов.")
    clause("2.4.", "Заказчик подтверждает, что получил согласие всех туристов, указанных в Приложении № 2, на передачу их персональных данных "
                   "Турагенту и Туроператору (авиакомпаниям, отелям, страховым и визовым центрам) исключительно для исполнения Договора.")

    heading("3. Стоимость и порядок расчётов")
    clause("3.1.", f"Стоимость туристского продукта составляет {total_text} (тенге) и подтверждается Туроператором при бронировании. "
                   f"При изменении стоимости по вине Туроператора, авиакомпании или из-за изменения курса валют Турагент уведомляет Заказчика до оплаты.")
    clause("3.2.", "Заказчик вносит предоплату в размере ____ % стоимости в течение ____ рабочих дней с даты подписания Договора; окончательный "
                   "расчёт производится не позднее чем за ____ календарных дней до начала поездки. Оплата подтверждается платёжным документом.")
    clause("3.3.", "Вознаграждение Турагента включено в стоимость туристского продукта, если иное не указано в Приложении № 1.")

    heading("4. Ответственность Сторон")
    clause("4.1.", "Стороны несут ответственность за неисполнение или ненадлежащее исполнение обязательств в соответствии с законодательством "
                   "Республики Казахстан. Турагент отвечает за достоверность предоставленной информации и своевременную передачу заявки Туроператору; "
                   "ответственность за качество услуг, входящих в туристский продукт, несёт Туроператор.")
    clause("4.2.", "Турагент не отвечает за отказ во въезде, отказ в выдаче визы, задержку или отмену рейса по причинам, не зависящим от Турагента, "
                   "а также за последствия предоставления Заказчиком недостоверных данных или документов с истекающим сроком действия.")

    heading("5. Изменение и расторжение Договора")
    clause("5.1.", "Изменения и дополнения действительны, если составлены в письменной форме и подписаны Сторонами (в том числе обменом сканами/электронными копиями).")
    clause("5.2.", "Договор может быть расторгнут по соглашению Сторон либо по инициативе Заказчика с возмещением фактически понесённых расходов "
                   "(штрафы авиакомпании, отеля, Туроператора), подтверждённых документально.")

    heading("6. Обстоятельства непреодолимой силы")
    clause("6.1.", "Стороны освобождаются от ответственности за неисполнение обязательств, если оно вызвано обстоятельствами непреодолимой силы "
                   "(стихийные бедствия, военные действия, эпидемии, закрытие границ и воздушного пространства, решения государственных органов). "
                   "Сторона, для которой исполнение стало невозможным, уведомляет другую Сторону в разумный срок.")

    heading("7. Разрешение споров")
    clause("7.1.", "Споры разрешаются путём переговоров. Претензия направляется в письменной форме и рассматривается в течение 10 (десяти) рабочих дней. "
                   "При недостижении согласия спор рассматривается в суде по месту нахождения Турагента в соответствии с законодательством Республики Казахстан.")

    heading("8. Заключительные положения")
    clause("8.1.", "Договор вступает в силу с момента подписания и действует до полного исполнения обязательств. Составлен в двух экземплярах, "
                   "имеющих одинаковую юридическую силу, по одному для каждой из Сторон.")

    heading("9. Реквизиты и подписи Сторон")
    sign = doc.add_table(rows=1, cols=2)
    sign.alignment = WD_TABLE_ALIGNMENT.CENTER
    left, right = sign.rows[0].cells
    agency_lines = ["ТУРАГЕНТ", _or_blank(agency.get("legal_name")), f"БИН: {_or_blank(agency.get('bin'))}",
                    f"Адрес: {_or_blank(agency.get('address'))}", f"Тел.: {_or_blank(agency.get('phone'))}",
                    f"E-mail: {_or_blank(agency.get('email'))}", f"Банк: {_or_blank(agency.get('bank_name'))}",
                    f"ИИК: {_or_blank(agency.get('iik'))}", f"БИК: {_or_blank(agency.get('bik'))}", "",
                    f"{agency.get('director_position') or 'Директор'} ____________ / {_or_blank(agency.get('director_name'))} /"]
    customer_lines = ["ЗАКАЗЧИК", customer, f"ИИН: {iin}", f"Адрес: {_or_blank(lead.get('customer_address'))}",
                      f"Тел.: {lead.get('phone') or BLANK}", "", "", "", "", "", f"____________ / {customer} /"]
    for cell, lines in ((left, agency_lines), (right, customer_lines)):
        cell.paragraphs[0].text = ""
        for index, text in enumerate(lines):
            cp = cell.paragraphs[0] if index == 0 else cell.add_paragraph()
            run = cp.add_run(text)
            run.font.size = Pt(10)
            run.bold = index == 0
            cp.paragraph_format.space_after = Pt(1)

    doc.add_page_break()
    para("Приложение № 1", bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after=0)
    para(f"к Договору № {number} от {ru_date(today)}", align=WD_ALIGN_PARAGRAPH.RIGHT)
    para("ПАРАМЕТРЫ ТУРИСТСКОГО ПРОДУКТА", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    kids = f" + {lead['children']} реб. ({', '.join(str(a) for a in lead.get('children_ages', []))} лет)" if lead.get("children") else ""
    table([
        ["Туроператор", f"{op_name}; лицензия № {license_no} от {license_dt}"],
        ["Номер заявки у Туроператора", _or_blank(lead.get("operator_booking_ref"))],
        ["Направление", str(lead.get("destination", ""))],
        ["Средство размещения", f"{lead.get('hotel_name', '')}, номер: {lead.get('room_name', '')}"],
        ["Даты поездки", f"{ru_date(lead.get('check_in'))} – {ru_date(lead.get('check_out'))} ({lead.get('nights')} ноч.)"],
        ["Питание", str(lead.get("meal_label") or lead.get("meal_plan", ""))],
        ["Перевозка", f"Вылет из города: {lead.get('departure_city', '')}. {lead.get('flight_info', '')}"],
        ["Состав группы", f"{lead.get('adults')} взр.{kids}"],
        ["Стоимость, тенге", total_text],
    ], [5.2, 11.2])
    para("")
    para("Подписи Сторон: Турагент ____________    Заказчик ____________")

    doc.add_page_break()
    para("Приложение № 2", bold=True, align=WD_ALIGN_PARAGRAPH.RIGHT, space_after=0)
    para(f"к Договору № {number} от {ru_date(today)}", align=WD_ALIGN_PARAGRAPH.RIGHT)
    para("СПИСОК ТУРИСТОВ", bold=True, align=WD_ALIGN_PARAGRAPH.CENTER, space_after=6)
    rows = [["№", "Фамилия, имя (как в паспорте)", "Дата рождения", "Паспорт №", "Выдан", "Действителен до", "Гражданство"]]
    for n, t in enumerate(lead.get("tourists") or [], 1):
        rows.append([str(n), f"{t.get('last_name', '')} {t.get('first_name', '')}", ru_date(t.get("birth_date")), t.get("passport_number", ""),
                     ru_date(t.get("passport_issue_date")), ru_date(t.get("passport_expiry_date")), t.get("citizenship", "")])
    if len(rows) == 1:
        guests = int(lead.get("adults") or 0) + int(lead.get("children") or 0)
        rows += [[str(n), "", "", "", "", "", ""] for n in range(1, max(guests, 1) + 1)]
    table(rows, [0.9, 4.6, 2.3, 2.6, 2.2, 2.3, 2.3], header=True)
    para("")
    para("Подписи Сторон: Турагент ____________    Заказчик ____________")

    out = io.BytesIO()
    doc.save(out)
    return out.getvalue()
