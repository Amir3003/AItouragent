"""Agent 2 — RouteAndBudgetOptimizerAgent.

Prices every candidate hotel + flight with the single `pricing_engine`, filters
strictly by the *final* package price, ranks by the user's stated preferences
and rating, and assembles the top-5 cards (with ±3-day flexible dates).
"""

from __future__ import annotations

import asyncio
import logging
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import TYPE_CHECKING, Literal, Optional

from starlette.concurrency import run_in_threadpool

import catalog as catalog_text
import pricing_engine as pe
from schemas import (
    REGION_COUNTRIES,
    Amenity,
    FlightInfo,
    Hotel,
    HotelOption,
    MealPlan,
    RoomQuote,
    country_set,
)

if TYPE_CHECKING:  # pragma: no cover
    from providers.hotels_live import HybridHotelService
    from providers.registry import HybridSearchService, LiveFares
    from providers.schemas import LiveHotelRate

logger = logging.getLogger("altolite_ai.optimizer")

Status = Literal["OK", "BUDGET_MISMATCH", "NO_RESULTS"]
WINTER_MONTHS = (12, 1, 2)


@dataclass(frozen=True)
class SearchCriteria:
    country: str
    origin: str
    check_in: date
    nights: int
    adults: int
    children_ages: tuple[int, ...]
    budget_kzt: int
    city: Optional[str] = None
    budget_min_kzt: int = 0                      # lower bound of a corridor: hotels inside min..max are ranked first
    meal_plan: Optional[MealPlan] = None
    stars_min: Optional[int] = None
    preferences: tuple[str, ...] = ()

    @property
    def guests(self) -> int:
        return self.adults + len(self.children_ages)


@dataclass
class OptimizerResult:
    status: Status
    options: list[HotelOption] = field(default_factory=list)
    min_required_kzt: int = 0
    cheapest_hotel: str = ""
    relaxed: list[str] = field(default_factory=list)
    segments: dict[str, str] = field(default_factory=dict)      # hotel id -> optimal | comfort | premium | extra (no-budget mode)


def _pref_score(hotel: Hotel, prefs: tuple[str, ...], city: Optional[str]) -> int:
    score = 0
    for pref in prefs:
        if pref == "beachfront" and hotel.distance_beach_m == 0:
            score += 1
        elif pref == "private_beach" and Amenity.PRIVATE_BEACH in hotel.amenities:
            score += 1
        elif pref == "sandy_beach" and Amenity.SANDY_BEACH in hotel.amenities:
            score += 1
        elif pref == "kids_club" and Amenity.KIDS_CLUB in hotel.amenities:
            score += 1
        elif pref == "aqua_park" and Amenity.WATERPARK in hotel.amenities:
            score += 1
    if city and city.lower() in hotel.resort.lower():
        score += 1
    return score


class RouteAndBudgetOptimizerAgent:
    def __init__(self, catalog: list[Hotel], kzt_per_usd: int = 500, hybrid: "Optional[HybridSearchService]" = None,
                 hotel_live: "Optional[HybridHotelService]" = None) -> None:
        self.catalog = catalog
        self.hotel_live = hotel_live  # live hotel prices (None / disabled: the curated catalog prices only)
        self._kzt_per_usd = kzt_per_usd
        self.hybrid = hybrid  # live fares (None: indicative tariffs only, exactly the pre-provider behaviour)

    @property
    def kzt_per_usd(self) -> int:
        """Current USD→KZT rate: the manager's value from /admin, else the configured default."""
        return pe.usd_kzt(self._kzt_per_usd)

    def hotel_by_id(self, hotel_id: str) -> Optional[Hotel]:
        return next((h for h in self.catalog if h.id == hotel_id), None)

    # ── light-weight indicative quotes for the consultant (no cards, no live calls) ──
    def cheapest_package(self, c: SearchCriteria) -> Optional[int]:
        """Lowest indicative package price (flight + hotel + meals) for the country, or None without candidates."""
        totals = [self._indicative_total(h, c) for h in self._candidates(c)]
        return min(totals) if totals else None

    def _candidates(self, c: SearchCriteria) -> list[Hotel]:
        """Hotels a search looks at: the country (or region), narrowed to a named city, a coast or the season's best resort."""
        candidates = [h for h in self.catalog if h.country in country_set(c.country) and h.max_guests >= c.guests]
        if c.city and c.country not in REGION_COUNTRIES:
            # a named city (Rome, Prague, Paris, Phu Quoc...): show that city's hotels when it has enough of them; with fewer
            # than three the city only ranks first and the rest of the country fills the list
            in_city = [h for h in candidates if c.city.lower() in h.resort.lower()]
            if len(in_city) >= 3:
                return self._coastal(c, in_city)
        if c.country == "Vietnam" and c.check_in.month in WINTER_MONTHS:
            # a bare "Vietnam" in December-February: the Da Nang coast is cool and rainy, Phu Quoc is in its dry season
            island = [h for h in candidates if "phu quoc" in h.resort.lower()]
            if len(island) >= 3:
                candidates = island
        return self._coastal(c, candidates)

    @staticmethod
    def _coastal(c: SearchCriteria, candidates: list[Hotel]) -> list[Hotel]:
        if c.country in REGION_COUNTRIES and {"beachfront", "sandy_beach", "private_beach"} & set(c.preferences):
            # «в Европу на море»: a region search with a beach wish shows seaside hotels, not city-break ones
            coastal = [h for h in candidates if h.distance_beach_m < 1000]
            if len(coastal) >= 3:
                candidates = coastal
        return candidates

    @staticmethod
    def _on_main_route(hotel: Hotel) -> bool:
        """A live fare is for the country's main airport; a hotel behind another gateway (Iguazú, Phu Quoc) keeps its own tariff."""
        main = pe.FLIGHT_ROUTES.get(hotel.country)
        return not hotel.airport_code or main is None or hotel.airport_code == main[1]

    def quote_total(self, hotel_id: str, c: SearchCriteria) -> Optional[int]:
        hotel = self.hotel_by_id(hotel_id)
        return self._indicative_total(hotel, c) if hotel else None

    def _indicative_total(self, hotel: Hotel, c: SearchCriteria) -> int:
        quote = pe.price_package(
            hotel, origin=c.origin, check_in=c.check_in, nights=c.nights, adults=c.adults,
            children_ages=list(c.children_ages), meal_plan=c.meal_plan or hotel.base_meal, room_id=None,
            kzt_per_usd=self.kzt_per_usd, fare_per_adult_kzt=None,
        )
        return quote.total_price_kzt

    # ── main entries ─────────────────────────────────────────────────────────
    async def arun(self, c: SearchCriteria, today: Optional[date] = None, *, budget_s: Optional[float] = None) -> OptimizerResult:
        """Async entry: fetch the route's live fares once (cache, timeout and circuit breaker inside the hybrid
        service), then price every hotel with the same engine. Any live failure degrades to the indicative run."""
        today = today or date.today()

        async def get_fares():
            if self.hybrid is None or c.country in REGION_COUNTRIES:
                return None      # a region ("Europe") has no single route: every hotel gets its own country's indicative fare
            try:
                return await self.hybrid.live_fares(
                    origin=c.origin, country=c.country, depart=c.check_in, ret=c.check_in + timedelta(days=c.nights),
                    adults=c.adults, children_ages=c.children_ages, budget_s=budget_s,
                )
            except Exception:
                logger.exception("live_fares_failed")
                return None

        async def get_rates():
            if self.hotel_live is None or not self.hotel_live.enabled:
                return {}
            try:
                candidates = self._candidates(c)
                return await self.hotel_live.rates_for(candidates, check_in=c.check_in, nights=c.nights, adults=c.adults,
                                                       budget_s=budget_s)
            except Exception:
                logger.exception("live_hotels_failed")
                return {}

        fares, rates = await asyncio.gather(get_fares(), get_rates())   # both bounded by their own timeouts
        return await run_in_threadpool(self.run, c, today, fares, rates)

    def run(self, c: SearchCriteria, today: Optional[date] = None, fares: "Optional[LiveFares]" = None,
            rates: "Optional[dict[str, LiveHotelRate]]" = None) -> OptimizerResult:
        today = today or date.today()
        rates = rates or {}
        fare = fares.fare_per_adult_kzt if fares else None
        ages = list(c.children_ages)
        candidates = self._candidates(c)
        if not candidates:
            return OptimizerResult("NO_RESULTS")

        priced = []
        for catalog_hotel in candidates:
            live = rates.get(catalog_hotel.id)
            hotel = (pe.apply_live_hotel_rate(catalog_hotel, live.price_total_kzt, c.nights, stars=live.stars, rating=live.rating)
                     if live else catalog_hotel)
            plan: MealPlan = c.meal_plan or hotel.base_meal
            # the guest's date moves to the nearest day the route really flies (Rome: Tue / Thu / Sat)
            depart = pe.nearest_flight_date(c.check_in, c.origin, hotel.country, hotel.airport_code or None, today)
            quote = pe.price_package(
                hotel, origin=c.origin, check_in=depart, nights=c.nights, adults=c.adults,
                children_ages=ages, meal_plan=plan, room_id=None, kzt_per_usd=self.kzt_per_usd,
                fare_per_adult_kzt=fare if self._on_main_route(hotel) else None,
            )
            priced.append((hotel, quote))

        if c.budget_kzt <= 0:
            return self._segment_result(priced, c, today, fares, rates)

        within = [(h, q) for h, q in priced if q.total_price_kzt <= c.budget_kzt]
        if not within:
            cheapest_hotel, cheapest = min(priced, key=lambda hq: hq[1].total_price_kzt)
            return OptimizerResult("BUDGET_MISMATCH", min_required_kzt=cheapest.total_price_kzt,
                                   cheapest_hotel=cheapest_hotel.name)

        relaxed: list[str] = []
        pool = within
        if c.stars_min:
            strict = [(h, q) for h, q in within if h.stars >= c.stars_min]
            if len(strict) >= 5 or len(strict) == len(within):
                pool = strict
            else:
                pool = within  # fewer than 5 matches: relax the star filter, keep the budget strict
                relaxed.append("stars_min")

        prefs = tuple(c.preferences)
        low = c.budget_min_kzt
        ranked = sorted(pool, key=lambda hq: (1 if low and hq[1].total_price_kzt < low else 0,
                                              -_pref_score(hq[0], prefs, c.city), -hq[0].rating, hq[1].total_price_kzt))
        diversify = self._diversify_regions if c.country in REGION_COUNTRIES else self._diversify
        inside = [hq for hq in ranked if not low or hq[1].total_price_kzt >= low]
        if low and inside and len(inside) < 5:
            # a corridor with too few matches: everything inside it first, then the best of the cheaper rest
            rest = [hq for hq in ranked if hq not in inside]
            picked = [*inside, *rest[:5 - len(inside)]]
        else:
            picked = diversify(inside if inside else ranked)
        options = self._to_options(picked, c, today, fares, rates)
        return OptimizerResult("OK", options=options, relaxed=relaxed)

    def _segment_result(self, priced: list, c: SearchCriteria, today: date, fares, rates) -> OptimizerResult:
        """No budget given: 3–5 options spread over the price range (optimal / comfort / premium), never a dead end."""
        pool = priced
        relaxed: list[str] = []
        if c.stars_min:
            strict = [(h, q) for h, q in priced if h.stars >= c.stars_min]
            if len(strict) >= 3:
                pool = strict
            else:
                relaxed.append("stars_min")
        ordered = sorted(pool, key=lambda hq: (hq[1].total_price_kzt, -hq[0].rating))
        n = len(ordered)
        idx = [0, n // 2, n - 1] + ([n // 4, (3 * n) // 4] if n >= 5 else [])
        chosen: list[int] = []
        for i in idx:
            if i not in chosen:
                chosen.append(i)
        chosen.sort()
        picked = [ordered[i] for i in chosen]
        segments: dict[str, str] = {}
        for i in chosen:
            hotel = ordered[i][0]
            segments[hotel.id] = "optimal" if i == 0 else "premium" if i == n - 1 else "comfort" if i == n // 2 else "extra"
        options = self._to_options(picked, c, today, fares, rates)
        badge_for = {"optimal": "best_value", "comfort": "recommended", "premium": "ultra_luxury"}
        options = [o.model_copy(update={"badge": badge_for.get(segments.get(o.id, ""), o.badge)}) for o in options]
        return OptimizerResult("OK", options=options, relaxed=relaxed, segments=segments)

    @staticmethod
    def _diversify_regions(ranked: list, limit: int = 5) -> list:
        """A balanced selection for a whole region: the best option of up to `limit` different countries, starting with
        the cheapest package and the top-rated one, then the strongest remaining countries (rank order kept)."""
        best_by_country: dict[str, tuple] = {}
        for hq in ranked:
            best_by_country.setdefault(hq[0].country, hq)
        firsts = list(best_by_country.values())
        selected: list = []

        def add(choice) -> None:
            if choice is not None and choice not in selected and len(selected) < limit:
                selected.append(choice)

        # cheapest package first (best value), then the top-rated country, then by overall rank
        cheapest = min(ranked, key=lambda hq: hq[1].total_price_kzt)
        add(best_by_country[cheapest[0].country] if cheapest[0].country in best_by_country else cheapest)
        add(firsts[0])
        for hq in firsts:
            add(hq)
        for hq in ranked:        # fewer countries than `limit` fit the budget: fill with the next-best hotels
            add(hq)
        order = {id(hq): i for i, hq in enumerate(ranked)}
        return sorted(selected, key=lambda hq: order.get(id(hq), 0))

    @staticmethod
    def _diversify(ranked: list) -> list:
        selected = [ranked[0]]

        def add(choice) -> None:
            if choice is not None and choice not in selected:
                selected.append(choice)

        add(min(ranked, key=lambda hq: hq[1].total_price_kzt))
        add(max(ranked, key=lambda hq: (hq[0].rating, -hq[1].total_price_kzt)))
        add(next((hq for hq in ranked if hq[0].distance_beach_m == 0), None))
        add(max((hq for hq in ranked if hq[0].stars == 5), key=lambda hq: hq[1].total_price_kzt, default=None))
        for hq in ranked:
            if len(selected) >= 5:
                break
            add(hq)
        return selected[:5]

    # ── cards ────────────────────────────────────────────────────────────────
    def _badges(self, picked: list) -> list[str]:
        totals = [q.total_price_kzt for _, q in picked]
        best_rating = max(h.rating for h, _ in picked)
        used: set[str] = set()
        out: list[str] = []
        for hotel, quote in picked:
            eligible: list[str] = []
            if quote.total_price_kzt == min(totals) and len(picked) > 1:
                eligible.append("best_value")
            if hotel.rating == best_rating:
                eligible.append("top_rated")
            if hotel.stars == 5 and quote.total_price_kzt == max(totals) and len(picked) > 1:
                eligible.append("ultra_luxury")
            if hotel.distance_beach_m == 0:
                eligible.append("beachfront")
            if Amenity.KIDS_CLUB in hotel.amenities:
                eligible.append("family")
            if hotel.distance_beach_m > 1000:
                eligible.append("city_stay")
            choice = next((b for b in eligible if b not in used), eligible[0] if eligible else "recommended")
            used.add(choice)
            out.append(choice)
        return out

    def _to_options(self, picked: list, c: SearchCriteria, today: date, fares: "Optional[LiveFares]" = None,
                    rates: "Optional[dict[str, LiveHotelRate]]" = None) -> list[HotelOption]:
        ages = list(c.children_ages)
        fare = fares.fare_per_adult_kzt if fares else None
        rates = rates or {}
        badges = self._badges(picked)
        options: list[HotelOption] = []
        for (hotel, quote), badge in zip(picked, badges):
            check_out = quote.check_out
            if fares is not None and self._on_main_route(hotel):
                flight = FlightInfo.model_validate(pe.party_flight(
                    fares.best, origin=c.origin, country=hotel.country, adults=c.adults, children_ages=ages,
                    kzt_per_usd=self.kzt_per_usd, airport=hotel.airport_code or None).model_dump())
            else:
                flight = pe.build_flight(c.origin, hotel.country, quote.check_in, check_out, c.adults, ages, self.kzt_per_usd,
                                         airport=hotel.airport_code or None)
            rooms: list[RoomQuote] = []
            for room in hotel.rooms:
                rq = pe.price_package(
                    hotel, origin=c.origin, check_in=quote.check_in, nights=c.nights, adults=c.adults,
                    children_ages=ages, meal_plan=quote.meal_plan, room_id=room.id, kzt_per_usd=self.kzt_per_usd,
                    fare_per_adult_kzt=fare if self._on_main_route(hotel) else None,
                )
                rooms.append(RoomQuote(
                    id=room.id, name=room.name, bed_type=room.bed_type, sqm=room.sqm, capacity=room.capacity,
                    description=room.description, images=room.images,
                    amenities_included=room.amenities_included, amenities_excluded=room.amenities_excluded,
                    price_delta_kzt=rq.total_price_kzt - quote.total_price_kzt, total_price_kzt=rq.total_price_kzt,
                ))
            live = rates.get(hotel.id)
            pros_en, pros_ru = catalog_text.pros(hotel)
            cons_en, cons_ru = catalog_text.cons(hotel)
            sum_en, sum_ru = catalog_text.summary(hotel)
            beach_en, beach_ru = catalog_text.beach_text(hotel)
            kids_en, kids_ru = catalog_text.children_text(hotel)
            options.append(HotelOption(
                **quote.model_dump(),
                id=hotel.id,
                hotel_name=hotel.name,
                country=hotel.country,
                resort=hotel.resort,
                country_city=hotel.country_city,
                image_url=hotel.image_url,
                gallery_images=hotel.gallery_images,
                stars=hotel.stars,
                rating=hotel.rating,
                reviews_count=hotel.reviews_count,
                amenities=[a.value for a in hotel.amenities],
                badge=badge,
                pros_en=pros_en, pros_ru=pros_ru, cons_en=cons_en, cons_ru=cons_ru,
                summary_en=sum_en, summary_ru=sum_ru,
                beach_en=beach_en, beach_ru=beach_ru, children_en=kids_en, children_ru=kids_ru,
                pros_kk=catalog_text.pros_kk(hotel), cons_kk=catalog_text.cons_kk(hotel), summary_kk=catalog_text.summary_kk(hotel),
                beach_kk=catalog_text.beach_text_kk(hotel), children_kk=catalog_text.children_text_kk(hotel),
                tags=list(hotel.tags),
                distance_beach_m=hotel.distance_beach_m,
                distance_center_km=hotel.distance_center_km,
                airport_code=hotel.airport_code,
                rooms=rooms,
                available_meals=list(pe.ALL_MEAL_PLANS),  # type: ignore[arg-type]
                base_meal=hotel.base_meal,
                meal_totals=pe.meal_totals(hotel, quote),
                flight=flight,
                date_adjusted_from=c.check_in if quote.check_in != c.check_in else None,
                flexible_dates=pe.flexible_dates(
                    hotel, quote, origin=c.origin, kzt_per_usd=self.kzt_per_usd, today=today,
                    selected_fare=fare, fare_by_date=fares.by_date if fares else None,
                ),
                hotel_price_source=live.price_source if live else "indicative",
                hotel_fetched_at=live.fetched_at if live else None,
                booking_url=live.booking_url if live else None,
            ))
        return options
