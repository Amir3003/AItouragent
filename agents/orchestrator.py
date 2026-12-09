"""Pipeline: Extractor -> Optimizer -> Critic, linear, bounded and time-boxed.

There is no agent-to-agent loop: at most `MAX_LLM_CALLS` model calls happen per
request, and the whole run is capped by `pipeline_deadline_s`.
"""

from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import replace
from datetime import date, timedelta
from typing import Optional, Sequence


import geo
import agents.messages as msg
from agents import advisor
from agents import knowledge as kb
from agents import service_info
from agents import textnorm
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

_GREETINGS = {"hi", "hello", "hey", "привет", "здравствуйте", "здравствуй", "салам", "сәлем", "сәлеметсіз", "добрый", "доброе",
              "салем", "ассалаумағалейкум", "ассалаумагалейкум", "hola", "good", "хай", "приветствую"}
# What may follow a greeting without being a trip request: "how are you", "good morning", "күнім қалай".
_SMALL_TALK = {
    "how", "are", "you", "u", "doing", "is", "it", "going", "whats", "what's", "up", "morning", "afternoon", "evening", "day", "there", "all",
    "как", "дела", "делишки", "ты", "вы", "тебя", "вас", "поживаешь", "поживаете", "утро", "день", "вечер", "жизнь", "настроение", "всё", "все", "хорошо",
    "қалың", "қалай", "қалайсың", "қалайсыз", "қалыңыз", "жағдайың", "жағдайыңыз", "жағдай", "қандай", "істер", "күнің", "күніңіз", "амансың", "амансыз",
    "ба", "ма", "бе", "пе", "сен", "сіз", "таңертең", "кеш", "күн", "қайырлы", "қалай", "жақсы", "бар", "не", "жаңалық",
}
# «ок», «спасибо», «понятно»: an acknowledgement, not a trip request and not a question
_ACK = {"ок", "окей", "ok", "okay", "okey", "спасибо", "спс", "благодарю", "благодарствую", "понятно", "ясно", "хорошо", "ладно", "отлично", "супер", "класс", "ага", "угу",
        "понял", "поняла", "понятненько", "thanks", "thank", "thx", "ty", "you", "got", "it", "great", "cool", "nice", "fine", "alright", "perfect", "ok.", "огромное", "большое", "вам", "тебе",
        "рахмет", "рақмет", "жарайды", "түсіндім", "жақсы", "керемет", "болды", "түсінікті", "көп", "үлкен", "сізге", "саған", "ясно-понятно", "всё", "все", "ну", "ок-ок"}
MAX_STORED_MESSAGES = 40
_HOW_ARE_YOU = ("как дела", "как ты", "как вы", "как жизнь", "как пожива", "how are", "how's it", "hows it", "what's up", "whats up",
                "қалың қалай", "қалайсың", "қалайсыз", "қалыңыз қалай", "жағдайың қалай", "жағдайыңыз қалай", "қал-жағдай")


def _names_a_place(tokens: list[str]) -> bool:
    country, _city, unsupported = geo.find_destination(tokens)
    return bool(country or unsupported)


def _is_greeting(message: str) -> bool:
    """A hello, optionally with small talk ("Привет, как дела?", "Hi, how are you?", "Сәлем, қалың қалай?") — no trip data in it."""
    tokens = geo.tokenize(textnorm.fix_typos(message))     # «првиет», «добый вечер»
    if not tokens or any(t.isdigit() for t in tokens):
        return False
    if len(tokens) <= 3 and tokens[0] in _GREETINGS:
        if _names_a_place(tokens):
            return False                                    # «Привет! почём Италия» is a question, not a hello
        rest = " ".join(tokens[1:])
        return not (rest and service_info.classify(rest, n_countries=0, question=True))   # «Здравствуйте, ты бот?» asks about the service
    if len(tokens) > 8:
        return False
    return (tokens[0] in _GREETINGS and all(t in _GREETINGS or t in _SMALL_TALK for t in tokens)) or (
        any(p in " ".join(tokens) for p in _HOW_ARE_YOU) and all(t in _SMALL_TALK or t in _GREETINGS for t in tokens))


def _is_ack(message: str) -> bool:
    tokens = geo.tokenize(message)
    return bool(tokens) and len(tokens) <= 5 and not any(t.isdigit() for t in tokens) and all(t in _ACK for t in tokens)


def _small_talk(message: str) -> bool:
    text = " ".join(geo.tokenize(message))
    return any(p in text for p in _HOW_ARE_YOU)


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
        budget_kzt=ctx.budget_kzt or 0,                   # 0 = no budget given: options across price segments
        budget_min_kzt=ctx.budget_min_kzt or 0,
        meal_plan=ctx.meal_plan,
        stars_min=ctx.stars_min,
        preferences=tuple(ctx.preferences),
    ), assumed



def _add_to_key_facts(reply: str, bullet: str, lang: str) -> str | None:
    """Append `bullet` to the end of the key-facts list (the run of '• ' lines that starts with the destination line)."""
    lines = reply.split("\n")
    start = next((i for i, ln in enumerate(lines) if ln.startswith("• " + msg.T[lang]["complete_destination"].split("{")[0])), None)
    if start is None:
        return None
    end = start
    while end + 1 < len(lines) and lines[end + 1].startswith("• "):
        end += 1
    lines.insert(end + 1, bullet)
    return "\n".join(lines)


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
        lang = msg.effective_lang(lang, message)      # Kazakh text in a Russian-interface chat is answered in Kazakh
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
            response = self.critic.greeting(lang, state.context, meta, today, small_talk=_small_talk(message))
            return response, self._remember(state, state.context, message, response, count_round=False)

        if _is_ack(message) and state.context.destination_country is None and not state.last_missing:
            response = self.critic.greeting(lang, state.context, meta, today, ack=True)
            return response, self._remember(state, state.context, message, response, count_round=False)

        deadline = Deadline(self.deadline_s)
        history: Sequence[ChatTurn | SessionMessage] = state.messages[-6:] or list(client_history)[-6:]
        known = state.context.model_dump(mode="json", exclude_none=True, exclude_defaults=True)

        expecting = list(state.last_missing)
        parsed_text = textnorm.fix_typos(message)       # «пааспорта», «октяябре», «addults»: repaired for the parsers only; the history keeps the original
        sig = advisor.parse_signals(parsed_text, today, focus=bool(state.last_suggested_countries) and state.context.destination_country is None)
        extraction = await self.extractor.run(
            parsed_text, history=history, known=known, expecting=expecting, today=today, deadline=deadline
        )
        meta.extraction_source = extraction.source  # type: ignore[assignment]
        meta.fallback_reason = extraction.fallback_reason
        meta.llm_calls = extraction.llm_calls

        slots = advisor.sanitize(extraction.slots, sig, today)
        merged = apply_extraction(state.context, slots, today=today)
        issues = [*extraction.issues, *merged.issues]
        ctx = advisor.apply_signals(merged.context, sig, ext_destination=slots.destination_country, ext_check_in=slots.check_in, today=today,
                                ext_budget=slots.budget_kzt)
        ctx = self._month_to_date(ctx, sig, today)
        unchanged = ctx == state.context                  # the message added or changed no slot at all
        talked = bool(sig.question) or sig.info_question or sig.asks_meal or sig.asks_sights or bool(sig.unsupported_names) or service_info.classify(sig.text, n_countries=len(sig.countries), question=bool(sig.question)) is not None
        ctx, assumptions = self._assume_defaults(state, ctx, today, lang, asked_question=talked)
        if not assumptions:
            ctx, assumptions = self._assume_party(state, ctx, lang, message, asked_question=talked)

        blocking = ctx.blocking_missing_fields()
        searching = not blocking
        focus = list(state.last_suggested_countries)
        pivot = advisor.pivot_note(state.context, ctx, sig, focus, lang)
        advice = advisor.advise(ctx, sig, lang, today, catalog=self.optimizer.catalog, probe=self._probe(today), searching=searching,
                                focus=focus, pivot=pivot)
        if (advice is None and searching and unchanged and not talked and not issues and len(sig.text.split()) <= 6
                and not any(ch.isdigit() for ch in sig.text) and not _is_ack(message)
                and not service_info.has_tour_wording(geo.tokenize(sig.text))):
            # «скажи ракета»: no slot, no tour intent, no service question. The old tour is not silently re-priced as if it were an answer:
            # the guest is told that nothing changed and is led back to the selection.
            advice = advisor.Advice(before=[service_info.redirect_answer(lang)], tags=["off_topic_redirect"])

        result = None
        assumed = False
        if searching:
            probe_state = state.model_copy(update={"context": ctx})
            criteria, assumed = criteria_from_context(probe_state)
            result = await self.optimizer.arun(criteria, today, budget_s=max(0.0, deadline.remaining() - 0.5))
            extra = self._flexibility(ctx, criteria, result, lang) + self._after_notes(ctx, lang)
            if extra or assumptions:
                advice = advice or advisor.Advice()
                advice.after.extend(extra)
                advice.before = [*assumptions, *advice.before]       # what was assumed is said before the results
                advice.tags.append("flexibility" if ctx.departure_alt_cities or ctx.latest_check_in else "notes")
            if ctx.budget_kzt is None and result.status == "OK":
                advice = advice or advisor.Advice()
                advice.tags.append("open_budget")
        elif assumptions and advice is not None:
            advice.incomplete = "\n\n".join([*assumptions, advice.incomplete]) if advice.incomplete else "\n\n".join(assumptions)

        response = self.critic.review(
            lang=lang, context=ctx, issues=issues, result=result, meta=meta, today=today, departure_assumed=assumed,
            advice=advice,
        )
        asked = self._closing(state, ctx, response, lang)
        if advice is not None and advice.suggested:
            focus = list(dict.fromkeys(advice.suggested))[:6]      # a new recommendation / comparison moves the focus
        elif ctx.destination_country:
            focus = []                                              # the guest chose: nothing is «just suggested» any more
        return response, self._remember(state, ctx, message, response, passport_asked=asked, suggested=focus)

    # ── consultant helpers ───────────────────────────────────────────────────
    def _probe(self, today: date):
        """Cheapest indicative package for a country and the party/dates known so far (None when not enough is known)."""

        def probe(country: str, ctx: TravelContext, city: Optional[str] = None) -> Optional[int]:
            if not ctx.adults or (ctx.children and len(ctx.children_ages) < ctx.children):
                return None
            check_in = ctx.check_in
            if check_in is None and ctx.travel_month and not ctx.new_year:
                check_in = self._mid_month(ctx.travel_month, today)
            if check_in is None:
                return None
            c = SearchCriteria(country=country, origin=ctx.departure_city or "Astana", check_in=check_in, nights=ctx.nights or 7,
                               adults=ctx.adults, children_ages=tuple(ctx.children_ages), budget_kzt=0, city=city)
            return self.optimizer.cheapest_package(c)

        return probe

    @staticmethod
    def _mid_month(month: int, today: date) -> date:
        for year in (today.year, today.year + 1):
            candidate = date(year, month, 15)
            if candidate >= today + timedelta(days=3):
                return candidate
        return today + timedelta(days=14)

    def _month_to_date(self, ctx: TravelContext, sig: "advisor.Signals", today: date) -> TravelContext:
        """"Декабрь" / "в феврале" without a day: price the middle of the month and say so instead of asking again."""
        if ctx.check_in is not None or sig.new_year or not sig.months or not sig.month_only:
            return ctx
        return ctx.model_copy(update={"check_in": self._mid_month(sig.months[0], today), "date_is_approx": True})

    def _assume_defaults(self, state: SessionState, ctx: TravelContext, today: date, lang: Lang,
                         asked_question: bool = False) -> tuple[TravelContext, list[str]]:
        """Loop guard: a turn that adds nothing new after a question-only turn is answered with sensible assumptions, not the same question."""
        blocking = ctx.blocking_missing_fields()
        progress = ctx != state.context                      # the turn changed ANY slot (country, origin, month, budget…): the guest is moving, not looping
        stuck = (not asked_question and not progress and state.clarify_rounds >= 1 and blocking
                 and set(blocking) == (set(state.last_missing) - {"budget_kzt"}))
        if not stuck:
            return ctx, []
        en = lang == "en"
        kk = lang == "kk"
        upd: dict = {}
        said: list[str] = []
        if "destination_country" in blocking:
            top = advisor.recommend_destinations(ctx, today)[0]
            upd["destination_country"], upd["destination_city"] = top.country, top.city_name
            country_name = msg.COUNTRY_NAMES["en" if en else "kk" if kk else "ru"][top.country]
            said.append(f"{country_name} ({top.city_name})" if top.city_name else country_name)
        if ctx.nights is None:
            upd["nights"] = 7
            said.append("7 nights" if en else "7 түн" if kk else "7 ночей")
        if ctx.adults is None:
            upd["adults"] = 2
            said.append("2 adults" if en else "2 ересек" if kk else "2 взрослых")
        if ctx.check_in is None:
            month = ctx.travel_month
            upd["check_in"] = self._mid_month(month, today) if month else today + timedelta(days=45)
            upd["date_is_approx"] = True
            said.append("approximate dates" if en else "шамамен алынған күндер" if kk else "ориентировочные даты")
        if ctx.children and len(ctx.children_ages) < ctx.children:
            ages = list(ctx.children_ages) + [8] * (ctx.children - len(ctx.children_ages))
            upd["children_ages"] = ages
            said.append("age 8 for the missing child ages" if en else "жетпейтін балалар үшін 8 жас" if kk else "возраст 8 лет для недостающих детей")
        if not said:
            return ctx, []
        try:
            new_ctx = TravelContext.model_validate({**ctx.model_dump(), **upd})
        except Exception:
            return ctx, []
        text = (f"So we do not go round in circles, I assumed: {', '.join(said)}. Tell me if anything should be different and I will re-price."
                if en else f"Бір жерде айналып қалмау үшін мына болжамдарды қабылдадым: {', '.join(said)}. Басқаша болса айтыңыз — қайта есептеймін."
                if kk else f"Чтобы не ходить по кругу, я принял допущения: {', '.join(said)}. Скажите, если нужно иначе, — пересчитаю.")
        return new_ctx, [text]

    def _assume_party(self, state: SessionState, ctx: TravelContext, lang: Lang, message: str, asked_question: bool = False) -> tuple[TravelContext, list[str]]:
        """A natural-language holiday wish (8+ words) that already names the period and some detail but not the party size / length
        ("Италия на неделю в августе: море, …", "семейный отпуск в Турцию в июне с ребёнком 5 лет") is priced at once with the two most common answers, said out loud, instead of an interview.
        Only on the very first clarification: once the guest has been asked, their answer (or the loop guard above) rules."""
        blocking = set(ctx.blocking_missing_fields())
        if (asked_question or state.clarify_rounds >= 1 or not blocking or not blocking <= {"adults", "nights"}
                or not ctx.destination_country or ctx.check_in is None):
            return ctx, []
        details = sum(bool(x) for x in (ctx.nights, ctx.departure_city, ctx.wishes or ctx.preferences, ctx.meal_plan, ctx.children, ctx.budget_kzt))
        if details < 1 or len(message.split()) < 8:     # "Турция в августе" / "Декабрь, ребёнок 8 лет, Египет" are short lists: ask, don't guess
            return ctx, []
        en = lang == "en"
        kk = lang == "kk"
        upd: dict = {}
        said: list[str] = []
        if ctx.nights is None:
            upd["nights"] = 7
            said.append("7 nights" if en else "7 түн" if kk else "7 ночей")
        if ctx.adults is None:
            upd["adults"] = 2
            said.append("2 adults" if en else "2 ересек" if kk else "2 взрослых")
        try:
            new_ctx = TravelContext.model_validate({**ctx.model_dump(), **upd})
        except Exception:
            return ctx, []
        text = (f"To show real options right away I assumed: {', '.join(said)}. Tell me if anything should be different and I will re-price."
                if en else f"Нақты нұсқаларды бірден көрсету үшін мына болжамдарды қабылдадым: {', '.join(said)}. Басқаша болса айтыңыз — қайта есептеймін."
                if kk else f"Чтобы сразу показать варианты, я принял допущения: {', '.join(said)}. Скажите, если нужно иначе, — пересчитаю.")
        return new_ctx, [text]

    def _flexibility(self, ctx: TravelContext, criteria: SearchCriteria, result, lang: Lang) -> list[str]:
        """Compare the top option across the alternative departure cities and the flexible arrival days."""
        if result is None or result.status != "OK" or not result.options or not (ctx.departure_alt_cities or ctx.latest_check_in):
            return []
        top = result.options[0].id
        base = self.optimizer.quote_total(top, criteria)
        if base is None:
            return []
        cities: list[tuple[str, int]] = []
        for alt in ctx.departure_alt_cities[:2]:
            price = self.optimizer.quote_total(top, replace(criteria, origin=alt))
            if price is not None:
                cities.append((alt, price))
        dates: list[tuple[date, int]] = []
        if ctx.latest_check_in and ctx.check_in and ctx.latest_check_in > ctx.check_in:
            for offset in range(1, min(3, (ctx.latest_check_in - ctx.check_in).days) + 1):
                day = ctx.check_in + timedelta(days=offset)
                price = self.optimizer.quote_total(top, replace(criteria, check_in=day))
                if price is not None:
                    dates.append((day, price))
        note = advisor.flexibility_note(ctx, lang, cities, dates, base, criteria.origin)
        return [note] if note else []

    @staticmethod
    def _after_notes(ctx: TravelContext, lang: Lang) -> list[str]:
        en = lang == "en"
        kk = lang == "kk"
        notes: list[str] = []
        if ctx.date_is_approx and ctx.check_in:
            label = msg.date_label(lang if lang in ("en", "kk") else "ru", ctx.check_in)
            notes.append(f"The dates are approximate (about {label}); give me exact dates and I will re-price." if en
                         else f"Күндер шамамен алынған ({label} шамасында); нақты күндерді айтыңыз — қайта есептеймін." if kk
                         else f"Даты ориентировочные (около {label}); назовите точные — пересчитаю.")
        meal = advisor.meal_reality_note(ctx, lang)
        if meal:
            notes.append(meal)
        if ctx.destination_country == "Vietnam" and ctx.destination_city == "Nha Trang":
            notes.append("Nha Trang is not in the automatic catalogue yet: the options above are in Da Nang and Phu Quoc, and a manager can pick Nha Trang hotels by hand."
                         if en else "Нячанг әзірге автоматты каталогта жоқ: жоғарыда Дананг пен Фукуок қонақ үйлері көрсетілген, ал Нячанг қонақ үйлерін менеджер қолмен таңдайды."
                         if kk else "Нячанг пока не входит в автоматический каталог: показаны отели Дананга и Фукуока, а отели Нячанга менеджер подберёт вручную.")
        return notes

    @staticmethod
    def _closing(
        state: SessionState, ctx: TravelContext, response: AltoliteItineraryResponse, lang: Lang,
    ) -> bool:
        """Finish a COMPLETE reply with statements only: acknowledge a passport answer, say the passport rule once,
        then invite the guest to pick a hotel. Never asks a new open question after the selection.

        Also attaches the guest's chat clarifications for the booking form (`meta.lead_comment`).
        Returns the new `passport_asked` flag (the passport rule is stated once per session)."""
        asked = state.passport_asked
        if response.state != "COMPLETE":
            return asked
        tail: list[str] = []
        passport_line: str | None = None                  # the passport statement joins the key facts of the selection
        before = state.context.has_valid_passports
        if ctx.has_valid_passports is not None and before is None:
            passport_line = msg.T[lang]["passport_yes" if ctx.has_valid_passports else "passport_no"]
            asked = True
        if not asked and ctx.has_valid_passports is None and ctx.check_in is not None and ctx.nights:
            until = passport_min_valid_until(ctx.destination_country, ctx.check_in + timedelta(days=ctx.nights))
            passport_line = msg.passport_hint(lang, until)
            asked = True
        tail.append(msg.T[lang]["closing_invite"])
        reply = response.reply
        if passport_line:
            bullet = f"• {msg.T[lang]['passport_label']}: {passport_line}"
            reply = _add_to_key_facts(reply, bullet, lang) or "\n\n".join([reply, bullet])
        response.reply = "\n\n".join([reply, *tail])[:4000]
        response.meta = response.meta.model_copy(update={"lead_comment": advisor.lead_comment(ctx, lang)})
        return asked

    @staticmethod
    def _remember(
        state: SessionState, ctx, message: str, response: AltoliteItineraryResponse,
        *, passport_asked: bool | None = None, count_round: bool = True, suggested: list[str] | None = None,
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
            clarify_rounds=0 if response.state == "COMPLETE" else state.clarify_rounds + (1 if count_round else 0),
            last_suggested_countries=list(state.last_suggested_countries if suggested is None else suggested),
        )
