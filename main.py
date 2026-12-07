"""Lanvek AI — FastAPI application (app factory, lifespan, routes)."""

from __future__ import annotations

import asyncio
import logging
import re
import secrets
import time
import weakref
from contextlib import asynccontextmanager
from datetime import date, timedelta
from pathlib import Path
from typing import Annotated, Any, Optional

import httpx
from fastapi import BackgroundTasks, FastAPI, HTTPException, Query, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
from starlette.concurrency import run_in_threadpool
from starlette.exceptions import HTTPException as StarletteHTTPException

import notifications
from validators import phone_digits
import crm_docs
import pricing_engine as pe
import site_pages
from admin import build_admin_router, load_rates_into_engine, save_scan, sync_fx_rates
from agents import advisor
from agents import messages as msg
from agents.critic import PydanticCriticAndValidatorAgent
from agents.extractor import IntentAndSlotExtractorAgent
from agents.llm import LLMClient, providers_from_settings
from agents.optimizer import RouteAndBudgetOptimizerAgent
from agents.orchestrator import AltolitePipeline
from catalog import build_catalog
from config import Settings, get_settings
from db import MAX_DOCUMENT_BYTES, Database
from flight_service import FlightSearchError, FlightService
from providers import HybridSearchService, LiveFares, build_hybrid_service
from providers.fx_rates import FxRateService, FxSnapshot, FxUnavailable
from providers.hotels_live import HotellookCacheProvider, HybridHotelService
from crm_docs import TouristsSubmission
from schemas import (
    DEPARTURE_CITIES,
    SUPPORTED_COUNTRIES,
    ChatRequest,
    FlightInfo,
    FlightSearchParams,
    Lang,
    LeadCreateRequest,
    compute_lead_grade,
    PipelineMeta,
    RepriceRequest,
    RepriceResponse,
    RoomPrice,
    SessionState,
    AltoliteItineraryResponse,
)
from security import (
    SESSION_COOKIE,
    AdminSigner,
    BodySizeLimitMiddleware,
    LoginGuard,
    RateLimiter,
    request_ip,
    SecurityHeadersMiddleware,
    SessionSigner,
    mask_name,
    mask_phone,
)

logger = logging.getLogger("altolite_ai.api")
BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"


def configure_logging() -> None:
    if not logging.getLogger().handlers:
        logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s %(message)s")
    # httpx logs full request URLs at INFO; the Telegram URL embeds the bot token.
    logging.getLogger("httpx").setLevel(logging.WARNING)
    logging.getLogger("httpcore").setLevel(logging.WARNING)


def _client_ip(request: Request) -> str:
    return request_ip(request)      # real client behind Cloudflare/Render; X-Forwarded-For cannot be spoofed from the left


def _enforce(request: Request, limiter: str, key: str) -> None:
    allowed, retry_after = request.app.state.limiters[limiter].check(key)
    if not allowed:
        raise HTTPException(status_code=429, detail="Too many requests. Please slow down.",
                            headers={"Retry-After": str(retry_after)})


async def keep_alive_loop(http: httpx.AsyncClient, base_url: str, interval_s: float) -> None:
    """Ping our own /health on a timer so a free-tier host does not put the instance to sleep. Errors stay silent."""
    url = f"{base_url}/health"
    while True:
        await asyncio.sleep(interval_s)
        try:
            await http.get(url, timeout=5.0)
        except asyncio.CancelledError:
            raise
        except Exception as exc:  # a failed ping must never touch the app
            logger.debug("keep_alive_failed error=%s", type(exc).__name__)


def create_app(
    settings: Optional[Settings] = None,
    *,
    http_client: Optional[httpx.AsyncClient] = None,
    llm_client: Optional[LLMClient] = None,
) -> FastAPI:
    settings = settings or get_settings()
    configure_logging()
    secret = settings.resolve_secret()

    @asynccontextmanager
    async def lifespan(app: FastAPI):
        db = Database(settings.database_target)
        await run_in_threadpool(db.migrate)
        seeded = await run_in_threadpool(db.seed_hotels, build_catalog())
        if seeded:
            logger.info("catalog_seeded hotels=%d", seeded)
        hotels = await run_in_threadpool(db.load_hotels)
        stored_settings = await run_in_threadpool(db.get_settings)
        load_rates_into_engine(stored_settings)   # manager's rates and the last official rate survive restarts
        http = http_client or httpx.AsyncClient()
        fx = FxRateService(http, nbk_url=settings.fx_nbk_url, fallback_url=settings.fx_fallback_url,
                           timeout_s=settings.fx_timeout_s, ttl_s=settings.fx_ttl_s)
        fx.restore(FxSnapshot.from_settings(stored_settings))
        app.state.fx = fx
        llm = llm_client or LLMClient(providers_from_settings(settings), http=http, timeout_s=settings.llm_timeout_s)
        app.state.db = db
        app.state.http = http
        app.state.flights = FlightService(settings, http)
        hybrid = build_hybrid_service(settings, http=http, flight_service=app.state.flights, hotels=hotels)
        app.state.hybrid = hybrid
        hotel_live = None
        if settings.hotels_live_active:
            hotel_live = HybridHotelService(
                HotellookCacheProvider(settings.travelpayouts_token, settings.travelpayouts_marker,
                                       base_url=settings.hotels_live_base_url, http=http,
                                       timeout_s=settings.hotels_live_timeout_s, kzt_per_usd=settings.kzt_per_usd),
                ttl_s=settings.hotels_live_ttl_s, timeout_s=settings.hotels_live_timeout_s)
        app.state.hotel_live = hotel_live
        app.state.pipeline = AltolitePipeline(
            IntentAndSlotExtractorAgent(llm, kzt_per_usd=settings.kzt_per_usd),
            RouteAndBudgetOptimizerAgent(hotels, settings.kzt_per_usd, hybrid=hybrid, hotel_live=hotel_live),
            PydanticCriticAndValidatorAgent(settings.kzt_per_usd),
            deadline_s=settings.pipeline_deadline_s,
        )
        logger.info("startup environment=%s hotels=%d llm=%s live_flights=%s", settings.environment, len(hotels),
                    [p.name for p in llm.providers] or "rules-only",
                    [p.name for p in hybrid.registry.flight_providers()] or "indicative-only")
        logger.info("live_hotels=%s", "hotellook" if hotel_live else "catalog-only")
        logger.info("database backend=%s", db.backend)

        async def cleanup_loop() -> None:
            while True:
                try:
                    removed = await run_in_threadpool(db.purge_expired_sessions)
                    for limiter in (*app.state.limiters.values(), app.state.login_guard, app.state.token_guard):
                        limiter.prune()
                    if removed:
                        logger.info("sessions_purged count=%d", removed)
                except Exception as exc:  # keep the janitor alive
                    logger.warning("cleanup_failed error=%s", type(exc).__name__)
                await asyncio.sleep(settings.session_cleanup_interval_s)

        async def fx_loop() -> None:
            """Refresh the official rate when the stored one is older than the cache TTL; never blocks startup."""
            while True:
                try:
                    if await sync_fx_rates(app):
                        logger.info("fx_rates_synced")
                except FxUnavailable:
                    pass   # already logged; the last stored rate stays in force
                except Exception as exc:  # keep the loop alive
                    logger.warning("fx_sync_error error=%s", type(exc).__name__)
                await asyncio.sleep(1800)

        task = asyncio.create_task(cleanup_loop())
        fx_task = asyncio.create_task(fx_loop()) if settings.fx_sync_enabled else None
        keep_alive_task = (asyncio.create_task(keep_alive_loop(http, settings.keep_alive_target, settings.keep_alive_interval_s))
                           if settings.keep_alive_target else None)
        if keep_alive_task:
            logger.info("keep_alive interval_s=%d", settings.keep_alive_interval_s)
        try:
            yield
        finally:
            for running in (task, fx_task, keep_alive_task):
                if running:
                    running.cancel()
            await asyncio.gather(*(x for x in (task, fx_task, keep_alive_task) if x), return_exceptions=True)
            await llm.aclose()
            await app.state.flights.aclose()
            await hybrid.registry.aclose()
            if app.state.hotel_live is not None:
                await app.state.hotel_live.provider.aclose()
            if http_client is None:
                await http.aclose()
            await run_in_threadpool(db.close)

    docs = {} if not settings.is_production else {"docs_url": None, "redoc_url": None, "openapi_url": None}
    app = FastAPI(title=settings.app_name, version="3.0.0", lifespan=lifespan, **docs)
    app.state.settings = settings
    app.state.signer = SessionSigner(secret)
    app.state.today = date.today  # overridable in tests
    app.state.session_locks = weakref.WeakValueDictionary()
    app.state.limiters = {
        "chat": RateLimiter(settings.chat_rate_limit, settings.chat_rate_window_s),
        "chat_session": RateLimiter(settings.chat_rate_limit, settings.chat_rate_window_s),
        "leads": RateLimiter(settings.lead_rate_limit, settings.lead_rate_window_s),
        "api": RateLimiter(settings.api_rate_limit, settings.api_rate_window_s),
        "uploads": RateLimiter(settings.upload_rate_limit, settings.upload_rate_window_s),
        "passports": RateLimiter(settings.passport_rate_limit, settings.passport_rate_window_s),
    }
    app.state.login_guard = LoginGuard(settings.admin_login_max_failures, settings.admin_login_lock_s)
    app.state.token_guard = LoginGuard(settings.upload_token_max_failures, 900)
    admin_password = settings.resolve_admin_password()
    admin_holder: dict[str, Any] = {"password": admin_password,
                                    "signer": AdminSigner(secret, admin_password) if admin_password else None}
    app.include_router(build_admin_router(settings, admin_holder))

    # Middleware: last added = outermost.
    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.origins,
        allow_credentials=True,
        allow_methods=["GET", "POST", "PATCH", "PUT", "DELETE", "OPTIONS"],
        allow_headers=["Content-Type", "X-Upload-Token"],
    )
    app.add_middleware(BodySizeLimitMiddleware, max_bytes=settings.max_body_bytes,
                       path_limits=((re.compile(r"^/api/(admin/)?leads/\d+/documents$"), MAX_DOCUMENT_BYTES + 4096),))
    app.add_middleware(SecurityHeadersMiddleware, production=settings.is_production, frame_ancestors=settings.frame_ancestors)
    app.mount("/static", StaticFiles(directory=STATIC_DIR), name="static")

    # ── error handling ───────────────────────────────────────────────────────
    @app.exception_handler(RequestValidationError)
    async def validation_handler(request: Request, exc: RequestValidationError) -> JSONResponse:
        errors = [
            {"field": ".".join(str(p) for p in err["loc"][1:]) or str(err["loc"][-1]),
             "message": str(err["msg"]).removeprefix("Value error, ")}
            for err in exc.errors()
        ]
        return JSONResponse(status_code=422, content={"status": "error", "message": "Please review your input.", "errors": errors})

    @app.exception_handler(StarletteHTTPException)
    async def http_handler(request: Request, exc: StarletteHTTPException) -> JSONResponse:
        return JSONResponse(status_code=exc.status_code, content={"status": "error", "message": str(exc.detail)},
                            headers=getattr(exc, "headers", None))

    @app.exception_handler(Exception)
    async def unhandled_handler(request: Request, exc: Exception) -> JSONResponse:
        logger.exception("unhandled_error path=%s", request.url.path)
        return JSONResponse(status_code=500, content={"status": "error", "message": "Internal server error."})

    # ── helpers ──────────────────────────────────────────────────────────────
    def usd_rate() -> int:
        return pe.usd_kzt(settings.kzt_per_usd)

    def today() -> date:
        return app.state.today()

    def session_id_for(request: Request) -> tuple[str, bool]:
        """Return (session_id, is_new). Invalid / foreign cookies yield a brand-new isolated session."""
        sid = app.state.signer.verify(request.cookies.get(SESSION_COOKIE))
        if sid:
            return sid, False
        return SessionSigner.new_session_id(), True

    def attach_cookie(response: Response, sid: str) -> None:
        response.set_cookie(
            SESSION_COOKIE, app.state.signer.sign(sid), max_age=settings.session_ttl_hours * 3600,
            httponly=True, samesite=settings.cookie_samesite,
            secure=settings.is_production or settings.cookie_samesite == "none", path="/",
        )

    def session_lock(sid: str) -> asyncio.Lock:
        lock = app.state.session_locks.get(sid)
        if lock is None:
            lock = asyncio.Lock()
            app.state.session_locks[sid] = lock
        return lock

    # ── pages & meta ─────────────────────────────────────────────────────────
    base_url = (settings.base_url.strip() or site_pages.CANONICAL_HOST).rstrip("/")

    @app.api_route("/", methods=["GET", "HEAD"], include_in_schema=False)
    async def index() -> HTMLResponse:
        html = (STATIC_DIR / "index.html").read_text(encoding="utf-8")
        page = site_pages.render_index(html, base_url, settings.google_site_verification)
        return HTMLResponse(page, headers={"Cache-Control": "no-cache"})

    def _legal(kind: str):
        async def page(lang: Optional[str] = Query(default=None, max_length=8)) -> HTMLResponse:
            chosen = site_pages.normalize_lang(lang) or site_pages.lc.DEFAULT_LANG
            return HTMLResponse(site_pages.render_legal_page(kind, chosen, base_url), headers={"Cache-Control": "public, max-age=300"})
        return page

    app.add_api_route("/privacy", _legal("privacy"), methods=["GET", "HEAD"], include_in_schema=False)
    app.add_api_route("/terms", _legal("terms"), methods=["GET", "HEAD"], include_in_schema=False)

    @app.api_route("/robots.txt", methods=["GET", "HEAD"], include_in_schema=False)
    async def robots() -> Response:
        return Response(site_pages.robots_txt(base_url), media_type="text/plain; charset=utf-8", headers={"Cache-Control": "public, max-age=3600"})

    @app.api_route("/sitemap.xml", methods=["GET", "HEAD"], include_in_schema=False)
    async def sitemap() -> Response:
        body = site_pages.sitemap_xml(base_url, site_pages.file_date(STATIC_DIR / "index.html"))
        return Response(body, media_type="application/xml; charset=utf-8", headers={"Cache-Control": "public, max-age=3600"})

    @app.get("/admin", include_in_schema=False)
    async def admin_page() -> FileResponse:
        return FileResponse(STATIC_DIR / "admin.html", headers={"Cache-Control": "no-store", "X-Robots-Tag": "noindex, nofollow"})

    @app.get("/favicon.ico", include_in_schema=False)
    async def favicon() -> FileResponse:
        return FileResponse(STATIC_DIR / "favicon.ico", media_type="image/x-icon", headers={"Cache-Control": "public, max-age=86400"})

    @app.get("/health")
    async def health() -> dict[str, Any]:
        count = await run_in_threadpool(app.state.db.count_hotels)
        return {"status": "ok", "app": settings.app_name, "hotels_total": count}

    @app.head("/health", include_in_schema=False)
    async def health_head() -> Response:
        return Response(status_code=200)      # no database: the cheapest possible answer for uptime monitors

    @app.get("/api/v1/meta")
    async def meta(request: Request) -> dict[str, Any]:
        _enforce(request, "api", _client_ip(request))
        count = await run_in_threadpool(app.state.db.count_hotels)
        return {
            "app_name": settings.app_name,
            "countries": list(SUPPORTED_COUNTRIES),
            "departure_cities": list(DEPARTURE_CITIES),
            "meal_plans": list(pe.ALL_MEAL_PLANS),
            "hotels_total": count,
            "prompts": {lang: msg.seasonal_prompts(lang, today()) for lang in ("ru", "en", "kk")},
        }

    # ── chat ─────────────────────────────────────────────────────────────────
    @app.get("/api/agent/session")
    async def get_session(request: Request, lang: Lang = "ru") -> dict[str, Any]:
        """Read-only restore of the current session (no DB write, no cookie, no LLM call).

        A visitor without a (valid) session cookie, or whose session expired, gets a normal
        200 with an empty payload — never a 404.
        """
        _enforce(request, "api", _client_ip(request))
        sid = app.state.signer.verify(request.cookies.get(SESSION_COOKIE))
        state = await run_in_threadpool(app.state.db.get_session, sid) if sid else None
        if state is None:
            return {"exists": False, "messages": [], "hotels": [], "slots": {}}
        hotels = state.last_hotels if state.last_state == "COMPLETE" else []
        if any(h.check_in < today() for h in hotels):
            hotels = []  # the trip date has passed: do not offer stale prices
        return {
            "exists": True,
            "messages": [m.model_dump() for m in state.messages],
            "hotels": [h.model_dump(mode="json") for h in hotels],
            "slots": state.context.model_dump(mode="json"),
            "state": state.last_state,
            "missing_fields": state.last_missing,
            "lead_comment": advisor.lead_comment(state.context, lang) if hotels else None,
            "prompts": msg.seasonal_prompts(lang, today()),
        }

    @app.post("/api/agent/chat", response_model=AltoliteItineraryResponse)
    async def chat(body: ChatRequest, request: Request, response: Response) -> AltoliteItineraryResponse:
        ip = _client_ip(request)
        _enforce(request, "chat", ip)
        sid, is_new = session_id_for(request)
        _enforce(request, "chat_session", sid)
        async with session_lock(sid):
            state = None if is_new else await run_in_threadpool(app.state.db.get_session, sid)
            expired = state is None and body.had_session
            if expired:
                # The TTL ran out between two messages. Hard reset BEFORE the new message is parsed: nothing of the old
                # conversation (slots, last_suggested_countries, history, the stored transcript key) may reach it.
                if not is_new:
                    await run_in_threadpool(app.state.db.delete_session, sid)
                sid = SessionSigner.new_session_id()
            state = state or SessionState()
            try:
                result, new_state = await app.state.pipeline.handle(
                    state, body.message, lang=body.lang, client_history=() if expired else body.history, today=today()
                )
            except Exception:
                logger.exception("pipeline_failed")
                critic: PydanticCriticAndValidatorAgent = app.state.pipeline.critic
                result = critic.error_response(body.lang, state.context, PipelineMeta(fallback_reason="pipeline_error"), today())
                new_state = state
            result.meta.session_expired = expired
            if new_state is not state or is_new or expired:
                await run_in_threadpool(app.state.db.save_session, sid, new_state, settings.session_ttl_hours * 3600)
        await run_in_threadpool(_log_chat, sid, body, result)
        attach_cookie(response, sid)
        return result

    def _log_chat(sid: str, body: ChatRequest, result: AltoliteItineraryResponse) -> None:
        """Keep the transcript for the manager. A logging failure must never break the guest's chat."""
        try:
            app.state.db.add_chat_messages(sid, [
                ("user", body.message, {"lang": body.lang}),
                ("assistant", result.reply, {
                    "state": result.state, "lang": body.lang, "advisory": list(result.meta.advisory),
                    "hotels": [o.hotel_name for o in result.results[:5]],
                }),
            ])
        except Exception:
            logger.exception("chat_log_failed")

    # ── pricing ──────────────────────────────────────────────────────────────
    async def _live_fares(body: RepriceRequest | LeadCreateRequest) -> Optional[LiveFares]:
        """Same cached live fare the search cards used, so a card, a re-quote and a lead show one price."""
        hybrid: HybridSearchService = app.state.hybrid
        hotel = app.state.pipeline.optimizer.hotel_by_id(body.hotel_id)
        if hotel is None or not hybrid.live_enabled:
            return None
        try:
            return await hybrid.live_fares(
                origin=body.departure_city, country=hotel.country, depart=body.check_in,
                ret=body.check_in + timedelta(days=body.nights), adults=body.adults,
                children_ages=body.children_ages, budget_s=settings.provider_timeout_s,
            )
        except Exception:
            logger.exception("live_fares_failed")
            return None

    async def _live_hotel_rate(body: RepriceRequest | LeadCreateRequest):
        """The live stay price the search card showed (same 30-min cache), or None -> the curated catalog price."""
        service = app.state.hotel_live
        hotel = app.state.pipeline.optimizer.hotel_by_id(body.hotel_id)
        if service is None or hotel is None:
            return None
        try:
            rates = await service.rates_for([hotel], check_in=body.check_in, nights=body.nights, adults=body.adults,
                                            budget_s=settings.hotels_live_timeout_s)
        except Exception:
            logger.exception("live_hotel_rate_failed")
            return None
        return rates.get(hotel.id)

    def _flight_for(body: RepriceRequest | LeadCreateRequest, hotel, price, fares: Optional[LiveFares]):
        if fares is not None:
            return FlightInfo.model_validate(pe.party_flight(
                fares.best, origin=body.departure_city, country=hotel.country, adults=body.adults,
                children_ages=body.children_ages, kzt_per_usd=usd_rate(),
                airport=hotel.airport_code or None).model_dump())
        return pe.build_flight(body.departure_city, hotel.country, price.check_in, price.check_out,
                               body.adults, body.children_ages, usd_rate(), airport=hotel.airport_code or None)

    def _quote(body: RepriceRequest | LeadCreateRequest, fares: Optional[LiveFares] = None, live_rate=None):
        optimizer: RouteAndBudgetOptimizerAgent = app.state.pipeline.optimizer
        hotel = optimizer.hotel_by_id(body.hotel_id)
        if hotel is None:
            raise HTTPException(status_code=404, detail="Unknown hotel_id.")
        if live_rate is not None:
            hotel = pe.apply_live_hotel_rate(hotel, live_rate.price_total_kzt, body.nights, stars=live_rate.stars,
                                             rating=live_rate.rating)
        if body.room_id is not None and body.room_id not in {r.id for r in hotel.rooms}:
            raise HTTPException(status_code=422, detail="Unknown room_id for this hotel.")
        if body.adults + body.children > hotel.max_guests:
            raise HTTPException(status_code=422, detail=f"This hotel accepts at most {hotel.max_guests} guests.")
        price = pe.price_package(
            hotel, origin=body.departure_city, check_in=body.check_in, nights=body.nights, adults=body.adults,
            children_ages=body.children_ages, meal_plan=body.meal_plan, room_id=body.room_id,
            kzt_per_usd=usd_rate(), fare_per_adult_kzt=fares.fare_per_adult_kzt if fares else None,
        )
        return hotel, price

    @app.post("/api/v1/reprice", response_model=RepriceResponse)
    async def reprice(body: RepriceRequest, request: Request) -> RepriceResponse:
        """Exact server-side re-quote after the user changes meal plan, room or date."""
        _enforce(request, "api", _client_ip(request))
        # a date the route does not fly on moves to the nearest real departure day (the card says so)
        asked = body.check_in
        hotel0 = app.state.pipeline.optimizer.hotel_by_id(body.hotel_id)
        if hotel0 is not None:
            snapped = pe.nearest_flight_date(asked, body.departure_city, hotel0.country, hotel0.airport_code or None, today())
            if snapped != asked:
                body = body.model_copy(update={"check_in": snapped})
        fares = await _live_fares(body)
        live_rate = await _live_hotel_rate(body)

        def work() -> RepriceResponse:
            hotel, price = _quote(body, fares, live_rate)
            flight = _flight_for(body, hotel, price, fares)
            fare = fares.fare_per_adult_kzt if fares else None
            rooms = []
            for room in hotel.rooms:
                rq = pe.price_package(
                    hotel, origin=body.departure_city, check_in=body.check_in, nights=body.nights, adults=body.adults,
                    children_ages=body.children_ages, meal_plan=body.meal_plan, room_id=room.id,
                    kzt_per_usd=usd_rate(), fare_per_adult_kzt=fare,
                )
                rooms.append(RoomPrice(id=room.id, price_delta_kzt=rq.total_price_kzt - price.total_price_kzt,
                                       total_price_kzt=rq.total_price_kzt))
            flex = pe.flexible_dates(hotel, price, origin=body.departure_city, kzt_per_usd=usd_rate(), today=today(),
                                     selected_fare=fare, fare_by_date=fares.by_date if fares else None)
            return RepriceResponse(price=price, flight=flight, flexible_dates=flex, rooms=rooms,
                                   meal_totals=pe.meal_totals(hotel, price),
                                   date_adjusted_from=asked if price.check_in != asked else None)

        return await run_in_threadpool(work)

    # ── flights ──────────────────────────────────────────────────────────────
    @app.get("/api/flights/search")
    async def flights(params: Annotated[FlightSearchParams, Query()], request: Request) -> dict[str, Any]:
        _enforce(request, "api", _client_ip(request))
        try:
            result = await app.state.flights.search(params)
        except FlightSearchError as exc:
            raise HTTPException(status_code=422, detail=str(exc)) from exc
        return jsonable_encoder(result)

    # ── leads ────────────────────────────────────────────────────────────────
    async def _notify(lead_id: int, lead: dict[str, Any]) -> None:
        if not settings.telegram_enabled:
            logger.info("lead_notification status=%s lead_id=%s", notifications.PENDING, lead_id)
            return
        ok = await notifications.send_telegram(
            app.state.http, settings.telegram_bot_token, settings.telegram_chat_id, notifications.format_lead_message(lead)
        )
        await run_in_threadpool(app.state.db.set_lead_notification, lead_id, notifications.SENT if ok else notifications.FAILED)
        logger.info("lead_notification status=%s lead_id=%s", "sent" if ok else "failed", lead_id)

    @app.post("/api/leads")
    async def create_lead(body: LeadCreateRequest, request: Request, response: Response, background: BackgroundTasks) -> dict[str, Any]:
        _enforce(request, "leads", _client_ip(request))
        if body.website and body.website.strip():
            # Honeypot: the field is invisible to people, only a form-filling bot types into it. Answer like a success (so the bot
            # learns nothing and does not adapt) but store nothing and notify nobody.
            logger.warning("lead_honeypot ip=%s", _client_ip(request))
            return {"status": "success", "lead_id": 0, "hotel_name": "", "total_price_kzt": 0, "total_price_usd": 0,
                    "duplicate": False, "upload_token": None, "notification": notifications.PENDING}
        sid = app.state.signer.verify(request.cookies.get(SESSION_COOKIE))
        fares = await _live_fares(body)
        live_rate = await _live_hotel_rate(body)

        def work() -> tuple[int, dict[str, Any], bool]:
            hotel, price = _quote(body, fares, live_rate)
            flight = _flight_for(body, hotel, price, fares)
            room = next((r for r in hotel.rooms if r.id == price.room_id), None)
            if room is None:      # cannot normally happen (price_package falls back to the first room), but never turn it into a 500
                raise HTTPException(status_code=422, detail="Unknown room_id for this hotel.")
            digits = phone_digits(body.phone)            # body.phone is already "+7 708 325 25 20"
            now = int(time.time())
            existing = app.state.db.find_recent_duplicate_lead(digits, hotel.id, body.check_in.isoformat(), now - 600)
            if existing is not None:
                same_session = bool(sid) and existing["session_id"] == sid      # the browser that created it may keep going
                return int(existing["id"]), {"total_price_kzt": existing["total_price_kzt"],
                                             "total_price_usd": existing["total_price_usd"],
                                             "hotel_name": existing["hotel_name"],
                                             "upload_token": existing["upload_token"] if same_session else None}, True
            flight_info = (f"{flight.airline} {flight.flight_number_outbound} {flight.departure_airport}->{flight.arrival_airport} "
                           f"{flight.departure_date} {flight.departure_time}; return {flight.return_date} {flight.return_departure_time}")
            if flight.price_source != "indicative":
                flight_info += " [cached search fare, to be confirmed by a manager]"
            values = {
                "created_ts": now, "client_name": body.client_name, "phone": body.phone, "phone_digits": digits,
                "hotel_id": hotel.id, "hotel_name": hotel.name, "destination": hotel.country_city,
                "departure_city": body.departure_city, "check_in": price.check_in.isoformat(),
                "check_out": price.check_out.isoformat(), "nights": price.nights, "adults": price.adults,
                "children": price.children, "children_ages": price.children_ages, "meal_plan": price.meal_plan,
                "room_id": room.id, "room_name": room.name, "flight_info": flight_info,
                "hotel_price_kzt": price.hotel_price_kzt, "meal_price_kzt": price.meal_price_kzt,
                "flight_price_kzt": price.flight_price_kzt, "total_price_kzt": price.total_price_kzt,
                "total_price_usd": price.total_price_usd, "comment": body.comment, "session_id": sid,
                "consent_accepted_at": time.strftime("%Y-%m-%d %H:%M:%S", time.gmtime(now)),     # body.privacy_consent is True here
                "has_valid_passports": body.has_valid_passports, "passport_notes": body.passport_notes,
                "lead_grade": compute_lead_grade(
                    body.has_valid_passports,
                    slots_complete=all([hotel.id, price.nights, price.adults, price.check_in, body.departure_city]),
                    phone_valid=len(digits) >= 10,
                ),
                # notification-only extras (not stored as columns)
                "country": hotel.country, "resort": hotel.resort, "airline": flight.airline,
                "flight_number": flight.flight_number_outbound, "dep_iata": flight.departure_airport,
                "arr_iata": flight.arrival_airport, "dep_time": flight.departure_time,
                "ret_time": flight.return_departure_time,
            }
            values["upload_token"] = secrets.token_urlsafe(24)
            lead_id = app.state.db.insert_lead(values)
            try:
                app.state.db.link_chat_to_lead(sid, lead_id)
            except Exception:
                logger.exception("chat_link_failed lead_id=%s", lead_id)
            return lead_id, {**values, "id": lead_id}, False

        lead_id, data, duplicate = await run_in_threadpool(work)
        logger.info("lead_created id=%s duplicate=%s name=%s phone=%s hotel=%s total_kzt=%s", lead_id, duplicate,
                    mask_name(body.client_name), mask_phone(body.phone), data.get("hotel_name"), data.get("total_price_kzt"))
        if not duplicate:
            background.add_task(_notify, lead_id, data)
        return {
            "status": "success",
            "lead_id": lead_id,
            "hotel_name": data["hotel_name"],
            "total_price_kzt": data["total_price_kzt"],
            "total_price_usd": data["total_price_usd"],
            "duplicate": duplicate,
            # the secret that lets the client add passport data to THIS lead from the success screen; for a duplicate it is
            # returned only to the browser session that created the lead (anyone else typing the same phone gets none)
            "upload_token": data.get("upload_token"),
            "notification": "queued" if (settings.telegram_enabled and not duplicate) else notifications.PENDING,
        }

    def _lead_for_upload(request: Request, lead_id: int) -> dict[str, Any]:
        """The lead behind a client's upload token. Wrong id and wrong token look identical (no enumeration)."""
        token = request.headers.get("x-upload-token", "")
        ip = _client_ip(request)
        wait = app.state.token_guard.locked_for(ip)
        if wait:        # somebody is guessing ids/tokens: stop answering, even for a correct pair
            raise HTTPException(status_code=429, detail="Too many requests. Please slow down.", headers={"Retry-After": str(wait)})
        if not app.state.db.lead_upload_token_ok(lead_id, token):
            app.state.token_guard.failure(ip)
            raise HTTPException(status_code=404, detail="Заявка не найдена или ссылка устарела.")
        return app.state.db._lead_dict(app.state.db.get_lead(lead_id))

    @app.get("/api/leads/{lead_id}/passport-status")
    async def passport_status(lead_id: int, request: Request) -> dict[str, Any]:
        """Is this upload token still good, and were passport details already sent? (lets the page restore its "fill in passports" entry)"""
        _enforce(request, "uploads", _client_ip(request))
        lead = await run_in_threadpool(_lead_for_upload, request, lead_id)
        guests = int(lead["adults"]) + int(lead["children"])
        docs = await run_in_threadpool(app.state.db.count_lead_documents, lead_id)
        sent = bool(lead.get("tourists") or lead.get("customer_iin") or docs)
        return {"status": "ok", "lead_id": lead_id, "guests": max(1, guests), "passport_data_sent": sent}

    @app.post("/api/leads/{lead_id}/tourists")
    async def submit_tourists(lead_id: int, body: TouristsSubmission, request: Request) -> dict[str, Any]:
        """Optional step after a booking request: the client's IIN and the travellers' passport data (token in `X-Upload-Token`)."""
        _enforce(request, "passports", _client_ip(request))
        lead = await run_in_threadpool(_lead_for_upload, request, lead_id)
        if len(body.tourists) > int(lead["adults"]) + int(lead["children"]):
            raise HTTPException(status_code=422, detail="Туристов не может быть больше, чем гостей в заявке.")
        await run_in_threadpool(app.state.db.set_lead_tourists, lead_id, customer_iin=body.customer_iin,
                                customer_address=body.customer_address, tourists=crm_docs.tourists_to_json(body.tourists) or None)
        logger.info("lead_passport_data id=%s tourists=%s", lead_id, len(body.tourists))
        return {"status": "success", "tourists": len(body.tourists)}

    @app.post("/api/leads/{lead_id}/documents")
    async def upload_passport_scan(lead_id: int, request: Request, filename: str = "scan") -> dict[str, Any]:
        """One scan/photo of a passport as the raw request body (JPG, PNG, WEBP, HEIC or PDF, up to 8 MB)."""
        _enforce(request, "uploads", _client_ip(request))
        await run_in_threadpool(_lead_for_upload, request, lead_id)
        data = await request.body()
        meta = await run_in_threadpool(save_scan, app.state.db, lead_id, data, filename, "passport")
        logger.info("lead_document_added id=%s doc=%s size=%s", lead_id, meta["id"], meta["size_bytes"])
        return {"status": "success", "document": {k: meta[k] for k in ("id", "filename", "size_bytes")},
                "documents_count": await run_in_threadpool(app.state.db.count_lead_documents, lead_id)}

    @app.post("/api/agent/reset")
    async def reset_session(request: Request, response: Response) -> dict[str, str]:
        """Forget the current conversation and start an isolated new session."""
        _enforce(request, "api", _client_ip(request))
        old = app.state.signer.verify(request.cookies.get(SESSION_COOKIE))
        if old:
            await run_in_threadpool(app.state.db.delete_session, old)
        attach_cookie(response, SessionSigner.new_session_id())
        return {"status": "ok"}

    return app


app = create_app()
