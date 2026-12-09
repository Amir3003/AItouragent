"""Manager CRM (`/admin`, `/api/admin/*`): leads, statuses, notes, exchange rates and the hotel price list.

Auth is a single manager password (`ADMIN_PASSWORD`) exchanged for a signed HttpOnly cookie (30 days). Every
endpoint except `/login` answers 401 without it. State-changing requests also refuse a foreign `Origin`."""

from __future__ import annotations

import hmac
import json
import logging
import re
from functools import lru_cache
from datetime import date, datetime, timezone
from typing import Any, Literal, Optional
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from fastapi.responses import JSONResponse, Response as RawResponse
from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator
from starlette.concurrency import run_in_threadpool

import pricing_engine as pe
import crm_docs
from catalog import MEAL_LABELS
from db import LEAD_EDITABLE, LEAD_STATUSES, MAX_DOCUMENT_BYTES
from providers.fx_rates import FxRateService, FxSnapshot, FxUnavailable
from schemas import Amenity, Hotel
from security import ADMIN_COOKIE, AdminSigner, request_ip
from validators import whatsapp_digits as _wa_digits

logger = logging.getLogger("altolite_ai.admin")

LeadStatus = Literal["new", "in_progress", "booked", "rejected"]
RATE_KEYS = {"usd_kzt": "USD_KZT", "eur_kzt": "EUR_KZT", "fx_mode": "FX_MODE", "fx_spread_kzt": "FX_SPREAD_KZT"}
FxMode = Literal["auto", "manual"]
NOT_FIRST_LINE_BEACH_M = 150  # distance used when the manager clears the "first line" flag


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(max_length=200)


class LeadPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Optional[LeadStatus] = None
    manager_note: Optional[str] = Field(default=None, max_length=2000)
    tour_operator: Optional[str] = Field(default=None, max_length=80)
    operator_booking_ref: Optional[str] = Field(default=None, max_length=80)
    customer_iin: Optional[str] = Field(default=None, max_length=20)
    customer_address: Optional[str] = Field(default=None, max_length=300)
    tourists: Optional[list[crm_docs.Tourist]] = Field(default=None, max_length=crm_docs.MAX_TOURISTS)

    @field_validator("customer_iin")
    @classmethod
    def _iin(cls, value: Optional[str]) -> Optional[str]:
        return None if value is None else crm_docs.validate_iin(value)

    @model_validator(mode="after")
    def _something(self) -> "LeadPatch":
        if all(getattr(self, name) is None for name in self.model_fields):
            raise ValueError("provide at least one field to update")
        return self


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usd_kzt: Optional[int] = Field(default=None, ge=50, le=5_000)      # manual rates
    eur_kzt: Optional[int] = Field(default=None, ge=50, le=5_000)
    fx_mode: Optional[FxMode] = None
    fx_spread_kzt: Optional[float] = Field(default=None, ge=0, le=50)   # operator margin over the National Bank rate

    @model_validator(mode="after")
    def _something(self) -> "SettingsPatch":
        if all(v is None for v in (self.usd_kzt, self.eur_kzt, self.fx_mode, self.fx_spread_kzt)):
            raise ValueError("provide usd_kzt, eur_kzt, fx_mode and/or fx_spread_kzt")
        return self


class HotelPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    price_night_usd: Optional[float] = Field(default=None, gt=0, le=50_000)
    base_price_kzt: Optional[int] = Field(default=None, gt=0, le=500_000_000)
    rating: Optional[float] = Field(default=None, ge=0, le=5)
    first_line: Optional[bool] = None

    @model_validator(mode="after")
    def _something(self) -> "HotelPatch":
        if all(v is None for v in (self.price_night_usd, self.base_price_kzt, self.rating, self.first_line)):
            raise ValueError("nothing to update")
        if self.price_night_usd is not None and self.base_price_kzt is not None:
            raise ValueError("send either price_night_usd or base_price_kzt")
        return self


# ── helpers ──────────────────────────────────────────────────────────────────


def whatsapp_digits(phone_digits: str) -> str:
    """International digits for wa.me (11 digits for Kazakhstan: 77083252520); legacy 8… / 10-digit values are repaired."""
    return _wa_digits(phone_digits)


def _ru_date(value: str) -> str:
    try:
        return date.fromisoformat(value).strftime("%d.%m.%Y")
    except ValueError:
        return value


def whatsapp_url(lead: dict[str, Any]) -> str:
    kids = f" + {lead['children']} реб." if lead.get("children") else ""
    meal = MEAL_LABELS.get(lead.get("meal_plan", ""), ("", lead.get("meal_plan", "")))[1]
    total = f"{int(lead.get('total_price_kzt') or 0):,}".replace(",", " ")
    text = (
        f"Здравствуйте, {lead['client_name']}! Это Lanvek AI. Вы оставили заявку на тур: {lead['hotel_name']} "
        f"({lead['destination']}), {_ru_date(lead['check_in'])} – {_ru_date(lead['check_out'])}, {lead['nights']} ноч., "
        f"{lead['adults']} взр.{kids}, вылет из города {lead['departure_city']}, питание: {meal}. "
        f"Ориентировочная стоимость пакета — {total} ₸. Подскажите, удобно ли сейчас обсудить детали и подтвердить тариф?"
    )
    return f"https://wa.me/{whatsapp_digits(lead.get('phone_digits') or '')}?text={quote(text, safe='')}"


def contract_whatsapp_text(lead: dict[str, Any]) -> str:
    """The message that goes with the contract file: a short column, one fact per line."""
    kids = f" + {lead['children']} реб." if lead.get("children") else ""
    total = f"{int(lead.get('total_price_kzt') or 0):,}".replace(",", " ")
    return "\n".join([
        f"Здравствуйте, {lead['client_name']}! Это Lanvek AI.",
        "",
        f"Направляем договор № {lead.get('contract_number') or ''} на тур:",
        f"• Отель: {lead['hotel_name']} ({lead['destination']})",
        f"• Даты: {_ru_date(lead['check_in'])} – {_ru_date(lead['check_out'])} ({lead['nights']} ноч.)",
        f"• Состав: {lead['adults']} взр.{kids}",
        f"• Стоимость: {total} ₸",
        "",
        "Файл договора отправляю следующим сообщением. Пожалуйста, проверьте данные и подтвердите.",
    ])


def contract_whatsapp_url(lead: dict[str, Any]) -> str:
    text = contract_whatsapp_text(lead)
    return f"https://wa.me/{whatsapp_digits(lead.get('phone_digits') or '')}?text={quote(text, safe='')}"


@lru_cache(maxsize=1)
def _catalog_facts() -> dict[str, tuple[int, str]]:
    """hotel_id -> (stars, 'Страна, курорт' in Russian) for the quote text; the catalogue is static, so it is built once."""
    from agents import messages as msg
    from catalog import RESORT_RU, build_catalog

    out: dict[str, tuple[int, str]] = {}
    for hotel in build_catalog():
        country = msg.COUNTRY_NAMES["ru"].get(hotel.country, hotel.country)
        resort = RESORT_RU.get(hotel.resort, hotel.resort)
        out[hotel.id] = (hotel.stars, f"{country}, {resort}" if resort and resort != country else country)
    return out


_FLIGHT_RX = re.compile(
    r"^(?P<airline>.+?)\s+(?P<number>[A-Z0-9]{2}-?\d{1,4})\s+(?P<dep>[A-Z]{3})->(?P<arr>[A-Z]{3})\s+"
    r"(?P<date>\d{4}-\d{2}-\d{2})(?:\s+(?P<time>\d{1,2}:\d{2}))?"
    r"(?:;\s*return\s+(?P<rdate>\d{4}-\d{2}-\d{2})(?:\s+(?P<rtime>\d{1,2}:\d{2}))?)?"
)


def _clean(*parts: Any) -> list[str]:
    return [p for p in (str(x).strip() if x is not None else "" for x in parts) if p and p.lower() not in ("none", "undefined", "null")]


def _stars_ru(n: int) -> str:
    from agents.messages import _plural_ru
    return f"{n} {_plural_ru(n, 'звезда', 'звезды', 'звёзд')}"


def flight_lines(lead: dict[str, Any]) -> list[str]:
    """'Вылет туда' / 'Обратно' lines from the stored flight_info; a line with nothing known is left out, never 'undefined'."""
    raw = re.sub(r"\s*\[[^\]]*\]\s*$", "", str(lead.get("flight_info") or "")).strip()   # drop the internal "[cached search fare...]" note
    if not raw:
        return []
    m = _FLIGHT_RX.match(raw)
    if not m:
        return [f"Перелёт: {raw}"]
    out_parts = _clean(_ru_date(m["date"]), m["time"], f"{m['airline']} {m['number']}", f"{m['dep']} → {m['arr']}")
    lines = ["Вылет туда: " + ", ".join(out_parts)]
    if m["rdate"]:
        back = _clean(_ru_date(m["rdate"]), m["rtime"], f"{m['airline']} {m['number']}", f"{m['arr']} → {m['dep']}")
        lines.append("Обратно: " + ", ".join(back))
    return lines


def quote_text(lead: dict[str, Any]) -> str:
    """The quote a manager pastes into a messenger: one labelled fact per line, no emoji. Empty facts are skipped."""
    from agents import messages as msg
    from agents.messages import CITY_NAMES

    stars, where = _catalog_facts().get(str(lead.get("hotel_id") or ""), (0, ""))
    hotel = ", ".join(_clean(lead.get("hotel_name"), _stars_ru(stars) if stars else ""))
    city = CITY_NAMES["ru"].get(str(lead.get("departure_city") or ""), lead.get("departure_city"))
    route = " — ".join(_clean(city, where or lead.get("destination")))
    party = msg.party_line("ru", int(lead.get("adults") or 0), int(lead.get("children") or 0)) if lead.get("adults") else ""
    ages = [str(a) for a in (lead.get("children_ages") or [])]
    if party and ages:
        party += f" (возраст детей: {', '.join(ages)})"
    meal = MEAL_LABELS.get(lead.get("meal_plan", ""), ("", lead.get("meal_plan", "")))[1]
    nights = int(lead.get("nights") or 0)
    dates = ""
    if lead.get("check_in") and lead.get("check_out"):
        dates = f"{_ru_date(lead['check_in'])} — {_ru_date(lead['check_out'])}" + (f" ({msg.nights_label('ru', nights)})" if nights else "")
    total = int(lead.get("total_price_kzt") or 0)
    rows = [
        ("Отель", hotel), ("Маршрут", route),
        *[tuple(line.split(": ", 1)) for line in flight_lines(lead)],
        ("Даты и длительность", dates),
        ("Номер и состав", ", ".join(_clean(lead.get("room_name"), party))),
        ("Питание", meal),
        ("Стоимость пакета", f"{total:,}".replace(",", " ") + " ₸ (ориентировочный расчёт, уточняем наличие у туроператора)" if total else ""),
    ]
    name = str(lead.get("client_name") or "").strip()
    body = [f"{label}: {value}" for label, value in rows if value]
    return "\n".join([
        f"Здравствуйте{', ' + name if name else ''}! Подборка по вашей заявке в Lanvek AI:",
        "",
        *body,
        "",
        "Подскажите, актуальны ли для вас эти даты и нужно ли проверить наличие мест и сроки загранпаспортов?",
    ])


def present_lead(lead: dict[str, Any], rate: int, operators: Optional[list[dict[str, str]]] = None,
                 documents_count: int = 0) -> dict[str, Any]:
    grade = lead.get("lead_grade") or "warm"
    out = {k: lead.get(k) for k in (
        "id", "created_at", "created_ts", "updated_at", "client_name", "phone", "phone_digits", "hotel_id", "hotel_name",
        "destination", "departure_city", "check_in", "check_out", "nights", "adults", "children", "children_ages",
        "meal_plan", "room_name", "flight_info", "hotel_price_kzt", "meal_price_kzt", "flight_price_kzt",
        "total_price_kzt", "total_price_usd", "comment", "status", "manager_note", "has_valid_passports",
        "passport_notes", "notification_status", "tour_operator", "operator_booking_ref", "contract_number",
        "customer_iin", "customer_address", "tourists",
    )}
    out.update(
        lead_grade=grade,
        meal_label=MEAL_LABELS.get(lead.get("meal_plan", ""), ("", lead.get("meal_plan", "")))[1],
        passport_warning=lead.get("has_valid_passports") is False,   # a passport valid for < 6 months after the return
        whatsapp_url=whatsapp_url(lead),
        contract_whatsapp_url=contract_whatsapp_url(lead),
        contract_text=contract_whatsapp_text(lead),
        quote_text=quote_text(lead),
        documents_count=documents_count,
        operator=crm_docs.operator_view(crm_docs.find_operator(operators or [], lead.get("tour_operator") or "")),
        passport_expiry_warnings=passport_expiry_warnings(lead),
    )
    out["booking_text"] = crm_docs.booking_text({**lead, **{k: out[k] for k in ("meal_label",)}})
    return out


def passport_expiry_warnings(lead: dict[str, Any]) -> list[str]:
    """Names of tourists whose passport is valid for less than 6 months after the return date."""
    try:
        end = date.fromisoformat(lead["check_out"])
    except (KeyError, ValueError, TypeError):
        return []
    warnings = []
    for t in lead.get("tourists") or []:
        try:
            expiry = date.fromisoformat(t["passport_expiry_date"])
        except (KeyError, ValueError, TypeError):
            continue
        months = (expiry.year - end.year) * 12 + (expiry.month - end.month)
        if months < 6 or (months == 6 and expiry.day < end.day):
            warnings.append(f"{t.get('last_name', '')} {t.get('first_name', '')}".strip())
    return warnings


def present_hotel(hotel: Hotel, rate: int) -> dict[str, Any]:
    return {
        "id": hotel.id, "name": hotel.name, "country": hotel.country, "resort": hotel.resort, "stars": hotel.stars,
        "rating": hotel.rating, "base_price_kzt": hotel.base_price_kzt,
        "price_night_usd": round(hotel.base_price_kzt / 7 / rate, 2), "first_line": hotel.distance_beach_m == 0,
        "distance_beach_m": hotel.distance_beach_m, "base_meal": hotel.base_meal,
    }


def apply_hotel_patch(hotel: Hotel, patch: HotelPatch, rate: int) -> Hotel:
    update: dict[str, Any] = {}
    if patch.price_night_usd is not None:
        update["base_price_kzt"] = max(100, pe.round100(patch.price_night_usd * 7 * rate))
    if patch.base_price_kzt is not None:
        update["base_price_kzt"] = pe.round100(patch.base_price_kzt)
    if patch.rating is not None:
        update["rating"] = round(patch.rating, 1)
    if patch.first_line is not None:
        amenities = [a for a in hotel.amenities if a != Amenity.FIRST_LINE]
        if patch.first_line:
            update["distance_beach_m"] = 0
            amenities.append(Amenity.FIRST_LINE)
        elif hotel.distance_beach_m == 0:
            update["distance_beach_m"] = NOT_FIRST_LINE_BEACH_M
        update["amenities"] = amenities
    return hotel.model_copy(update=update)


def load_rates_into_engine(stored: dict[str, str]) -> None:
    def num(key: str, cast=int):
        try:
            return cast(stored[key]) if key in stored else None
        except ValueError:
            return None

    pe.set_rates(num("USD_KZT"), num("EUR_KZT"))
    snapshot = FxSnapshot.from_settings(stored)
    mode = stored.get("FX_MODE", "auto")
    spread = num("FX_SPREAD_KZT", float)
    pe.set_fx(mode if mode in pe.FX_MODES else "auto", pe.DEFAULT_FX_SPREAD_KZT if spread is None else spread,
              snapshot.usd_kzt if snapshot else None, snapshot.eur_kzt if snapshot else None)


async def sync_fx_rates(app, *, force: bool = False) -> Optional[FxSnapshot]:
    """Fetch the official rates (cached 6 h unless forced), persist them and apply them to every new quote.
    Returns the new snapshot, or None when the cache was still fresh. Raises FxUnavailable when no source answers."""
    snapshot = await app.state.fx.refresh(force=force)
    if snapshot is None:
        return None
    db = app.state.db
    before = (pe.usd_kzt(), pe.eur_kzt())
    await run_in_threadpool(db.set_settings, snapshot.to_settings())
    load_rates_into_engine(await run_in_threadpool(db.get_settings))
    if (pe.usd_kzt(), pe.eur_kzt()) != before:
        app.state.hybrid.cache.clear()      # provider answers cached under the old rate
    return snapshot


def save_scan(database, lead_id: int, data: bytes, filename: str, doc_type: str) -> dict[str, Any]:
    """Validate (size, real file type, per-lead limit) and store one passport scan; shared by the CRM and the site form."""
    if not data:
        raise HTTPException(status_code=422, detail="Файл пустой.")
    if len(data) > MAX_DOCUMENT_BYTES:
        raise HTTPException(status_code=413, detail="Файл больше 8 МБ.")
    mime = crm_docs.sniff_mime(data)
    if mime is None:
        raise HTTPException(status_code=415, detail="Поддерживаются JPG, PNG, WEBP, HEIC и PDF до 8 МБ.")
    if doc_type not in crm_docs.DOC_TYPES:
        raise HTTPException(status_code=422, detail="Неизвестный тип документа.")
    if database.count_lead_documents(lead_id) >= crm_docs.MAX_DOCS_PER_LEAD:
        raise HTTPException(status_code=409, detail=f"Не более {crm_docs.MAX_DOCS_PER_LEAD} файлов на заявку.")
    name = crm_docs.safe_filename(filename, mime)
    doc_id = database.add_lead_document(lead_id, doc_type, name, mime, data)
    return {"id": doc_id, "lead_id": lead_id, "doc_type": doc_type, "filename": name, "mime_type": mime, "size_bytes": len(data)}


def attachment_headers(filename: str, *, inline: bool = False) -> dict[str, str]:
    ascii_name = re.sub(r"[^A-Za-z0-9._-]", "_", filename) or "file"
    disposition = "inline" if inline else "attachment"
    return {"Content-Disposition": f"{disposition}; filename=\"{ascii_name}\"; filename*=UTF-8''{quote(filename)}",
            "X-Content-Type-Options": "nosniff", "Cache-Control": "private, no-store"}


DOCX_MIME = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"


# ── router ───────────────────────────────────────────────────────────────────


def build_admin_router(settings, signer_holder: dict[str, Any]) -> APIRouter:
    """`signer_holder["signer"]` is None while the panel is disabled (no password configured)."""
    router = APIRouter(prefix="/api/admin", tags=["admin"])

    def db(request: Request):
        return request.app.state.db

    def require_admin(request: Request) -> None:
        signer: Optional[AdminSigner] = signer_holder.get("signer")
        if signer is None or not signer.verify(request.cookies.get(ADMIN_COOKIE)):
            raise HTTPException(status_code=401, detail="Authentication required.")
        if request.method not in ("GET", "HEAD", "OPTIONS"):
            origin = request.headers.get("origin")
            if origin and urlsplit(origin).netloc != request.headers.get("host", ""):
                raise HTTPException(status_code=403, detail="Cross-origin request refused.")

    # Auth runs as a dependency, i.e. BEFORE the body is validated: an anonymous caller always gets 401, never a 422.
    guarded = APIRouter(dependencies=[Depends(require_admin)])

    def rate() -> int:
        return pe.usd_kzt(settings.kzt_per_usd)

    @router.post("/login")
    async def login(body: LoginBody, request: Request, response: Response) -> dict[str, Any]:
        client = request_ip(request)
        guard = request.app.state.login_guard
        wait = guard.locked_for(client)
        if wait:        # blocked: even the right password is not looked at until the lock expires
            logger.warning("admin_login_blocked ip=%s retry_in=%ss", client, wait)
            raise HTTPException(status_code=429, headers={"Retry-After": str(wait)},
                                detail=f"Слишком много неудачных попыток входа. Повторите через {max(1, -(-wait // 60))} мин.")
        signer: Optional[AdminSigner] = signer_holder.get("signer")
        password = signer_holder.get("password", "")
        if signer is None or not password:
            raise HTTPException(status_code=503, detail="Admin panel is not configured (set ADMIN_PASSWORD).")
        if not hmac.compare_digest(body.password.encode("utf-8"), password.encode("utf-8")):
            locked = guard.failure(client)
            logger.warning("admin_login_failed ip=%s%s", client, " -> locked" if locked else "")
            raise HTTPException(status_code=401, detail="Wrong password.")
        guard.success(client)
        ttl = settings.admin_session_days * 86_400
        response.set_cookie(ADMIN_COOKIE, signer.issue(ttl), max_age=ttl, httponly=True, samesite="lax",
                            secure=settings.is_production, path="/")
        logger.info("admin_login_ok ip=%s", client)
        return {"status": "ok"}

    @router.post("/logout")
    async def logout(response: Response) -> dict[str, Any]:
        response.delete_cookie(ADMIN_COOKIE, path="/")
        return {"status": "ok"}

    @guarded.get("/me")
    async def me(request: Request) -> dict[str, Any]:
        return {"status": "ok", "authenticated": True}

    # ── leads ────────────────────────────────────────────────────────────────
    def operators_of(request: Request) -> list[dict[str, str]]:
        return crm_docs.load_operators(request.app.state.db.get_settings())

    def one_lead(request: Request, lead_id: int) -> dict[str, Any]:
        row = request.app.state.db.get_lead(lead_id)
        if row is None:
            raise HTTPException(status_code=404, detail="Lead not found.")
        return request.app.state.db._lead_dict(row)

    @guarded.get("/leads")
    async def leads(request: Request) -> dict[str, Any]:
        d = db(request)
        rows = await run_in_threadpool(d.list_leads)
        stats = await run_in_threadpool(d.lead_stats)
        counts = await run_in_threadpool(d.document_counts)
        chats = await run_in_threadpool(d.lead_chat_counts)
        operators = await run_in_threadpool(operators_of, request)
        leads_out = [present_lead(r, rate(), operators, counts.get(int(r["id"]), 0)) for r in rows]
        for item in leads_out:
            item["chat_count"] = chats.get(int(item["id"]), 0)
        return {"stats": stats, "operators": [crm_docs.operator_view(o) for o in operators], "leads": leads_out}

    @guarded.patch("/leads/{lead_id}")
    async def patch_lead(lead_id: int, body: LeadPatch, request: Request) -> dict[str, Any]:
        d = db(request)
        operators = await run_in_threadpool(operators_of, request)
        if body.tour_operator and crm_docs.find_operator(operators, body.tour_operator) is None:
            raise HTTPException(status_code=422, detail="Выберите туроператора из справочника.")
        fields = {name: getattr(body, name) for name in LEAD_EDITABLE if getattr(body, name) is not None}
        if body.tour_operator:
            fields["tour_operator"] = crm_docs.find_operator(operators, body.tour_operator)["name"]
        tourists = None if body.tourists is None else crm_docs.tourists_to_json(body.tourists)
        row = await run_in_threadpool(lambda: d.update_lead(lead_id, tourists=tourists, **fields))
        if row is None:
            raise HTTPException(status_code=404, detail="Lead not found.")
        count = await run_in_threadpool(d.count_lead_documents, lead_id)
        return {"status": "ok", "lead": present_lead(row, rate(), operators, count), "stats": await run_in_threadpool(d.lead_stats)}

    @guarded.delete("/leads/{lead_id}")
    async def delete_lead(lead_id: int, request: Request) -> dict[str, Any]:
        if not await run_in_threadpool(db(request).delete_lead, lead_id):
            raise HTTPException(status_code=404, detail="Lead not found.")
        return {"status": "ok", "stats": await run_in_threadpool(db(request).lead_stats)}

    # ── AI chat history ──────────────────────────────────────────────────────
    def chat_view(rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        return [{"id": r["id"], "role": r["role"], "content": r["content"], "created_at": r["created_at"],
                 "state": (r.get("meta") or {}).get("state"), "hotels": (r.get("meta") or {}).get("hotels") or []} for r in rows]

    @guarded.get("/leads/{lead_id}/chat")
    async def lead_chat(lead_id: int, request: Request) -> dict[str, Any]:
        await run_in_threadpool(one_lead, request, lead_id)
        rows = await run_in_threadpool(db(request).lead_chat, lead_id)
        return {"lead_id": lead_id, "count": len(rows), "messages": chat_view(rows)}

    @guarded.get("/sessions")
    async def chat_sessions(request: Request, filter: str = "all", q: str = "") -> dict[str, Any]:
        with_lead = {"with_lead": True, "without_lead": False}.get(filter)
        rows = await run_in_threadpool(lambda: db(request).chat_sessions(with_lead=with_lead, query=q[:100]))
        return {"sessions": rows, "count": len(rows)}

    @guarded.get("/sessions/{session_id}/chat")
    async def session_chat(session_id: str, request: Request) -> dict[str, Any]:
        rows = await run_in_threadpool(db(request).session_chat, session_id)
        if not rows:
            raise HTTPException(status_code=404, detail="Dialogue not found.")
        lead_id = next((r["lead_id"] for r in rows if r.get("lead_id") is not None), None)
        return {"session_id": session_id, "lead_id": lead_id, "count": len(rows), "messages": chat_view(rows)}

    @guarded.delete("/sessions/{session_id}")
    async def delete_session_chat(session_id: str, request: Request) -> dict[str, Any]:
        deleted = await run_in_threadpool(db(request).delete_chat_session, session_id)
        if not deleted:
            raise HTTPException(status_code=404, detail="Dialogue not found.")
        logger.info("admin_chat_deleted messages=%s", deleted)
        return {"status": "ok", "deleted": deleted}

    # ── agent cabinet: passport scans, ZIP, contract ─────────────────────────
    @guarded.get("/leads/{lead_id}/documents")
    async def list_documents(lead_id: int, request: Request) -> dict[str, Any]:
        await run_in_threadpool(one_lead, request, lead_id)
        return {"documents": await run_in_threadpool(db(request).list_lead_documents, lead_id)}

    @guarded.post("/leads/{lead_id}/documents")
    async def upload_document(lead_id: int, request: Request, filename: str = "scan", doc_type: str = "passport") -> dict[str, Any]:
        """Raw file in the request body (`?filename=…&doc_type=passport|other`); the type is read from the bytes themselves."""
        await run_in_threadpool(one_lead, request, lead_id)
        data = await request.body()
        meta = await run_in_threadpool(save_scan, db(request), lead_id, data, filename, doc_type)
        logger.info("admin_document_added lead_id=%s doc_id=%s size=%s", lead_id, meta["id"], meta["size_bytes"])
        return {"status": "ok", "document": meta}

    @guarded.get("/leads/{lead_id}/documents/{doc_id}")
    async def download_document(lead_id: int, doc_id: int, request: Request, download: bool = False) -> RawResponse:
        doc = await run_in_threadpool(db(request).get_lead_document, lead_id, doc_id)
        if doc is None:
            raise HTTPException(status_code=404, detail="Document not found.")
        return RawResponse(content=doc["file_bytes"], media_type=doc["mime_type"],
                           headers=attachment_headers(doc["filename"], inline=not download and doc["mime_type"] != "image/heic"))

    @guarded.delete("/leads/{lead_id}/documents/{doc_id}")
    async def delete_document(lead_id: int, doc_id: int, request: Request) -> dict[str, Any]:
        if not await run_in_threadpool(db(request).delete_lead_document, lead_id, doc_id):
            raise HTTPException(status_code=404, detail="Document not found.")
        return {"status": "ok", "documents_count": await run_in_threadpool(db(request).count_lead_documents, lead_id)}

    @guarded.get("/leads/{lead_id}/export-zip")
    async def export_zip(lead_id: int, request: Request) -> RawResponse:
        lead = await run_in_threadpool(one_lead, request, lead_id)
        documents = await run_in_threadpool(db(request).all_lead_documents, lead_id)
        operators = await run_in_threadpool(operators_of, request)
        presented = present_lead(lead, rate(), operators, len(documents))
        data = await run_in_threadpool(crm_docs.build_export_zip, presented, documents)
        return RawResponse(content=data, media_type="application/zip",
                           headers=attachment_headers(f"passports_{lead.get('contract_number') or lead_id}.zip"))

    @guarded.get("/leads/{lead_id}/contract.docx")
    async def contract_docx(lead_id: int, request: Request) -> RawResponse:
        lead = await run_in_threadpool(one_lead, request, lead_id)
        stored = await run_in_threadpool(db(request).get_settings)
        operators = crm_docs.load_operators(stored)
        presented = present_lead(lead, rate(), operators)
        operator = crm_docs.find_operator(operators, lead.get("tour_operator") or "")
        data = await run_in_threadpool(crm_docs.build_contract_docx, presented, operator, crm_docs.load_agency(stored),
                                       request.app.state.today())
        logger.info("admin_contract_generated lead_id=%s operator=%s", lead_id, (operator or {}).get("name", "-"))
        return RawResponse(content=data, media_type=DOCX_MIME,
                           headers=attachment_headers(f"Dogovor_{lead.get('contract_number') or lead_id}.docx"))

    # ── directories: tour operators + agency requisites ──────────────────────
    @guarded.get("/operators")
    async def get_operators(request: Request) -> dict[str, Any]:
        return {"operators": [crm_docs.operator_view(o) for o in await run_in_threadpool(operators_of, request)]}

    @guarded.put("/operators")
    async def put_operators(body: crm_docs.OperatorDirectory, request: Request) -> dict[str, Any]:
        value = json.dumps([o.model_dump() for o in body.operators], ensure_ascii=False)
        await run_in_threadpool(db(request).set_settings, {crm_docs.OPERATORS_KEY: value})
        logger.info("admin_operators_updated count=%s", len(body.operators))
        return {"status": "ok", "operators": [crm_docs.operator_view(o.model_dump()) for o in body.operators]}

    @guarded.get("/agency")
    async def get_agency(request: Request) -> dict[str, Any]:
        stored = await run_in_threadpool(db(request).get_settings)
        return {"agency": crm_docs.load_agency(stored)}

    @guarded.put("/agency")
    async def put_agency(body: crm_docs.Agency, request: Request) -> dict[str, Any]:
        await run_in_threadpool(db(request).set_settings, {crm_docs.AGENCY_KEY: json.dumps(body.model_dump(), ensure_ascii=False)})
        logger.info("admin_agency_updated")
        return {"status": "ok", "agency": body.model_dump()}

    # ── exchange rates ───────────────────────────────────────────────────────
    def rates_payload(request: Request) -> dict[str, Any]:
        fx = request.app.state.fx
        snap = fx.snapshot
        nbk_usd, nbk_eur = pe.nbk_rates()
        manual_usd = pe._RATE_OVERRIDES["USD_KZT"] or settings.kzt_per_usd
        manual_eur = pe._RATE_OVERRIDES["EUR_KZT"] or round(manual_usd * pe.DEFAULT_EUR_PER_USD)
        return {
            # manual rates (what "manual" mode would use)
            "usd_kzt": manual_usd, "eur_kzt": manual_eur, "usd_kzt_default": settings.kzt_per_usd,
            # automatic mode
            "fx_mode": pe.fx_mode(), "fx_spread_kzt": pe.fx_spread(),
            "nbk_usd_kzt": None if nbk_usd is None else round(nbk_usd, 2),
            "nbk_eur_kzt": None if nbk_eur is None else round(nbk_eur, 2),
            "fx_updated_at": None if snap is None else datetime.fromtimestamp(snap.fetched_at, timezone.utc).isoformat(timespec="seconds"),
            "fx_source": None if snap is None else snap.source, "fx_rate_date": None if snap is None else snap.rate_date,
            "fx_sync_enabled": settings.fx_sync_enabled, "fx_error": fx.last_error,
            # what the site actually uses right now
            "effective_usd_kzt": pe.usd_kzt(settings.kzt_per_usd), "effective_eur_kzt": pe.eur_kzt(settings.kzt_per_usd),
        }

    @guarded.get("/settings")
    async def get_settings(request: Request) -> dict[str, Any]:
        return rates_payload(request)

    @guarded.patch("/settings")
    async def patch_settings(body: SettingsPatch, request: Request) -> dict[str, Any]:
        values = {RATE_KEYS[k]: v for k, v in body.model_dump(exclude_none=True).items()}
        await run_in_threadpool(db(request).set_settings, values)
        stored = await run_in_threadpool(db(request).get_settings)
        load_rates_into_engine(stored)            # applied instantly to every new quote
        request.app.state.hybrid.cache.clear()    # cached provider answers were converted with the old rate
        logger.info("admin_rates_updated %s", values)
        return rates_payload(request)

    @guarded.post("/settings/sync-nbk")
    async def sync_nbk(request: Request) -> Any:
        """Fetch the official rates right now (ignores the 6 h cache)."""
        try:
            await sync_fx_rates(request.app, force=True)
        except FxUnavailable as exc:
            logger.warning("admin_fx_sync_failed %s", exc)
            return JSONResponse(status_code=502, content={
                "status": "error", "message": "Не удалось получить курс: Нацбанк РК и резервный источник недоступны. Действует последний сохранённый курс.",
                **rates_payload(request)})
        logger.info("admin_fx_synced")
        return rates_payload(request)

    # ── hotel price list ─────────────────────────────────────────────────────
    @guarded.get("/hotels")
    async def hotels(request: Request) -> dict[str, Any]:
        catalog: list[Hotel] = request.app.state.pipeline.optimizer.catalog
        items = sorted(catalog, key=lambda h: (h.country, h.name))
        return {"rate_usd_kzt": rate(), "hotels": [present_hotel(h, rate()) for h in items]}

    @guarded.patch("/hotels/{hotel_id}")
    async def patch_hotel(hotel_id: str, body: HotelPatch, request: Request) -> dict[str, Any]:
        catalog: list[Hotel] = request.app.state.pipeline.optimizer.catalog
        index = next((i for i, h in enumerate(catalog) if h.id == hotel_id), None)
        if index is None:
            raise HTTPException(status_code=404, detail="Hotel not found.")
        updated = apply_hotel_patch(catalog[index], body, rate())
        await run_in_threadpool(db(request).save_hotel, updated)
        catalog[index] = updated    # the optimizer and the local provider share this list: the next search sees it
        logger.info("admin_hotel_updated id=%s", hotel_id)
        return {"status": "ok", "hotel": present_hotel(updated, rate())}

    router.include_router(guarded)
    return router
