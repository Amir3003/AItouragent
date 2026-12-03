"""Pipeline: Extractor -> Optimizer -> Critic, linear, bounded and time-boxed.

There is no agent-to-agent loop: at most `MAX_LLM_CALLS` model calls happen per
request, and the whole run is capped by `pipeline_deadline_s`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from datetime import date, timedelta
from typing import Optional, Sequence

from starlette.concurrency import run_in_threadpool

import geo
import agents.messages as msg
from agents.context import apply_extraction
from agents.critic import PydanticCriticAndValidatorAgent
from agents.extractor import IntentAndSlotExtractorAgent
from agents.llm import Deadline
from agents.optimizer import RouteAndBudgetOptimizerAgent, SearchCriteria
from schemas import (
    ChatTurn,
    Lang,
    PipelineMeta,
    SessionMessage,
    SessionState,
    TravelContext,
    AltoliteItineraryResponse,
    passport_min_valid_until,
)

logger = logging.getLogger("altolite_ai.pipeline")

_GREETINGS = {"hi", "hello", "hey", "привет", "здравствуйте", "здравствуй", "салам", "сәлем", "сәлеметсіз", "добрый", "доброе"}
MAX_STORED_MESSAGES = 40


def _is_greeting(message: str) -> bool:
    tokens = geo.tokenize(message)
    return 0 < len(tokens) <= 3 and tokens[0] in _GREETINGS and not any(t.isdigit() for t in tokens)


def criteria_from_context(state: SessionState) -> tuple[SearchCriteria, bool]:
    ctx = state.context
    assumed = ctx.departure_city is None
    return SearchCriteria(
        country=ctx.destination_country or "",
        city=ctx.destination_city,
        origin=ctx.departure_city or "Astana",
        check_in=ctx.check_in,  # type: ignore[arg-type]
        nights=ctx.nights or 0,
        adults=ctx.adults or 0,
        children_ages=tuple(ctx.children_ages),
        budget_kzt=ctx.budget_kzt or 0,
        meal_plan=ctx.meal_plan,
        stars_min=ctx.stars_min,
        preferences=tuple(ctx.preferences),
    ), assumed


class AltolitePipeline:
    def __init__(
        self,
        extractor: IntentAndSlotExtractorAgent,
        optimizer: RouteAndBudgetOptimizerAgent,
        critic: PydanticCriticAndValidatorAgent,
        *,
        deadline_s: float = 8.0,
    ) -> None:
        self.extractor = extractor
        self.optimizer = optimizer
        self.critic = critic
        self.deadline_s = deadline_s

    async def handle(
        self,
        state: SessionState,
        message: str,
        *,
        lang: Lang,
        client_history: Sequence[ChatTurn] = (),
        today: Optional[date] = None,
    ) -> tuple[AltoliteItineraryResponse, SessionState]:
        today = today or date.today()
        started = time.monotonic()
        try:
            response, new_state = await asyncio.wait_for(
                self._run(state, message, lang, client_history, today), timeout=self.deadline_s + 1.0
            )
        except asyncio.TimeoutError:
            logger.error("pipeline_timeout deadline_s=%s", self.deadline_s)
            meta = PipelineMeta(fallback_reason="pipeline_timeout")
            return self.critic.error_response(lang, state.context, meta, today), state
        response.meta.elapsed_ms = int((time.monotonic() - started) * 1000)
        return response, new_state

    async def _run(
        self, state: SessionState, message: str, lang: Lang, client_history: Sequence[ChatTurn], today: date
    ) -> tuple[AltoliteItineraryResponse, SessionState]:
        meta = PipelineMeta()

        if _is_greeting(message):
            response = self.critic.greeting(lang, state.context, meta, today)
            return response, self._remember(state, state.context, message, response)

        deadline = Deadline(self.deadline_s)
        history: Sequence[ChatTurn | SessionMessage] = state.messages[-6:] or list(client_history)[-6:]
        known = state.context.model_dump(mode="json", exclude_none=True, exclude_defaults=True)

        expecting = [*state.last_missing, *(["has_valid_passports"] if state.passport_pending else [])]
        extraction = await self.extractor.run(
            message, history=history, known=known, expecting=expecting, today=today, deadline=deadline
        )
        meta.extraction_source = extraction.source  # type: ignore[assignment]
        meta.fallback_reason = extraction.fallback_reason
        meta.llm_calls = extraction.llm_calls

        merged = apply_extraction(state.context, extraction.slots, today=today)
        issues = [*extraction.issues, *merged.issues]
        ctx = merged.context

        result = None
        assumed = False
        probe = state.model_copy(update={"context": ctx})
        if not ctx.missing_fields():
            criteria, assumed = criteria_from_context(probe)
            result = await run_in_threadpool(self.optimizer.run, criteria, today)

        response = self.critic.review(
            lang=lang, context=ctx, issues=issues, result=result, meta=meta, today=today, departure_assumed=assumed
        )
        asked, pending = self._passport_follow_up(state, ctx, response, lang)
        return response, self._remember(state, ctx, message, response, passport_asked=asked, passport_pending=pending)

    @staticmethod
    def _passport_follow_up(
        state: SessionState, ctx: TravelContext, response: AltoliteItineraryResponse, lang: Lang
    ) -> tuple[bool, bool]:
        """Acknowledge a passport answer, or ask the question once after the hotel selection is shown.

        The question is appended to a COMPLETE reply only, never blocks the search, and is asked once per session.
        Returns the new (`passport_asked`, `passport_pending`) flags.
        """
        asked = state.passport_asked
        answered = state.passport_pending and state.context.has_valid_passports is None and ctx.has_valid_passports is not None
        if answered:
            key = "passport_yes" if ctx.has_valid_passports else "passport_no"
            response.reply = f"{response.reply}\n\n{msg.T[lang][key]}"[:4000]
            return True, False
        if response.state != "COMPLETE" or asked:
            return asked, False
        if ctx.has_valid_passports is not None or ctx.check_in is None or not ctx.nights:
            return True, False
        until = passport_min_valid_until(ctx.destination_country, ctx.check_in + timedelta(days=ctx.nights))
        response.reply = f"{response.reply}\n\n{msg.passport_question(lang, until)}"[:4000]
        return True, True

    @staticmethod
    def _remember(
        state: SessionState, ctx, message: str, response: AltoliteItineraryResponse,
        *, passport_asked: bool | None = None, passport_pending: bool = False,
    ) -> SessionState:
        messages = [
            *state.messages,
            SessionMessage(role="user", content=message[:1000]),
            SessionMessage(role="assistant", content=response.reply[:4000]),
        ][-MAX_STORED_MESSAGES:]
        return SessionState(
            context=ctx,
            messages=messages,
            last_state=response.state,
            last_missing=list(response.missing_fields),
            # The card list shown to the user; kept so a page reload restores the same selection.
            last_hotels=list(response.results) if response.state == "COMPLETE" else [],
            passport_asked=state.passport_asked if passport_asked is None else passport_asked,
            passport_pending=passport_pending,
        )
