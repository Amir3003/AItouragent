"""Audit MAJ-01 / MAJ-12: one price engine, strict budget on the FINAL price."""

from datetime import date, timedelta

import pytest
from pydantic import ValidationError

import pricing_engine as pe
from agents.critic import PydanticCriticAndValidatorAgent
from agents.optimizer import RouteAndBudgetOptimizerAgent, SearchCriteria
from catalog import build_catalog
from schemas import SUPPORTED_COUNTRIES, AltoliteItineraryResponse
from tests.conftest import future, search_message

TODAY = date.today()
CATALOG = build_catalog()
OPT = RouteAndBudgetOptimizerAgent(CATALOG, 500)


def criteria(country, budget, adults=2, ages=(), nights=7, origin="Astana", **kw):
    return SearchCriteria(country=country, origin=origin, check_in=future(), nights=nights, adults=adults,
                          children_ages=tuple(ages), budget_kzt=budget, **kw)


@pytest.mark.parametrize("country", SUPPORTED_COUNTRIES)
@pytest.mark.parametrize("adults,ages", [(1, ()), (2, ()), (2, (6,)), (3, (4, 9)), (3, (1, 7, 14))])
def test_no_option_ever_exceeds_budget(country, adults, ages):
    for budget in (1_500_000, 2_500_000, 4_000_000, 8_000_000):
        result = OPT.run(criteria(country, budget, adults, ages), TODAY)
        if result.status == "OK":
            assert 1 <= len(result.options) <= 5
            assert all(o.total_price_kzt <= budget for o in result.options)
            assert all(o.total_price_kzt == o.hotel_price_kzt + o.meal_price_kzt + o.flight_price_kzt for o in result.options)
        else:
            assert result.status == "BUDGET_MISMATCH" and result.min_required_kzt > budget


def test_budget_mismatch_reports_true_minimum():
    result = OPT.run(criteria("UAE", 500_000), TODAY)
    assert result.status == "BUDGET_MISMATCH"
    cheapest = min(
        pe.price_package(h, origin="Astana", check_in=future(), nights=7, adults=2, children_ages=[],
                         meal_plan=h.base_meal, room_id=None, kzt_per_usd=500).total_price_kzt
        for h in CATALOG if h.country == "UAE")
    assert result.min_required_kzt == cheapest


def test_api_returns_budget_mismatch_with_minimum(client):
    r = client.post("/api/agent/chat", json={"message": search_message(future().isoformat(), budget="500 000 tenge"), "lang": "en"})
    j = r.json()
    assert j["state"] == "BUDGET_MISMATCH" and j["results"] == []
    assert j["budget_mismatch"]["min_required_kzt"] > 500_000


def test_api_results_respect_budget(client):
    j = client.post("/api/agent/chat", json={"message": search_message(future().isoformat(), budget="2.6 million tenge"), "lang": "en"}).json()
    assert j["state"] == "COMPLETE"
    assert all(o["total_price_kzt"] <= 2_600_000 for o in j["results"])


def test_meal_plan_changes_price_both_ways():
    hotel = next(h for h in CATALOG if h.base_meal == "AI")
    kw = dict(origin="Astana", check_in=future(), nights=7, adults=2, children_ages=[], room_id=None, kzt_per_usd=500)
    base = pe.price_package(hotel, meal_plan="AI", **kw)
    lighter = pe.price_package(hotel, meal_plan="BB", **kw)
    richer = pe.price_package(hotel, meal_plan="UAI", **kw)
    assert base.meal_price_kzt == 0
    assert lighter.total_price_kzt < base.total_price_kzt < richer.total_price_kzt


def test_guests_and_children_affect_price_correctly():
    hotel = CATALOG[0]
    kw = dict(origin="Astana", check_in=future(), nights=7, meal_plan="BB", room_id=None, kzt_per_usd=500)
    solo = pe.price_package(hotel, adults=1, children_ages=[], **kw)
    pair = pe.price_package(hotel, adults=2, children_ages=[], **kw)
    family = pe.price_package(hotel, adults=2, children_ages=[6], **kw)
    infant = pe.price_package(hotel, adults=2, children_ages=[1], **kw)
    assert solo.total_price_kzt < pair.total_price_kzt < family.total_price_kzt
    assert infant.total_price_kzt < family.total_price_kzt
    assert family.children == 1 and family.adults == 2


def test_card_exposes_full_breakdown_and_totals_per_room():
    option = OPT.run(criteria("Turkey", 6_000_000, 2, (6,)), TODAY).options[0]
    assert option.adults == 2 and option.children == 1 and option.children_ages == [6]
    assert option.total_price_kzt == option.hotel_price_kzt + option.meal_price_kzt + option.flight_price_kzt
    assert option.flight.flight_price_kzt == option.flight_price_kzt  # one tariff source for card + flight block
    base_room = option.rooms[0]
    assert base_room.price_delta_kzt == 0 and base_room.total_price_kzt == option.total_price_kzt
    assert all(r.total_price_kzt == option.total_price_kzt + r.price_delta_kzt for r in option.rooms)
    assert set(option.meal_totals) == set(pe.ALL_MEAL_PLANS)


def test_reprice_matches_card_prices(client):
    iso = future().isoformat()
    card = client.post("/api/agent/chat", json={"message": search_message(iso), "lang": "en"}).json()["results"][0]
    body = dict(hotel_id=card["id"], check_in=iso, nights=7, adults=2, meal_plan=card["meal_plan"], room_id=card["room_id"])
    same = client.post("/api/v1/reprice", json=body).json()
    assert same["price"]["total_price_kzt"] == card["total_price_kzt"]
    other_meal = "UAI" if card["meal_plan"] != "UAI" else "RO"
    changed = client.post("/api/v1/reprice", json={**body, "meal_plan": other_meal}).json()
    assert changed["price"]["total_price_kzt"] == card["meal_totals"][other_meal]
    flex = {f["check_in"]: f for f in card["flexible_dates"]}
    shifted = next(f["check_in"] for f in card["flexible_dates"] if not f["is_selected"])     # a real departure day of the route
    moved = client.post("/api/v1/reprice", json={**body, "check_in": shifted}).json()
    assert moved["price"]["total_price_kzt"] == flex[shifted]["total_price_kzt"]


def test_reprice_validation(client):
    iso = future().isoformat()
    ok = dict(hotel_id="htl-011", check_in=iso, nights=7, adults=2)
    assert client.post("/api/v1/reprice", json=ok).status_code == 200
    assert client.post("/api/v1/reprice", json={**ok, "hotel_id": "nope"}).status_code == 404
    assert client.post("/api/v1/reprice", json={**ok, "room_id": "room-99"}).status_code == 422
    assert client.post("/api/v1/reprice", json={**ok, "adults": 7}).status_code == 422
    assert client.post("/api/v1/reprice", json={**ok, "check_in": "2020-01-01"}).status_code == 422
    assert client.post("/api/v1/reprice", json={**ok, "children": 1}).status_code == 422  # age required


def test_flexible_dates_are_future_only_and_priced_by_engine():
    option = OPT.run(SearchCriteria("UAE", "Astana", TODAY + timedelta(days=1), 7, 2, (), 9_000_000), TODAY).options[0]
    assert all(f.check_in >= TODAY for f in option.flexible_dates)
    selected = [f for f in option.flexible_dates if f.is_selected]
    assert len(selected) == 1 and selected[0].total_price_kzt == option.total_price_kzt


def test_critic_schema_rejects_over_budget_and_past_dates():
    option = OPT.run(criteria("Turkey", 6_000_000), TODAY).options[0]
    critic = PydanticCriticAndValidatorAgent()
    good = critic.review(lang="en", context=_ctx(6_000_000), issues=[], result=type("R", (), {
        "status": "OK", "options": [option], "relaxed": [], "min_required_kzt": 0, "cheapest_hotel": ""})(),
        meta=_meta(), today=TODAY, departure_assumed=False)
    assert good.state == "COMPLETE"
    payload = good.model_dump(mode="json")
    payload["slots"]["budget_kzt"] = option.total_price_kzt - 1
    with pytest.raises(ValidationError, match="exceeds budget"):
        AltoliteItineraryResponse.model_validate(payload, context={"today": TODAY})
    payload["slots"]["budget_kzt"] = option.total_price_kzt
    with pytest.raises(ValidationError, match="in the past"):
        AltoliteItineraryResponse.model_validate(payload, context={"today": option.check_in + timedelta(days=1)})


def test_critic_drops_options_that_break_rules():
    options = OPT.run(criteria("Turkey", 6_000_000), TODAY).options
    ctx = _ctx(options[0].total_price_kzt)  # budget only fits the cheapest-or-equal option
    kept = PydanticCriticAndValidatorAgent()._validated_options(options, ctx, TODAY)
    assert all(o.total_price_kzt <= ctx.budget_kzt for o in kept)
    assert len(kept) < len(options) or all(o.total_price_kzt <= ctx.budget_kzt for o in options)


def _ctx(budget):
    from schemas import TravelContext
    return TravelContext(destination_country="Turkey", check_in=future(), nights=7, adults=2, budget_kzt=budget)


def _meta():
    from schemas import PipelineMeta
    return PipelineMeta()


def test_catalog_copy_matches_real_facts():
    from schemas import Amenity
    for h in CATALOG:
        if h.distance_beach_m > 0:
            assert Amenity.FIRST_LINE not in h.amenities, h.name
        if h.distance_beach_m > 300:
            assert Amenity.PRIVATE_BEACH not in h.amenities and Amenity.SANDY_BEACH not in h.amenities, h.name
    inland = [h for h in CATALOG if h.country == "Spain" and h.distance_beach_m > 1000]
    assert inland, "catalog should contain city-stay hotels away from the beach"
    import catalog as cat
    for h in inland:
        assert not {Amenity.PRIVATE_BEACH, Amenity.SANDY_BEACH, Amenity.FIRST_LINE} & set(h.amenities)
        text = " ".join(cat.pros(h)[0] + [cat.beach_text(h)[0]]).lower()
        assert "private" not in text and "first line" not in text
