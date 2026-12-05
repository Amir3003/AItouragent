"""Merges freshly extracted slots into the session's `TravelContext`.

Each field is validated on its own, so one bad value (e.g. 7 adults) yields an
explicit `Issue` for the user while every other collected slot is preserved.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Optional

from pydantic import ValidationError

from schemas import (
    DEPARTURE_CITIES,
    MAX_ADULTS,
    MAX_CHILD_AGE,
    MAX_CHILDREN,
    MAX_DAYS_AHEAD,
    MAX_GUESTS,
    MAX_NIGHTS,
    SEARCH_DESTINATIONS,
    ExtractedTravelSlots,
    Issue,
    TravelContext,
)

_RESET_DEFAULTS = {
    "children": 0,
    "children_ages": [],
    "preferences": [],
}


@dataclass
class MergeResult:
    context: TravelContext
    issues: list[Issue] = field(default_factory=list)


def apply_extraction(ctx: TravelContext, ext: ExtractedTravelSlots, *, today: Optional[date] = None) -> MergeResult:
    today = today or date.today()
    data = ctx.model_dump()
    issues: list[Issue] = []

    for name in ext.reset_slots:
        data[name] = _RESET_DEFAULTS.get(name)
        if name == "budget_kzt":
            data["budget_min_kzt"] = data["budget_each_kzt"] = None
            data["budget_per_person"] = False
        if name == "children":
            data["children_ages"] = []
        if name == "destination_country":
            data["destination_city"] = None

    if ext.destination_country is not None:
        if ext.destination_country in SEARCH_DESTINATIONS:
            if data["destination_country"] != ext.destination_country and ext.destination_city is None:
                data["destination_city"] = None
            data["destination_country"] = ext.destination_country
        else:
            data["destination_country"] = None
            data["destination_city"] = None
            issues.append(Issue(code="unsupported_destination", field="destination_country",
                                params={"name": ext.destination_country}))
    if ext.destination_city is not None and data["destination_country"] is not None:
        data["destination_city"] = ext.destination_city

    if ext.departure_city is not None:
        if ext.departure_city in DEPARTURE_CITIES:
            data["departure_city"] = ext.departure_city
        else:
            issues.append(Issue(code="unsupported_departure", field="departure_city", params={"name": ext.departure_city}))

    if ext.check_in is not None:
        if ext.check_in < today:
            issues.append(Issue(code="date_past", field="check_in", params={"date": ext.check_in.isoformat()}))
        elif ext.check_in > today + timedelta(days=MAX_DAYS_AHEAD):
            issues.append(Issue(code="date_too_far", field="check_in", params={"date": ext.check_in.isoformat(), "days": MAX_DAYS_AHEAD}))
        else:
            data["check_in"] = ext.check_in

    if ext.nights is not None:
        if 1 <= ext.nights <= MAX_NIGHTS:
            data["nights"] = ext.nights
        else:
            issues.append(Issue(code="invalid_nights", field="nights", params={"value": ext.nights, "max": MAX_NIGHTS}))

    previous_party = (ctx.adults, ctx.children, list(ctx.children_ages))
    if ext.adults is not None:
        if 1 <= ext.adults <= MAX_ADULTS:
            data["adults"] = ext.adults
        else:
            issues.append(Issue(code="invalid_adults", field="adults", params={"value": ext.adults, "max": MAX_ADULTS}))

    if ext.children is not None:
        if 0 <= ext.children <= MAX_CHILDREN:
            data["children"] = ext.children
            data["children_ages"] = list(data["children_ages"])[:ext.children]
        else:
            issues.append(Issue(code="invalid_children", field="children", params={"value": ext.children, "max": MAX_CHILDREN}))

    if ext.children_ages is not None:
        if all(0 <= a <= MAX_CHILD_AGE for a in ext.children_ages) and len(ext.children_ages) <= data["children"]:
            data["children_ages"] = list(ext.children_ages)
        elif len(ext.children_ages) > data["children"]:
            issues.append(Issue(code="children_ages_mismatch", field="children_ages",
                                params={"children": data["children"], "ages": len(ext.children_ages)}))
        else:
            issues.append(Issue(code="invalid_children_age", field="children_ages", params={"max": MAX_CHILD_AGE}))

    if ext.budget_kzt is not None:
        data["budget_kzt"] = ext.budget_kzt
        # a new figure replaces the whole earlier budget: the corridor, and any per-person conversion
        data["budget_min_kzt"] = ext.budget_min_kzt if (ext.budget_min_kzt or 0) < ext.budget_kzt else None
        data["budget_per_person"] = False
        data["budget_each_kzt"] = None
    if ext.meal_plan is not None:
        data["meal_plan"] = ext.meal_plan
    if ext.stars_min is not None:
        data["stars_min"] = ext.stars_min
    if ext.preferences:
        data["preferences"] = list(dict.fromkeys([*data["preferences"], *ext.preferences]))
    if ext.has_valid_passports is not None:
        data["has_valid_passports"] = ext.has_valid_passports
    if ext.passport_notes is not None:
        data["passport_notes"] = ext.passport_notes
    elif ext.has_valid_passports is True:
        data["passport_notes"] = None  # a confirmed "everything is fine" supersedes an older caveat

    try:
        return MergeResult(TravelContext.model_validate(data), issues)
    except ValidationError:
        # Party too large: keep everything else, roll the party back, explain why.
        data["adults"], data["children"], data["children_ages"] = previous_party
        issues.append(Issue(code="too_many_guests", field="adults", params={"max": MAX_GUESTS}))
        try:
            return MergeResult(TravelContext.model_validate(data), issues)
        except ValidationError:
            issues.append(Issue(code="invalid_input"))
            return MergeResult(ctx, issues)
