"""Manager CRM (`/admin`, `/api/admin/*`): leads, statuses, notes, exchange rates and the hotel price list.

Auth is a single manager password (`ADMIN_PASSWORD`) exchanged for a signed HttpOnly cookie (30 days). Every
endpoint except `/login` answers 401 without it. State-changing requests also refuse a foreign `Origin`."""

from __future__ import annotations

import hmac
import logging
from datetime import date
from typing import Any, Literal, Optional
from urllib.parse import quote, urlsplit

from fastapi import APIRouter, Depends, HTTPException, Request, Response
from pydantic import BaseModel, ConfigDict, Field, model_validator
from starlette.concurrency import run_in_threadpool

import pricing_engine as pe
from catalog import MEAL_LABELS
from db import LEAD_STATUSES
from schemas import Amenity, Hotel
from security import ADMIN_COOKIE, AdminSigner

logger = logging.getLogger("altolite_ai.admin")

LeadStatus = Literal["new", "in_progress", "booked", "rejected"]
RATE_KEYS = {"usd_kzt": "USD_KZT", "eur_kzt": "EUR_KZT"}
NOT_FIRST_LINE_BEACH_M = 150  # distance used when the manager clears the "first line" flag


class LoginBody(BaseModel):
    model_config = ConfigDict(extra="forbid")
    password: str = Field(max_length=200)


class LeadPatch(BaseModel):
    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)
    status: Optional[LeadStatus] = None
    manager_note: Optional[str] = Field(default=None, max_length=2000)

    @model_validator(mode="after")
    def _something(self) -> "LeadPatch":
        if self.status is None and self.manager_note is None:
            raise ValueError("provide status and/or manager_note")
        return self


class SettingsPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    usd_kzt: Optional[int] = Field(default=None, ge=50, le=5_000)
    eur_kzt: Optional[int] = Field(default=None, ge=50, le=5_000)

    @model_validator(mode="after")
    def _something(self) -> "SettingsPatch":
        if self.usd_kzt is None and self.eur_kzt is None:
            raise ValueError("provide usd_kzt and/or eur_kzt")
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
    """International digits for wa.me: Kazakhstan numbers typed as 8… or without a country code become 7…"""
    digits = "".join(ch for ch in phone_digits if ch.isdigit())
    if len(digits) == 11 and digits.startswith("8"):
        return "7" + digits[1:]
    if len(digits) == 10:
        return "7" + digits
    return digits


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
        f"Здравствуйте, {lead['client_name']}! Это Altolite AI. Вы оставили заявку на тур: {lead['hotel_name']} "
        f"({lead['destination']}), {_ru_date(lead['check_in'])} – {_ru_date(lead['check_out'])}, {lead['nights']} ноч., "
        f"{lead['adults']} взр.{kids}, вылет из города {lead['departure_city']}, питание: {meal}. "
        f"Ориентировочная стоимость пакета — {total} ₸. Подскажите, удобно ли сейчас обсудить детали и подтвердить тариф?"
    )
    return f"https://wa.me/{whatsapp_digits(lead.get('phone_digits') or '')}?text={quote(text, safe='')}"


def present_lead(lead: dict[str, Any], rate: int) -> dict[str, Any]:
    grade = lead.get("lead_grade") or "warm"
    out = {k: lead.get(k) for k in (
        "id", "created_at", "created_ts", "updated_at", "client_name", "phone", "phone_digits", "hotel_id", "hotel_name",
        "destination", "departure_city", "check_in", "check_out", "nights", "adults", "children", "children_ages",
        "meal_plan", "room_name", "flight_info", "hotel_price_kzt", "meal_price_kzt", "flight_price_kzt",
        "total_price_kzt", "total_price_usd", "comment", "status", "manager_note", "has_valid_passports",
        "passport_notes", "notification_status",
    )}
    out.update(
        lead_grade=grade,
        meal_label=MEAL_LABELS.get(lead.get("meal_plan", ""), ("", lead.get("meal_plan", "")))[1],
        passport_warning=lead.get("has_valid_passports") is False,   # a passport valid for < 6 months after the return
        whatsapp_url=whatsapp_url(lead),
    )
    return out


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
    def num(key: str) -> Optional[int]:
        try:
            return int(stored[key]) if key in stored else None
        except ValueError:
            return None

    pe.set_rates(num("USD_KZT"), num("EUR_KZT"))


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
        client = request.client.host if request.client else "unknown"
        allowed, retry_after = request.app.state.limiters["admin_login"].check(client)
        if not allowed:
            raise HTTPException(status_code=429, detail="Too many attempts. Try again later.",
                                headers={"Retry-After": str(retry_after)})
        signer: Optional[AdminSigner] = signer_holder.get("signer")
        password = signer_holder.get("password", "")
        if signer is None or not password:
            raise HTTPException(status_code=503, detail="Admin panel is not configured (set ADMIN_PASSWORD).")
        if not hmac.compare_digest(body.password.encode("utf-8"), password.encode("utf-8")):
            logger.warning("admin_login_failed ip=%s", client)
            raise HTTPException(status_code=401, detail="Wrong password.")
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
    @guarded.get("/leads")
    async def leads(request: Request) -> dict[str, Any]:
        rows = await run_in_threadpool(db(request).list_leads)
        stats = await run_in_threadpool(db(request).lead_stats)
        return {"stats": stats, "leads": [present_lead(r, rate()) for r in rows]}

    @guarded.patch("/leads/{lead_id}")
    async def patch_lead(lead_id: int, body: LeadPatch, request: Request) -> dict[str, Any]:
        row = await run_in_threadpool(lambda: db(request).update_lead(lead_id, status=body.status, manager_note=body.manager_note))
        if row is None:
            raise HTTPException(status_code=404, detail="Lead not found.")
        return {"status": "ok", "lead": present_lead(row, rate()), "stats": await run_in_threadpool(db(request).lead_stats)}

    @guarded.delete("/leads/{lead_id}")
    async def delete_lead(lead_id: int, request: Request) -> dict[str, Any]:
        if not await run_in_threadpool(db(request).delete_lead, lead_id):
            raise HTTPException(status_code=404, detail="Lead not found.")
        return {"status": "ok", "stats": await run_in_threadpool(db(request).lead_stats)}

    # ── exchange rates ───────────────────────────────────────────────────────
    def rates_payload() -> dict[str, Any]:
        return {"usd_kzt": pe.usd_kzt(settings.kzt_per_usd), "eur_kzt": pe.eur_kzt(settings.kzt_per_usd),
                "usd_kzt_default": settings.kzt_per_usd}

    @guarded.get("/settings")
    async def get_settings(request: Request) -> dict[str, Any]:
        return rates_payload()

    @guarded.patch("/settings")
    async def patch_settings(body: SettingsPatch, request: Request) -> dict[str, Any]:
        values = {RATE_KEYS[k]: v for k, v in body.model_dump(exclude_none=True).items()}
        await run_in_threadpool(db(request).set_settings, values)
        stored = await run_in_threadpool(db(request).get_settings)
        load_rates_into_engine(stored)            # applied instantly to every new quote
        request.app.state.hybrid.cache.clear()    # cached provider answers were converted with the old rate
        logger.info("admin_rates_updated %s", values)
        return rates_payload()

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
