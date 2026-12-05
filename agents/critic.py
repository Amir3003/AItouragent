"""Agent 3 — PydanticCriticAndValidatorAgent.

Validates the optimizer's output against `AltoliteItineraryResponse` (no option
above budget, no past dates, sane party) and writes the user-facing reply in
the request language. Rejected options are dropped, never shown.
"""

from __future__ import annotations

import logging
from datetime import date
from typing import Optional

import pricing_engine as pe
from agents import advisor
from agents import messages as msg
from agents.optimizer import OptimizerResult
from schemas import (
    BudgetMismatch,
    HotelOption,
    Issue,
    IssueOut,
    Lang,
    PipelineMeta,
    TravelContext,
    AltoliteItineraryResponse,
)

logger = logging.getLogger("altolite_ai.critic")

_BLOCKING_MISSING_ORDER = ["destination_country", "check_in", "nights", "adults", "children_ages", "budget_kzt"]


class PydanticCriticAndValidatorAgent:
    @property
    def kzt_per_usd(self) -> int:
        return pe.usd_kzt(self._kzt_per_usd)

    def __init__(self, kzt_per_usd: int = 500) -> None:
        self._kzt_per_usd = kzt_per_usd

    # ── helpers ──────────────────────────────────────────────────────────────
    def _issue_text(self, lang: Lang, issue: Issue) -> str:
        params = dict(issue.params)
        if issue.code == "unsupported_destination":
            params["list"] = msg.country_list(lang)
        key = issue.code
        if key not in msg.T[lang]:
            return msg.render(lang, "invalid_generic", field=issue.field or "?")
        try:
            return msg.render(lang, key, **params)
        except KeyError:
            return msg.render(lang, "invalid_generic", field=issue.field or "?")

    def _issues_out(self, lang: Lang, issues: list[Issue]) -> list[IssueOut]:
        seen: set[tuple[str, str]] = set()
        out: list[IssueOut] = []
        for issue in issues:
            text = self._issue_text(lang, issue)
            if (issue.code, text) in seen:
                continue
            seen.add((issue.code, text))
            out.append(IssueOut(code=issue.code, field=issue.field, message=text))
        return out

    def _understood(self, lang: Lang, ctx: TravelContext) -> str:
        parts: list[str] = []
        if ctx.destination_country:
            parts.append(msg.COUNTRY_NAMES[lang][ctx.destination_country])
        if ctx.check_in:
            parts.append(msg.date_label(lang, ctx.check_in))
        if ctx.nights:
            parts.append({"ru": f"{ctx.nights} ночей", "en": f"{ctx.nights} nights", "kk": f"{ctx.nights} түн"}[lang])
        if ctx.adults:
            parts.append(msg.party(lang, ctx.adults, ctx.children))
        if ctx.budget_kzt:
            parts.append(advisor.budget_text(ctx, lang))
        return f"{msg.T[lang]['understood']} " + ", ".join(parts) + "." if parts else ""

    def _party(self, lang: Lang, adults: int, children: int) -> str:
        return msg.party(lang, adults, children)

    def _response(self, **kwargs) -> AltoliteItineraryResponse:
        today: date = kwargs.pop("today")
        return AltoliteItineraryResponse.model_validate(kwargs, context={"today": today})

    # ── entry points ─────────────────────────────────────────────────────────
    def greeting(self, lang: Lang, ctx: TravelContext, meta: PipelineMeta, today: date, small_talk: bool = False, ack: bool = False) -> AltoliteItineraryResponse:
        # "how are you?" gets one polite clause back, then the offer to put a tour together; «спасибо» / «ок» gets a short acknowledgement
        reply = msg.T[lang]["ack" if ack else "greeting_smalltalk" if small_talk else "greeting"]
        return self._response(
            state="INCOMPLETE", reply=reply, lang=lang, missing_fields=ctx.missing_fields(),
            slots=ctx, prompts=msg.seasonal_prompts(lang, today), disclaimer=msg.T[lang]["disclaimer"],
            meta=meta, today=today,
        )

    def error_response(self, lang: Lang, ctx: TravelContext, meta: PipelineMeta, today: date) -> AltoliteItineraryResponse:
        return self._response(
            state="INCOMPLETE", reply=msg.T[lang]["error"], lang=lang, missing_fields=ctx.missing_fields(),
            slots=ctx, prompts=msg.seasonal_prompts(lang, today), disclaimer=msg.T[lang]["disclaimer"],
            meta=meta, today=today,
        )

    def review(
        self,
        *,
        lang: Lang,
        context: TravelContext,
        issues: list[Issue],
        result: Optional[OptimizerResult],
        meta: PipelineMeta,
        today: date,
        departure_assumed: bool,
        advice: Optional["advisor.Advice"] = None,
    ) -> AltoliteItineraryResponse:
        if advice is not None and advice.handles_unsupported:
            issues = [i for i in issues if i.code != "unsupported_destination"]
        issues_out = self._issues_out(lang, issues)
        issue_lines = [i.message for i in issues_out]
        if advice is not None:
            meta = meta.model_copy(update={"advisory": list(advice.tags)})
        prompts = msg.seasonal_prompts(lang, today)
        disclaimer = msg.T[lang]["disclaimer"]
        base = dict(lang=lang, slots=context, issues=issues_out, prompts=prompts, disclaimer=disclaimer, meta=meta, today=today)

        # 1) not enough information to search: advice or one natural question, never a form with blanks
        if result is None:
            missing = context.missing_fields()
            blocking = context.blocking_missing_fields()
            if advice is not None and advice.incomplete:
                reply = "\n".join([*issue_lines, advice.incomplete])
            else:
                unsupported = any(i.code == "unsupported_destination" for i in issues)
                summary = advisor.summary(context, lang)
                question = advisor.follow_up(
                    context, lang, asking_destination="destination_country" in blocking and not unsupported, budget_hint=False)
                if "destination_country" in blocking and unsupported:
                    question = (msg.render(lang, "ask_destination", list=msg.country_list(lang)) + " " + question).strip()
                reply = "\n".join(p for p in [*issue_lines, summary, question] if p)
            return self._response(state="INCOMPLETE", reply=reply or msg.T[lang]["greeting"], missing_fields=missing, **base)

        # 2) budget cannot be met
        if result.status == "BUDGET_MISMATCH":
            assert context.budget_kzt is not None
            mismatch = BudgetMismatch(
                country=context.destination_country or "",
                user_budget_kzt=context.budget_kzt,
                min_required_kzt=result.min_required_kzt,
                min_required_usd=round(result.min_required_kzt / self.kzt_per_usd),
                cheapest_hotel=result.cheapest_hotel,
            )
            reply = "\n".join(issue_lines + [msg.render(
                lang, "budget_mismatch", nights=context.nights, country=msg.COUNTRY_NAMES[lang][mismatch.country],
                guests=context.total_guests, min=msg.money(mismatch.min_required_kzt), usd=msg.money(mismatch.min_required_usd),
                hotel=mismatch.cheapest_hotel,
                budget=(f"{msg.money(context.budget_min_kzt)} – {msg.money(mismatch.user_budget_kzt)}" if context.budget_min_kzt else msg.money(mismatch.user_budget_kzt)),
            )])
            return self._response(state="BUDGET_MISMATCH", reply=reply, missing_fields=[], budget_mismatch=mismatch, **base)

        if result.status == "NO_RESULTS" or not result.options:
            return self._response(state="INCOMPLETE", reply="\n".join(issue_lines + [msg.T[lang]["error"]]),
                                  missing_fields=[], **base)

        # 3) validate options before showing them
        options = self._validated_options(result.options, context, today)
        if not options:
            logger.warning("critic_rejected_all_options hotels=%d", len(result.options))
            return self._response(state="INCOMPLETE", reply="\n".join(issue_lines + [msg.T[lang]["error"]]),
                                  missing_fields=[], **base)

        top = options[0]
        totals = [o.total_price_kzt for o in options]
        lowest, highest = min(totals), max(totals)
        bullets = [
            msg.render(lang, "complete_destination", country=msg.COUNTRY_NAMES[lang][top.country],
                       departure=msg.departure_label(lang, top.flight.departure_city)),
            msg.render(lang, "complete_dates", check_in=msg.date_label(lang, top.check_in),
                       check_out=msg.date_label(lang, top.check_out), nights=msg.nights_label(lang, top.nights)),
            msg.render(lang, "complete_party", party=msg.party_line(lang, top.adults, top.children)),
            msg.render(lang, "complete_price" if lowest != highest else "complete_price_single",
                       min=msg.money(lowest), max=msg.money(highest)),
            msg.render(lang, "complete_top", name=top.hotel_name, stars=top.stars, rating=top.rating,
                       total=msg.money(top.total_price_kzt)),
        ]
        open_budget = context.budget_kzt is None
        if open_budget:
            head = msg.T[lang]["complete_head_open"]
        elif context.budget_min_kzt:
            head = msg.render(lang, "complete_head_range", options=msg.options_label(lang, len(options)),
                              budget=f"{msg.money(context.budget_min_kzt)} – {msg.money(context.budget_kzt or 0)}")
        else:
            head = msg.render(lang, "complete_head", options=msg.options_label(lang, len(options)),
                              budget=msg.money(context.budget_kzt or 0))
        # Paragraphs are separated by blank lines; the key facts are one "• label: value" bullet per line.
        reply_paragraphs: list[str] = []
        if issue_lines:
            reply_paragraphs.append("\n".join(issue_lines))
        if advice is not None:
            reply_paragraphs.extend(advice.before)
        reply_paragraphs.append(head + "\n\n" + "\n".join(f"• {line}" for line in bullets))
        if open_budget and result.segments:
            labels = {"optimal": msg.T[lang]["segment_optimal"], "comfort": msg.T[lang]["segment_comfort"], "premium": msg.T[lang]["segment_premium"]}
            seg_lines = [f"• {labels[result.segments[o.id]]}: {o.hotel_name} ({o.stars}★, {msg.money(o.total_price_kzt)} ₸)".replace("★", msg.T[lang]["star_short"])
                         for o in options if result.segments.get(o.id) in labels]
            if seg_lines:
                reply_paragraphs.append("\n".join(seg_lines))
            reply_paragraphs.append(msg.T[lang]["open_budget_offer"])
        notes: list[str] = []
        if departure_assumed:
            city = (msg.CITY_FROM_RU if lang == "ru" else msg.CITY_NAMES[lang])[top.flight.departure_city]
            notes.append(msg.render(lang, "note_departure", city=city))
        if context.meal_plan is None:
            notes.append(msg.T[lang]["note_meal"])
        if "stars_min" in result.relaxed and context.stars_min:
            notes.append(msg.render(lang, "note_relaxed", stars=context.stars_min))
        if notes:
            reply_paragraphs.append(" ".join(notes))
        if advice is not None:
            reply_paragraphs.extend(advice.after)
        meta = meta.model_copy(update={"relaxed": list(result.relaxed)})
        base["meta"] = meta
        return self._response(state="COMPLETE", reply="\n\n".join(reply_paragraphs), missing_fields=[], results=options, **base)

    def _validated_options(self, options: list[HotelOption], ctx: TravelContext, today: date) -> list[HotelOption]:
        """Drop any option that violates budget / date / party rules."""
        kept: list[HotelOption] = []
        for option in options:
            reasons: list[str] = []
            if ctx.budget_kzt is not None and option.total_price_kzt > ctx.budget_kzt:
                reasons.append("over_budget")
            if option.check_in < today:
                reasons.append("past_date")
            if option.adults < 1 or option.adults + option.children > 6:
                reasons.append("bad_party")
            if reasons:
                logger.warning("critic_dropped hotel=%s reasons=%s", option.id, ",".join(reasons))
                continue
            kept.append(option)
        return kept[:5]
