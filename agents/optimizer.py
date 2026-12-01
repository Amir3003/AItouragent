"""Agent 2 — RouteAndBudgetOptimizerAgent.

Prices every candidate hotel + flight with the single `pricing_engine`, filters
strictly by the *final* package price, ranks by the user's stated preferences
and rating, and assembles the top-5 cards (with ±3-day flexible dates).
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date
from typing import Literal, Optional

import catalog as catalog_text
import pricing_engine as pe
from schemas import (
    Amenity,
    Hotel,
    HotelOption,
    MealPlan,
    RoomQuote,
)

Status = Literal["OK", "BUDGET_MISMATCH", "NO_RESULTS"]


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
    def __init__(self, catalog: list[Hotel], kzt_per_usd: int = 500) -> None:
        self.catalog = catalog
        self.kzt_per_usd = kzt_per_usd

    def hotel_by_id(self, hotel_id: str) -> Optional[Hotel]:
        return next((h for h in self.catalog if h.id == hotel_id), None)

    # ── main entry ───────────────────────────────────────────────────────────
    def run(self, c: SearchCriteria, today: Optional[date] = None) -> OptimizerResult:
        today = today or date.today()
        ages = list(c.children_ages)
        candidates = [h for h in self.catalog if h.country == c.country and h.max_guests >= c.guests]
        if not candidates:
            return OptimizerResult("NO_RESULTS")

        priced = []
        for hotel in candidates:
            plan: MealPlan = c.meal_plan or hotel.base_meal
            quote = pe.price_package(
                hotel, origin=c.origin, check_in=c.check_in, nights=c.nights, adults=c.adults,
                children_ages=ages, meal_plan=plan, room_id=None, kzt_per_usd=self.kzt_per_usd,
            )
            priced.append((hotel, quote))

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
        ranked = sorted(pool, key=lambda hq: (-_pref_score(hq[0], prefs, c.city), -hq[0].rating, hq[1].total_price_kzt))
        picked = self._diversify(ranked)
        options = self._to_options(picked, c, today)
        return OptimizerResult("OK", options=options, relaxed=relaxed)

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

    def _to_options(self, picked: list, c: SearchCriteria, today: date) -> list[HotelOption]:
        ages = list(c.children_ages)
        badges = self._badges(picked)
        options: list[HotelOption] = []
        for (hotel, quote), badge in zip(picked, badges):
            check_out = quote.check_out
            flight = pe.build_flight(c.origin, hotel.country, c.check_in, check_out, c.adults, ages, self.kzt_per_usd)
            rooms: list[RoomQuote] = []
            for room in hotel.rooms:
                rq = pe.price_package(
                    hotel, origin=c.origin, check_in=c.check_in, nights=c.nights, adults=c.adults,
                    children_ages=ages, meal_plan=quote.meal_plan, room_id=room.id, kzt_per_usd=self.kzt_per_usd,
                )
                rooms.append(RoomQuote(
                    id=room.id, name=room.name, bed_type=room.bed_type, sqm=room.sqm, capacity=room.capacity,
                    description=room.description, images=room.images,
                    amenities_included=room.amenities_included, amenities_excluded=room.amenities_excluded,
                    price_delta_kzt=rq.total_price_kzt - quote.total_price_kzt, total_price_kzt=rq.total_price_kzt,
                ))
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
                distance_beach_m=hotel.distance_beach_m,
                distance_center_km=hotel.distance_center_km,
                airport_code=hotel.airport_code,
                rooms=rooms,
                available_meals=list(pe.ALL_MEAL_PLANS),  # type: ignore[arg-type]
                base_meal=hotel.base_meal,
                meal_totals=pe.meal_totals(hotel, quote),
                flight=flight,
                flexible_dates=pe.flexible_dates(
                    hotel, quote, origin=c.origin, kzt_per_usd=self.kzt_per_usd, today=today
                ),
            ))
        return options
