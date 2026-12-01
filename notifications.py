"""Lead notifications (Telegram, Russian). Never raises: a failed notification must not fail a lead."""

from __future__ import annotations

import html
import logging
from datetime import date
from typing import Any, Mapping

import httpx

from agents.messages import COUNTRY_NAMES
from catalog import MEAL_LABELS, RESORT_RU

logger = logging.getLogger("voyage_ai.notify")

PENDING = "pending_notification"
SENT = "sent"
FAILED = "failed"


def _money(value: Any) -> str:
    return f"{int(value):,}".replace(",", "\u00a0")


def _ru_date(value: Any) -> str:
    try:
        return date.fromisoformat(str(value)).strftime("%d.%m.%Y")
    except ValueError:
        return str(value)


def meal_plan_ru(code: str) -> str:
    label = MEAL_LABELS.get(code, (code, code))[1]
    return f"{label} ({code})"


def children_ages_ru(ages: list[int]) -> str:
    return f"(возраст: {', '.join(str(a) for a in ages)})" if ages else ""


def format_lead_message(lead: Mapping[str, Any]) -> str:
    """Russian Telegram message (HTML parse mode). Every user-controlled value is escaped."""
    e = lambda value: html.escape(str(value))  # noqa: E731
    country = COUNTRY_NAMES["ru"].get(lead.get("country", ""), lead.get("country", ""))
    resort = RESORT_RU.get(lead.get("resort", ""), lead.get("resort", ""))
    place = f"{country}, {resort}" if resort else country
    ages = children_ages_ru(list(lead["children_ages"]))
    guests = f"Взрослых: {e(lead['adults'])}, детей: {e(lead['children'])}" + (f" {e(ages)}" if ages else "")
    lines = [
        f"🆕 <b>Новая заявка Voyage AI #{e(lead['id'])}</b>",
        "",
        f"👤 <b>Клиент:</b> {e(lead['client_name'])}",
        f"📞 <b>Телефон:</b> {e(lead['phone'])}",
        "",
        f"🏨 <b>Отель:</b> {e(lead['hotel_name'])} — {e(place)}",
        f"🛏 <b>Номер и питание:</b> {e(lead['room_name'])} · 🍽 {e(meal_plan_ru(lead['meal_plan']))}",
        f"📅 <b>Даты:</b> {e(_ru_date(lead['check_in']))} → {e(_ru_date(lead['check_out']))} ({e(lead['nights'])} ноч.)",
        f"👥 <b>Гости:</b> {guests}",
        f"✈️ <b>Перелёт:</b> {e(lead['airline'])} {e(lead['flight_number'])} "
        f"({e(lead['dep_iata'])} → {e(lead['arr_iata'])}), вылет {e(lead['dep_time'])}, обратно {e(lead['ret_time'])}",
        "",
        f"💰 <b>Итого: {_money(lead['total_price_kzt'])} ₸</b> (~${_money(lead['total_price_usd'])})",
        "<i>Расчёт индикативный — требуется подтверждение тарифа менеджером</i>",
        f"📊 Детализация: отель {_money(lead['hotel_price_kzt'])} ₸ + питание {_money(lead['meal_price_kzt'])} ₸"
        f" + перелёт {_money(lead['flight_price_kzt'])} ₸",
    ]
    if lead.get("comment"):
        lines += ["", f"💬 <b>Комментарий:</b> {e(lead['comment'])}"]
    return "\n".join(lines)


async def send_telegram(http: httpx.AsyncClient, token: str, chat_id: str, text: str) -> bool:
    if not token or not chat_id:
        return False
    try:
        resp = await http.post(
            f"https://api.telegram.org/bot{token}/sendMessage",
            json={"chat_id": chat_id, "text": text, "parse_mode": "HTML", "disable_web_page_preview": True},
            timeout=8.0,
        )
    except httpx.HTTPError as exc:
        logger.warning("telegram_failed error=%s", type(exc).__name__)  # never log the URL (contains the token)
        return False
    if resp.status_code != 200:
        logger.warning("telegram_failed http_status=%s", resp.status_code)
        return False
    return True
