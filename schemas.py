"""Pydantic v2 schemas for Lanvek AI: API contracts, slots, catalog and responses."""

from __future__ import annotations

import re
from datetime import date, datetime, timedelta
from enum import Enum
from typing import Any, Literal, Optional, get_args

from validators import normalize_phone
from pydantic import (
    BaseModel,
    ConfigDict,
    Field,
    ValidationInfo,
    field_validator,
    model_validator,
)

# ── Shared vocabulary ────────────────────────────────────────────────────────

SUPPORTED_COUNTRIES: tuple[str, ...] = (
    "Turkey", "Egypt", "UAE", "Thailand", "Maldives",
    "Vietnam", "Georgia", "Sri Lanka", "Indonesia", "Spain",
    "Argentina", "Italy", "France", "Greece", "Czechia",
    "Hungary", "Cyprus", "Germany", "Austria", "Montenegro",
)
# Group request "Europe": the optimizer compares these catalogue countries and shows a balanced selection.
EUROPE_COUNTRIES: tuple[str, ...] = (
    "Spain", "Italy", "France", "Greece", "Czechia", "Hungary", "Cyprus", "Germany", "Austria", "Montenegro",
)
REGION_COUNTRIES: dict[str, tuple[str, ...]] = {"Europe": EUROPE_COUNTRIES}
# What a client may ask for as a destination: a single country or a whole region.
SEARCH_DESTINATIONS: tuple[str, ...] = (*SUPPORTED_COUNTRIES, *REGION_COUNTRIES)
# Catalogue destinations (a country, or a resort group inside a country: Spain has Barcelona and Costa Brava, Vietnam has Da Nang and Phu Quoc).
CATALOG_DESTINATIONS = 22
# Citizens of Kazakhstan: Argentina and Montenegro are visa-free (up to 30 days); the Schengen states and Cyprus need a visa.
VISA_FREE_COUNTRIES: tuple[str, ...] = ("Turkey", "Egypt", "UAE", "Thailand", "Maldives", "Vietnam", "Georgia",
                                        "Sri Lanka", "Indonesia", "Argentina", "Montenegro")
# Egypt: sources disagree and the rule changed recently, so we say «visa on arrival, a manager checks the current rule», not «visa-free».
ARRIVAL_COUNTRIES: tuple[str, ...] = ("Egypt",)
SCHENGEN_COUNTRIES: tuple[str, ...] = ("Spain", "Italy", "France", "Greece", "Czechia", "Hungary", "Germany", "Austria")


def country_set(destination: str) -> tuple[str, ...]:
    """Catalogue countries behind a destination: itself, or every member of a region."""
    return REGION_COUNTRIES.get(destination, (destination,))
DEPARTURE_CITIES: tuple[str, ...] = ("Astana", "Almaty", "Shymkent", "Aktau", "Aktobe", "Karaganda")
DepartureCity = Literal["Astana", "Almaty", "Shymkent", "Aktau", "Aktobe", "Karaganda"]

MealPlan = Literal["RO", "BB", "HB", "FB", "AI", "UAI"]
Lang = Literal["ru", "en", "kk"]
State = Literal["COMPLETE", "INCOMPLETE", "BUDGET_MISMATCH"]
PreferenceTag = Literal["beachfront", "private_beach", "sandy_beach", "kids_club", "aqua_park"]
SlotName = Literal[
    "destination_country", "destination_city", "departure_city", "check_in", "nights",
    "adults", "children", "children_ages", "budget_kzt", "meal_plan", "stars_min", "preferences",
    "has_valid_passports", "passport_notes",
]

MAX_ADULTS = 6
MAX_CHILDREN = 5
MAX_NIGHTS = 30
MAX_GUESTS = 6
MAX_CHILD_AGE = 17
MAX_DAYS_AHEAD = 540
MAX_PASSPORT_NOTES = 300

# Minimum remaining validity of a foreign passport after the return date, per destination.
# 180 days is the conservative common rule; adjust a single country here if its rule differs.
DEFAULT_PASSPORT_VALIDITY_DAYS = 180
PASSPORT_MIN_VALIDITY_DAYS: dict[str, int] = {country: 180 for country in SUPPORTED_COUNTRIES}

LeadGrade = Literal["hot", "warm", "cold"]


def passport_min_valid_until(country: Optional[str], check_out: date) -> date:
    """Latest-possible expiry the passports must exceed: return date + the country's minimum validity."""
    days = PASSPORT_MIN_VALIDITY_DAYS.get(country or "", DEFAULT_PASSPORT_VALIDITY_DAYS)
    return check_out + timedelta(days=days)


def compute_lead_grade(has_valid_passports: Optional[bool], *, slots_complete: bool, phone_valid: bool) -> LeadGrade:
    """Lead readiness: hot = documents confirmed and the lead is complete; cold = documents not ready."""
    if has_valid_passports is False:
        return "cold"
    if has_valid_passports is True and slots_complete and phone_valid:
        return "hot"
    return "warm"

_CONTROL_CHARS = re.compile(r"[\x00-\x08\x0b\x0c\x0e-\x1f\x7f]")


def _clean_text(value: Any) -> Any:
    return _CONTROL_CHARS.sub("", value) if isinstance(value, str) else value


# ── Requests ─────────────────────────────────────────────────────────────────


class ChatTurn(BaseModel):
    """One client-supplied history turn. `system` role is rejected on purpose."""

    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    role: Literal["user", "assistant"]
    content: str = Field(..., min_length=1, max_length=500)

    clean_text_fields = field_validator("content", mode="before")(_clean_text)


class ChatRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    message: str = Field(..., min_length=1, max_length=1000)
    lang: Lang = "ru"
    history: list[ChatTurn] = Field(default_factory=list, max_length=10)
    # True when the page remembers a running conversation. If the server no longer has it (TTL elapsed), the whole
    # conversation is discarded and the answer carries `meta.session_expired`, so the page can wipe its own copy too.
    had_session: bool = False

    clean_text_fields = field_validator("message", mode="before")(_clean_text)


PRIVACY_CONSENT_MESSAGE = ("Для отправки заявки необходимо согласие с Политикой конфиденциальности и обработкой персональных данных "
                           "(privacy_consent: true). / Privacy Policy consent is required to submit a request.")


class LeadCreateRequest(BaseModel):
    """Booking lead. Prices and hotel names are NEVER accepted from the client.

    Unknown fields (e.g. a tampered `total_price_kzt`) are ignored, not stored.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    client_name: str = Field(..., min_length=2, max_length=100)
    phone: str = Field(..., max_length=40)           # normalised to "+7 708 325 25 20" by the validator below
    hotel_id: str = Field(..., min_length=1, max_length=64)
    nights: int = Field(..., ge=1, le=MAX_NIGHTS)
    adults: int = Field(..., ge=1, le=MAX_ADULTS)
    children: int = Field(default=0, ge=0, le=MAX_CHILDREN)
    children_ages: list[int] = Field(default_factory=list, max_length=MAX_CHILDREN)
    meal_plan: MealPlan = "BB"
    check_in: date
    departure_city: DepartureCity = "Astana"
    room_id: Optional[str] = Field(default=None, max_length=32)
    comment: Optional[str] = Field(default=None, max_length=500)
    has_valid_passports: Optional[bool] = None
    passport_notes: Optional[str] = Field(default=None, max_length=MAX_PASSPORT_NOTES)
    website: Optional[str] = None     # honeypot: invisible in the form; a bot that fills it is dropped silently
    # Consent to the Privacy Policy (/privacy) and to the processing of personal data: required, and only `true` is accepted.
    privacy_consent: bool = Field(default=False, validate_default=True, description="Must be true: the guest agreed to the Privacy Policy.")

    clean_text_fields = field_validator("client_name", "comment", "passport_notes", mode="before")(_clean_text)

    @field_validator("privacy_consent", mode="before")
    @classmethod
    def _consent_given(cls, value: Any) -> bool:
        if value is not True:          # missing, false, null, "yes", 1 ...: only a real JSON `true` counts
            raise ValueError(PRIVACY_CONSENT_MESSAGE)
        return value

    @field_validator("phone")
    @classmethod
    def _normalise_phone(cls, value: str) -> str:
        return normalize_phone(value)          # PhoneError is a ValueError -> 422 with the Russian hint

    @field_validator("children_ages")
    @classmethod
    def _ages_range(cls, ages: list[int]) -> list[int]:
        if any(a < 0 or a > MAX_CHILD_AGE for a in ages):
            raise ValueError(f"children ages must be between 0 and {MAX_CHILD_AGE}")
        return ages

    @model_validator(mode="after")
    def _consistency(self, info: ValidationInfo) -> "LeadCreateRequest":
        if len(self.children_ages) != self.children:
            raise ValueError("provide the age of every child")
        if self.adults + self.children > MAX_GUESTS:
            raise ValueError(f"at most {MAX_GUESTS} guests per booking")
        today = (info.context or {}).get("today") or date.today()
        if self.check_in < today:
            raise ValueError("check_in must not be in the past")
        return self


class RepriceRequest(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    hotel_id: str = Field(..., min_length=1, max_length=64)
    check_in: date
    nights: int = Field(..., ge=1, le=MAX_NIGHTS)
    adults: int = Field(..., ge=1, le=MAX_ADULTS)
    children: int = Field(default=0, ge=0, le=MAX_CHILDREN)
    children_ages: list[int] = Field(default_factory=list, max_length=MAX_CHILDREN)
    meal_plan: MealPlan = "BB"
    departure_city: DepartureCity = "Astana"
    room_id: Optional[str] = Field(default=None, max_length=32)

    @field_validator("children_ages")
    @classmethod
    def _ages_range(cls, ages: list[int]) -> list[int]:
        if any(a < 0 or a > MAX_CHILD_AGE for a in ages):
            raise ValueError(f"children ages must be between 0 and {MAX_CHILD_AGE}")
        return ages

    @model_validator(mode="after")
    def _consistency(self, info: ValidationInfo) -> "RepriceRequest":
        if len(self.children_ages) != self.children:
            raise ValueError("provide the age of every child")
        if self.adults + self.children > MAX_GUESTS:
            raise ValueError(f"at most {MAX_GUESTS} guests per booking")
        today = (info.context or {}).get("today") or date.today()
        if self.check_in < today:
            raise ValueError("check_in must not be in the past")
        return self


class FlightSearchParams(BaseModel):
    model_config = ConfigDict(str_strip_whitespace=True, extra="forbid")

    origin: str = Field(default="Astana", min_length=2, max_length=20, pattern=r"^[A-Za-zА-Яа-яЁё\- ]+$")
    destination: str = Field(default="DXB", min_length=3, max_length=3, pattern=r"^[A-Za-z]{3}$")
    depart_date: date
    return_date: date
    adults: int = Field(default=1, ge=1, le=MAX_ADULTS)
    children: int = Field(default=0, ge=0, le=MAX_CHILDREN)

    @model_validator(mode="after")
    def _dates(self, info: ValidationInfo) -> "FlightSearchParams":
        today = (info.context or {}).get("today") or date.today()
        if self.depart_date < today:
            raise ValueError("depart_date must not be in the past")
        if self.return_date <= self.depart_date:
            raise ValueError("return_date must be after depart_date")
        if (self.return_date - self.depart_date).days > 60:
            raise ValueError("trip must not exceed 60 days")
        return self


# ── Slots ────────────────────────────────────────────────────────────────────


def _drop_unknown(allowed: set[str]):
    def _validator(value: Any) -> Any:
        if value is None:
            return []
        if isinstance(value, list):
            return [v for v in value if isinstance(v, str) and v in allowed]
        return value
    return _validator


class ExtractedTravelSlots(BaseModel):
    """Structured output of the extractor agent (LLM or rule engine).

    Validation here is *structural* (types, sane ranges). Business limits
    (max 6 adults, 30 nights, ...) are enforced when slots are merged into
    `TravelContext`, so the user gets an explanation instead of a failed turn.
    """

    model_config = ConfigDict(str_strip_whitespace=True, extra="ignore")

    destination_country: Optional[str] = Field(default=None, max_length=60)
    destination_city: Optional[str] = Field(default=None, max_length=60)
    departure_city: Optional[str] = Field(default=None, max_length=60)
    check_in: Optional[date] = None
    nights: Optional[int] = Field(default=None, ge=1, le=365)
    adults: Optional[int] = Field(default=None, ge=1, le=100)
    children: Optional[int] = Field(default=None, ge=0, le=50)
    children_ages: Optional[list[int]] = Field(default=None, max_length=50)
    budget_kzt: Optional[int] = Field(default=None, gt=0, le=10**11)
    budget_min_kzt: Optional[int] = Field(default=None, gt=0, le=10**11)     # lower bound of a budget corridor ("3–4 млн")
    meal_plan: Optional[MealPlan] = None
    stars_min: Optional[Literal[3, 4, 5]] = None
    preferences: list[PreferenceTag] = Field(default_factory=list, max_length=10)
    has_valid_passports: Optional[bool] = None
    passport_notes: Optional[str] = Field(default=None, max_length=MAX_PASSPORT_NOTES)
    reset_slots: list[SlotName] = Field(default_factory=list, max_length=14)

    @field_validator("children_ages")
    @classmethod
    def _ages_range(cls, ages: Optional[list[int]]) -> Optional[list[int]]:
        if ages is not None and any(a < 0 or a > 120 for a in ages):
            raise ValueError("children_ages values must be between 0 and 120")
        return ages

    @field_validator("preferences", mode="before")
    @classmethod
    def _prefs(cls, value: Any) -> Any:
        return _drop_unknown({"beachfront", "private_beach", "sandy_beach", "kids_club", "aqua_park"})(value)

    @field_validator("reset_slots", mode="before")
    @classmethod
    def _resets(cls, value: Any) -> Any:
        return _drop_unknown(set(get_args(SlotName)))(value)

    @field_validator("passport_notes", mode="before")
    @classmethod
    def _notes(cls, value: Any) -> Any:
        value = _clean_text(value)
        if isinstance(value, str):
            value = value.strip()[:MAX_PASSPORT_NOTES]
            return value or None
        return value

    @field_validator("destination_country", "destination_city", "departure_city", mode="before")
    @classmethod
    def _text(cls, value: Any) -> Any:
        value = _clean_text(value)
        if isinstance(value, str) and not value.strip():
            return None
        return value

    @model_validator(mode="after")
    def _kids_consistency(self) -> "ExtractedTravelSlots":
        if self.children_ages is not None:
            if self.children is None:
                self.children = len(self.children_ages)
            elif len(self.children_ages) > self.children:
                raise ValueError("children_ages has more entries than children")
        return self


class RoomGroup(BaseModel):
    """One room (or villa wing) of a split party: "3 adults + 1 child" / "2 adults"."""

    adults: int = Field(ge=1, le=MAX_ADULTS)
    children: int = Field(default=0, ge=0, le=MAX_CHILDREN)


AccommodationKind = Literal["villa", "two_rooms"]
WishTag = Literal["warm", "calm", "swim", "city", "sea"]


class TravelContext(BaseModel):
    """Accumulated, business-validated trip parameters stored in the session."""

    model_config = ConfigDict(validate_assignment=False, extra="forbid")

    destination_country: Optional[str] = None
    destination_city: Optional[str] = Field(default=None, max_length=60)
    departure_city: Optional[DepartureCity] = None
    check_in: Optional[date] = None
    nights: Optional[int] = Field(default=None, ge=1, le=MAX_NIGHTS)
    adults: Optional[int] = Field(default=None, ge=1, le=MAX_ADULTS)
    children: int = Field(default=0, ge=0, le=MAX_CHILDREN)
    children_ages: list[int] = Field(default_factory=list, max_length=MAX_CHILDREN)
    budget_kzt: Optional[int] = Field(default=None, gt=0, le=10**10)            # the upper bound (the whole party)
    budget_min_kzt: Optional[int] = Field(default=None, gt=0, le=10**10)        # the lower bound of a corridor, if one was given
    budget_per_person: bool = False                                              # "3 млн на человека": converted once the party is known
    budget_each_kzt: Optional[int] = Field(default=None, gt=0, le=10**10)       # the per-person amount that was converted
    meal_plan: Optional[MealPlan] = None
    stars_min: Optional[Literal[3, 4, 5]] = None
    preferences: list[PreferenceTag] = Field(default_factory=list, max_length=10)
    # Optional document readiness: never part of missing_fields(), so it cannot block the hotel search.
    has_valid_passports: Optional[bool] = None
    passport_notes: Optional[str] = Field(default=None, max_length=MAX_PASSPORT_NOTES)
    # Consultant memory (never blocks the search): what the client wants/excludes and how flexible they are.
    excluded_countries: list[str] = Field(default_factory=list, max_length=12)
    interest_destination: Optional[str] = Field(default=None, max_length=60)      # a place we only advise on (e.g. Mauritius)
    departure_alt_cities: list[DepartureCity] = Field(default_factory=list, max_length=5)
    latest_check_in: Optional[date] = None                                         # "arrival April 11, at the latest 12"
    travel_month: Optional[int] = Field(default=None, ge=1, le=12)
    new_year: bool = False
    wishes: list[WishTag] = Field(default_factory=list, max_length=5)
    accommodation: Optional[AccommodationKind] = None
    rooms: list[RoomGroup] = Field(default_factory=list, max_length=4)
    transfer_hub: Optional[str] = Field(default=None, max_length=30)
    budget_open: bool = False                                                      # budget skipped: show segment options
    date_is_approx: bool = False                                                   # only a month was given; check_in is its middle

    @field_validator("destination_country")
    @classmethod
    def _supported(cls, value: Optional[str]) -> Optional[str]:
        if value is not None and value not in SEARCH_DESTINATIONS:
            raise ValueError("unsupported destination")
        return value

    @field_validator("children_ages")
    @classmethod
    def _ages_range(cls, ages: list[int]) -> list[int]:
        if any(a < 0 or a > MAX_CHILD_AGE for a in ages):
            raise ValueError(f"children ages must be between 0 and {MAX_CHILD_AGE}")
        return ages

    @model_validator(mode="after")
    def _party(self) -> "TravelContext":
        if len(self.children_ages) > self.children:
            raise ValueError("more child ages than children")
        if self.adults is not None and self.adults + self.children > MAX_GUESTS:
            raise ValueError(f"at most {MAX_GUESTS} guests per booking")
        return self

    # Convenience --------------------------------------------------------
    @property
    def total_guests(self) -> int:
        return (self.adults or 0) + self.children

    def blocking_missing_fields(self) -> list[str]:
        """What really stops a search: the budget never does (options are then shown across price segments)."""
        return [m for m in self.missing_fields() if m != "budget_kzt"]

    def missing_fields(self) -> list[str]:
        missing: list[str] = []
        if not self.destination_country:
            missing.append("destination_country")
        if self.check_in is None:
            missing.append("check_in")
        if self.nights is None:
            missing.append("nights")
        if self.adults is None:
            missing.append("adults")
        if self.children and len(self.children_ages) < self.children:
            missing.append("children_ages")
        if self.budget_kzt is None:
            missing.append("budget_kzt")
        return missing


class Issue(BaseModel):
    """A user-facing problem found while merging slots or validating the search."""

    code: str
    field: Optional[str] = None
    params: dict[str, Any] = Field(default_factory=dict)


# ── Catalog ──────────────────────────────────────────────────────────────────


class Amenity(str, Enum):
    PRIVATE_BEACH = "Private Beach"
    SANDY_BEACH = "Sandy Beach"
    FIRST_LINE = "Beachfront (First Line)"
    WIFI = "High-speed Wi-Fi"
    WATERPARK = "Aqua Park"
    KIDS_CLUB = "Kids Club"
    ALL_INCLUSIVE = "All-Inclusive"


class RoomOption(BaseModel):
    id: str
    name: str
    bed_type: str
    sqm: int = Field(ge=15, le=600)
    capacity: str
    description: str
    images: list[str] = Field(min_length=3, max_length=6)
    amenities_included: list[str] = Field(default_factory=list)
    amenities_excluded: list[str] = Field(default_factory=list)
    price_multiplier: float = Field(ge=0, le=3)


class Hotel(BaseModel):
    id: str
    name: str
    country: str
    resort: str
    country_city: str
    image_url: str
    gallery_images: list[str] = Field(default_factory=list)
    stars: int = Field(ge=3, le=5)
    rating: float = Field(ge=0, le=5)
    reviews_count: int = Field(ge=0)
    base_price_kzt: int = Field(gt=0, description="Hotel only, 7 nights, 2 adults, base board")
    base_meal: MealPlan
    amenities: list[Amenity]
    max_guests: int = Field(default=MAX_GUESTS, ge=1)
    distance_beach_m: int = Field(ge=0)
    distance_center_km: float = Field(ge=0)
    airport_code: str
    rooms: list[RoomOption] = Field(min_length=1)
    tags: list[str] = Field(default_factory=list)


# ── Pricing / output ─────────────────────────────────────────────────────────


class FlightInfo(BaseModel):
    offer_id: str = ""
    airline: str
    airline_code: str
    flight_number_outbound: str
    flight_number_inbound: str
    departure_city: str
    departure_airport: str
    arrival_city: str
    arrival_airport: str
    departure_date: date
    departure_time: str
    arrival_time: str
    return_date: date
    return_departure_time: str
    return_arrival_time: str
    duration: str
    stops: int = 0
    cabin_class: str = "Economy"
    baggage: str = "23 kg check-in + 8 kg cabin baggage per person"
    aircraft: str = ""
    flight_price_kzt: int = Field(ge=0)
    flight_price_usd: int = Field(ge=0)
    source: str = "INDICATIVE"
    # Live-data metadata (filled by `providers/`; defaults describe an indicative, locally computed flight)
    provider: str = "local"
    price_per_pax: Optional[int] = Field(default=None, ge=0)
    currency: str = "KZT"
    fetched_at: Optional[datetime] = None
    stale: bool = False
    deeplink: Optional[str] = None
    price_source: Literal["live", "cached_live", "indicative"] = "indicative"


class PriceBreakdown(BaseModel):
    """Server-calculated package price. The only price the UI may display."""

    hotel_id: str
    check_in: date
    check_out: date
    nights: int
    adults: int
    children: int
    children_ages: list[int]
    meal_plan: MealPlan
    room_id: str
    hotel_price_kzt: int
    meal_price_kzt: int
    flight_price_kzt: int
    total_price_kzt: int
    total_price_usd: int
    indicative: bool = True


class FlexDate(BaseModel):
    check_in: date
    check_out: date
    offset_days: int
    total_price_kzt: int
    total_price_usd: int
    delta_kzt: int
    is_selected: bool


class RoomQuote(BaseModel):
    id: str
    name: str
    bed_type: str
    sqm: int
    capacity: str
    description: str
    images: list[str]
    amenities_included: list[str]
    amenities_excluded: list[str]
    price_delta_kzt: int
    total_price_kzt: int


class HotelOption(PriceBreakdown):
    """Hotel card: descriptive facts + exact server-side price breakdown."""

    id: str
    hotel_name: str
    country: str
    resort: str
    country_city: str
    image_url: str
    gallery_images: list[str]
    stars: int
    rating: float
    reviews_count: int
    amenities: list[str]
    badge: str
    pros_en: list[str]
    pros_ru: list[str]
    cons_en: list[str]
    cons_ru: list[str]
    summary_en: str
    summary_ru: str
    beach_en: str
    beach_ru: str
    children_en: str
    children_ru: str
    pros_kk: list[str] = Field(default_factory=list)
    cons_kk: list[str] = Field(default_factory=list)
    summary_kk: str = ""
    beach_kk: str = ""
    children_kk: str = ""
    tags: list[str] = Field(default_factory=list)
    distance_beach_m: int
    distance_center_km: float
    airport_code: str
    rooms: list[RoomQuote]
    available_meals: list[MealPlan]
    base_meal: MealPlan
    meal_totals: dict[str, int]
    flight: FlightInfo
    # the date the guest asked for when it is not a flying day and the card shows the nearest departure instead
    date_adjusted_from: Optional[date] = None
    flexible_dates: list[FlexDate]
    # Live hotel pricing (filled only when a live hotel source answered; otherwise the curated catalog price)
    hotel_price_source: Literal["live", "cached_live", "indicative"] = "indicative"
    hotel_fetched_at: Optional[datetime] = None
    booking_url: Optional[str] = None


class BudgetMismatch(BaseModel):
    country: str
    user_budget_kzt: int
    min_required_kzt: int
    min_required_usd: int
    cheapest_hotel: str


class IssueOut(BaseModel):
    code: str
    field: Optional[str] = None
    message: str


class PipelineMeta(BaseModel):
    extraction_source: Literal["llm", "llm+rules", "rules", "none"] = "none"
    fallback_reason: Optional[str] = None
    llm_calls: int = 0
    relaxed: list[str] = Field(default_factory=list)
    elapsed_ms: int = 0
    advisory: list[str] = Field(default_factory=list)     # consultant scenarios that shaped this reply
    lead_comment: Optional[str] = Field(default=None, max_length=500)   # the guest's chat clarifications, ready for the booking form
    session_expired: bool = False         # the previous session ran out: this answer starts from a clean slate (slots, history, focus)


class AltoliteItineraryResponse(BaseModel):
    """Response contract. Validated by the critic agent before leaving the server."""

    state: State
    reply: str = Field(min_length=1, max_length=4000)
    lang: Lang
    missing_fields: list[str] = Field(default_factory=list)
    issues: list[IssueOut] = Field(default_factory=list)
    results: list[HotelOption] = Field(default_factory=list, max_length=5)
    slots: TravelContext
    prompts: list[str] = Field(default_factory=list, max_length=6)
    budget_mismatch: Optional[BudgetMismatch] = None
    disclaimer: str = ""
    meta: PipelineMeta = Field(default_factory=PipelineMeta)

    @model_validator(mode="after")
    def _critic_rules(self, info: ValidationInfo) -> "AltoliteItineraryResponse":
        today = (info.context or {}).get("today") or date.today()
        if self.state != "COMPLETE":
            if self.results:
                raise ValueError("results are only allowed in COMPLETE state")
            if self.state == "BUDGET_MISMATCH":
                bm = self.budget_mismatch
                if bm is None or bm.min_required_kzt <= bm.user_budget_kzt:
                    raise ValueError("BUDGET_MISMATCH requires min_required_kzt above the user budget")
            return self
        if not self.results:
            raise ValueError("COMPLETE response needs at least one option")
        budget = self.slots.budget_kzt
        for option in self.results:
            if budget is not None and option.total_price_kzt > budget:
                raise ValueError(f"option {option.id} exceeds budget_kzt")
            if option.check_in < today:
                raise ValueError(f"option {option.id} has check_in in the past")
            if option.adults + option.children > MAX_GUESTS or option.adults < 1:
                raise ValueError(f"option {option.id} has an invalid party size")
            if self.slots.adults is not None and option.adults != self.slots.adults:
                raise ValueError(f"option {option.id} party does not match the request")
        return self


class SessionMessage(BaseModel):
    role: Literal["user", "assistant"]
    content: str = Field(max_length=4000)


class SessionState(BaseModel):
    """Everything persisted for one anonymous session."""

    context: TravelContext = Field(default_factory=TravelContext)
    messages: list[SessionMessage] = Field(default_factory=list, max_length=40)
    last_state: Optional[State] = None
    last_missing: list[str] = Field(default_factory=list)
    last_hotels: list[HotelOption] = Field(default_factory=list, max_length=5)
    passport_asked: bool = False      # the passport rule is stated at most once per session
    passport_pending: bool = False    # legacy: sessions stored before the question was dropped; always False now
    clarify_rounds: int = 0           # consecutive turns that only asked a question (loop guard: after 2 we assume defaults)
    # Conversational focus: the catalogue countries the assistant has just suggested (or compared). A follow-up question («а кормят как?», «а виза нужна?»)
    # is answered ONLY for these; cleared as soon as the guest picks a destination. Temporary: lives in the session, never in the lead.
    last_suggested_countries: list[str] = Field(default_factory=list, max_length=6)


class RoomPrice(BaseModel):
    id: str
    price_delta_kzt: int
    total_price_kzt: int


class RepriceResponse(BaseModel):
    price: PriceBreakdown
    flight: FlightInfo
    date_adjusted_from: Optional[date] = None
    flexible_dates: list[FlexDate]
    rooms: list[RoomPrice]
    meal_totals: dict[str, int]
