"""The AI consultant on synthetic dialogues (tests/data/synthetic_kz_travel_dialogues.json).

Proves the three promises of the consultant: open requests get expert advice (never the old fill-in template),
every recognised slot survives to the next turn, and the conversation never loops on the same question.
"""

from __future__ import annotations

import asyncio
import json
import re
from datetime import date
from pathlib import Path

import pytest

from agents import advisor, knowledge as kb
from agents.critic import PydanticCriticAndValidatorAgent
from agents.extractor import IntentAndSlotExtractorAgent
from agents.optimizer import RouteAndBudgetOptimizerAgent
from agents.orchestrator import AltolitePipeline
from catalog import build_catalog
from schemas import SessionState

DATA = json.loads((Path(__file__).parent / "data" / "synthetic_kz_travel_dialogues.json").read_text(encoding="utf-8"))
TODAY = date.fromisoformat(DATA["_meta"]["today"])
CATALOG = build_catalog()
TEMPLATES = ("Чтобы подобрать варианты, уточните", "To find options, please tell me", "Нұсқаларды таңдау үшін нақтылаңыз",
             "Например: «Дубай, с 20 января")


def make_pipeline() -> AltolitePipeline:
    return AltolitePipeline(IntentAndSlotExtractorAgent(None), RouteAndBudgetOptimizerAgent(CATALOG), PydanticCriticAndValidatorAgent())


def play(dialogue: dict):
    """Yield (step, response, previous_slots) for every turn, carrying the session state between turns."""
    pipeline, state, previous = make_pipeline(), SessionState(), None
    for step in dialogue["steps"]:
        response, state = asyncio.run(pipeline.handle(state, step["user"], lang=dialogue["lang"], today=TODAY))
        slots = response.slots.model_dump(mode="json")
        yield step, response, previous
        previous = slots


def _slot_matches(actual, expected) -> bool:
    if isinstance(expected, list) and expected and isinstance(expected[0], dict):
        return [{k: v for k, v in a.items() if k in e} for a, e in zip(actual, expected)] == expected and len(actual) == len(expected)
    return actual == expected


DIALOGUES = DATA["dialogues"]


@pytest.mark.parametrize("dialogue", DIALOGUES, ids=[d["id"] for d in DIALOGUES])
def test_dialogue(dialogue):
    replies: list[str] = []
    consecutive_questions = 0
    for number, (step, response, previous) in enumerate(play(dialogue), 1):
        where = f"{dialogue['id']} step {number}: {step['user']!r}\n--- reply ---\n{response.reply}"
        exp = step["expect"]
        slots = response.slots.model_dump(mode="json")

        assert response.state == exp["state"], f"state {response.state} != {exp['state']}\n{where}"
        for name, value in exp.get("slots", {}).items():
            assert _slot_matches(slots[name], value), f"slot {name}={slots[name]!r}, expected {value!r}\n{where}"
        for name in exp.get("preserved", []):
            assert previous is not None and slots[name] == previous[name], f"slot {name} was lost: {previous and previous[name]!r} -> {slots[name]!r}\n{where}"
        for tag in exp.get("advisory", []):
            assert tag in response.meta.advisory, f"advisory {tag} missing from {response.meta.advisory}\n{where}"
        for text in exp.get("reply_all", []):
            assert text in response.reply, f"{text!r} missing\n{where}"
        if exp.get("reply_any"):
            assert any(t in response.reply for t in exp["reply_any"]), f"none of {exp['reply_any']} found\n{where}"
        for text in exp.get("reply_none", []):
            assert text not in response.reply, f"{text!r} must not appear\n{where}"
        for text in exp.get("reply_not_in_list", []):
            listed = [line for line in response.reply.splitlines() if re.match(r"^\d\. ", line)]
            assert not any(text in line for line in listed), f"{text!r} was recommended although the client excluded it\n{where}"
        if "recommend_min" in exp:
            listed = [line for line in response.reply.splitlines() if re.match(r"^\d\. ", line)]
            assert len(listed) >= exp["recommend_min"], f"expected >= {exp['recommend_min']} recommendations, got {len(listed)}\n{where}"
        if "results_min" in exp:
            assert len(response.results) >= exp["results_min"], f"only {len(response.results)} options\n{where}"
        if exp.get("within_budget"):
            assert all(o.total_price_kzt <= slots["budget_kzt"] for o in response.results), where
        if exp.get("segments"):
            prices = [o.total_price_kzt for o in response.results]
            assert len(set(prices)) >= 3 and prices == sorted(prices), f"options must be spread over price segments: {prices}\n{where}"

        # invariants of EVERY turn
        assert not any(t in response.reply for t in TEMPLATES), f"the fill-in template came back\n{where}"
        assert response.reply not in replies, f"the same reply twice in a row — a clarification loop\n{where}"
        replies.append(response.reply)
        consecutive_questions = consecutive_questions + 1 if response.state == "INCOMPLETE" else 0
        assert consecutive_questions <= 2, f"more than two question-only turns in a row\n{where}"


def test_dataset_is_large_enough_synthetic_and_covers_every_scenario():
    assert 12 <= len(DIALOGUES) <= 15
    assert DATA["_meta"]["synthetic"] is True
    covered = {s for d in DIALOGUES for s in d["scenarios"]}
    assert covered == set(DATA["_meta"]["scenarios"])
    assert all(len(d["steps"]) >= 1 for d in DIALOGUES) and sum(len(d["steps"]) >= 2 for d in DIALOGUES) >= 12


def test_dataset_contains_no_personal_data():
    blob = (Path(__file__).parent / "data" / "synthetic_kz_travel_dialogues.json").read_text(encoding="utf-8")
    assert "@" not in blob and not re.search(r"\+?\d[\d\s().-]{9,}\d", blob), "phones/emails must not appear in the synthetic dataset"
    assert not re.search(r"(?<!\d)\d{12}(?!\d)", blob), "an IIN-like number must not appear"


# ── focused unit tests of the consultant pieces ──────────────────────────────
def say(text, state=None, lang="ru"):
    return asyncio.run(make_pipeline().handle(state or SessionState(), text, lang=lang, today=TODAY))


def test_open_request_never_uses_the_template_and_keeps_the_slots():
    response, _ = say("Хочу поехать одна в феврале на неделю, чтобы было и море и город")
    assert response.state == "INCOMPLETE" and response.slots.adults == 1 and response.slots.nights == 7
    assert "Чтобы подобрать варианты" not in response.reply and "Принято:" in response.reply


def test_recommendations_follow_the_season():
    ctx_jan = advisor.TravelContext(travel_month=1, wishes=["warm", "swim"])
    ctx_jul = advisor.TravelContext(travel_month=7, wishes=["warm", "swim"])
    jan = {d.key for d in advisor.recommend_destinations(ctx_jan, TODAY)}
    jul = {d.key for d in advisor.recommend_destinations(ctx_jul, TODAY)}
    assert jan & {"phuket", "phu_quoc", "maldives", "sri_lanka"} and "antalya" not in jan and "dubai" not in jan
    assert jul & {"antalya", "batumi", "barcelona", "dubai", "sharm", "bali"} and not jul & {"phuket", "phu_quoc"}


def test_excluded_places_are_never_recommended_and_can_be_reinstated():
    sig = advisor.parse_signals("Дубай и Египет холодно, Таиланд не хочу, без Турции", TODAY)
    assert set(sig.excluded) == {"UAE", "Egypt", "Thailand", "Turkey"}
    ctx = advisor.TravelContext(excluded_countries=sig.excluded, travel_month=1, wishes=["warm"])
    assert not {d.country for d in advisor.recommend_destinations(ctx, TODAY)} & set(sig.excluded)
    positive = advisor.parse_signals("Хочу в Египет, не хочу в Дубай", TODAY)
    assert positive.excluded == ["UAE"]


def test_a_hub_is_not_mistaken_for_the_destination():
    sig = advisor.parse_signals("Мальдивы через Дубай или Стамбул", TODAY)
    assert sig.hubs == ["dubai", "istanbul"] and sig.resolved[0] == "Maldives" and sig.asks_transfer
    assert advisor.parse_signals("через неделю в Дубай", TODAY).asks_transfer is False


def test_date_range_ages_and_room_groups():
    sig = advisor.parse_signals("1–7 января, детей 12 и 8 лет", TODAY)
    assert sig.date_range == (date(2027, 1, 1), date(2027, 1, 7)) and sig.child_ages == [12, 8]
    rooms = advisor.parse_signals("2 комнаты: 3 взрослых + 1 ребёнок и 2 взрослых", TODAY)
    assert [(g.adults, g.children) for g in rooms.rooms] == [(3, 1), (2, 0)] and rooms.accommodation == "two_rooms"
    assert advisor.parse_signals("нужна вилла", TODAY).accommodation == "villa"


def test_meal_question_does_not_become_a_meal_slot():
    response, state = say("Какое питание в Азии? Везде только завтраки?")
    assert response.slots.meal_plan is None and "meal" in response.meta.advisory
    assert state.context.meal_plan is None


def test_budget_free_search_offers_three_segments():
    response, _ = say("Дубай с 10 февраля на 5 ночей, 2 взрослых")
    assert response.state == "COMPLETE" and response.slots.budget_kzt is None
    assert {o.badge for o in response.results} >= {"best_value", "recommended", "ultra_luxury"}
    assert "Оптимальный" in response.reply and "Премиум" in response.reply


def test_every_knowledge_destination_is_consistent_with_the_catalogue():
    catalog_countries = {h.country for h in CATALOG}
    for dest in kb.DESTINATIONS.values():
        assert len(dest.beach) == 12 and len(dest.calm) == 12
        assert (dest.country is None) or dest.country in catalog_countries, dest.key
    assert set(kb.ADVICE_ONLY_BY_NAME.values()) <= set(kb.DESTINATIONS)


def test_english_reply_is_english():
    response, _ = say("Warm sea in January, no wind, two adults, a week, not Dubai", lang="en")
    assert response.state == "INCOMPLETE" and "Noted:" in response.reply and "Принято" not in response.reply


def test_kazakh_falls_back_to_russian_advice_without_crashing():
    response, _ = say("Қаңтарда жылы теңіз, Дубай емес", lang="kk")
    assert response.state == "INCOMPLETE" and response.reply


# ── through the HTTP API: the consultant memory is persisted with the session ─
def test_consultant_memory_survives_through_the_api_session(client):
    r = client.post("/api/agent/chat", json={"message": "Новый год, 2 взрослых и 2 детей 12 и 8 лет, тёплое море, Дубай и Египет холодно, Таиланд не хочу", "lang": "ru"})
    assert r.status_code == 200 and r.json()["state"] == "INCOMPLETE" and "Принято" in r.json()["reply"]
    slots = client.get("/api/agent/session").json()["slots"]
    assert slots["excluded_countries"] == ["UAE", "Egypt", "Thailand"] and slots["children_ages"] == [12, 8] and slots["new_year"] is True
    r2 = client.post("/api/agent/chat", json={"message": "Мальдивы, с 30 декабря на 7 ночей", "lang": "ru"}).json()
    assert r2["state"] == "COMPLETE" and r2["slots"]["adults"] == 2 and r2["slots"]["excluded_countries"] == ["UAE", "Egypt", "Thailand"]
    assert "advisory" in r2["meta"] and "open_budget" in r2["meta"]["advisory"]


def test_sessions_saved_before_the_consultant_existed_still_load():
    old = {"context": {"destination_country": "Turkey", "nights": 7}, "messages": [], "last_state": "INCOMPLETE", "last_missing": ["check_in"]}
    state = SessionState.model_validate(old)
    assert state.context.excluded_countries == [] and state.clarify_rounds == 0 and state.context.rooms == []
