"""Lead notifications (Telegram, Russian). Never raises: a failed notification must not fail a lead."""

from __future__ import annotations

import html
import logging
from datetime import date
from typing import Any, Mapping

import httpx

from agents.messages import COUNTRY_NAMES
from catalog import MEAL_LABELS, RESORT_RU

logger = logging.getLogger("altolite_ai.notify")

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


GRADE_BADGES = {
    "hot": "🔥 Горячий лид",
    "warm": "🟡 Тёплый лид",
    "cold": "🧊 Требует подготовки документов",
}
TELEGRAM_LIMIT = 4096
_SAFE_LIMIT = 3900


def grade_badge(grade: Any) -> str:
    return GRADE_BADGES.get(str(grade or ""), GRADE_BADGES["warm"])


def passport_status_ru(value: Any, notes: Any = None) -> str:
    """Plain-text status; `value` may be a bool, 0/1 (SQLite) or None."""
    if value is None:
        status = "не уточнено"
    elif bool(value):
        status = "есть у всех (срок ≥ 6 мес.)"
    else:
        status = "не у всех / нужно проверить"
    return f"{status} — {notes}" if notes else status


def guests_short_ru(adults: int, children: int) -> str:
    return f"{adults} взр." + (f" + {children} дет." if children else "")


def whatsapp_message(lead: Mapping[str, Any]) -> str:
    """Ready-to-send client message: plain business text, no emoji, no markup (HTML-escaped by the caller)."""
    place = _place(lead)
    check_out = _ru_date(lead["check_out"])
    return "\n".join([
        f"Здравствуйте, {lead['client_name']}! Это Altolite AI.",
        f"Получили вашу заявку: {lead['hotel_name']} ({place}), {_ru_date(lead['check_in'])} – {check_out}, "
        f"{lead['nights']} ноч., {guests_short_ru(int(lead['adults']), int(lead['children']))}, "
        f"питание: {meal_plan_ru(lead['meal_plan'])}.",
        f"Ориентировочная стоимость пакета: {_money(lead['total_price_kzt'])} ₸ (с перелётом). "
        "Начинаем проверку наличия мест и актуального тарифа у туроператора.",
        "Чтобы зафиксировать бронь, пришлите, пожалуйста, фото первой страницы загранпаспортов всех туристов "
        f"(срок действия — не менее 6 месяцев после даты возвращения, {check_out}).",
        "Как только тариф подтвердится, пришлём точную стоимость и условия оплаты.",
    ])


def _place(lead: Mapping[str, Any]) -> str:
    country = COUNTRY_NAMES["ru"].get(lead.get("country", ""), lead.get("country", ""))
    resort = RESORT_RU.get(lead.get("resort", ""), lead.get("resort", ""))
    return f"{country}, {resort}" if resort else str(country)


def _render(lead: Mapping[str, Any], comment_limit: int | None, notes_limit: int | None) -> str:
    e = lambda value: html.escape(str(value))  # noqa: E731
    place = _place(lead)
    ages = children_ages_ru(list(lead["children_ages"]))
    guests = f"Взрослых: {e(lead['adults'])}, детей: {e(lead['children'])}" + (f" {e(ages)}" if ages else "")
    notes = lead.get("passport_notes") or None
    if notes and notes_limit is not None:
        notes = str(notes)[:notes_limit] or None
    comment = lead.get("comment") or None
    if comment and comment_limit is not None:
        comment = str(comment)[:comment_limit] or None
    lines = [
        f"🆕 <b>Новая заявка Altolite AI #{e(lead['id'])}</b> · {e(grade_badge(lead.get('lead_grade')))}",
        "",
        f"👤 <b>Клиент:</b> {e(lead['client_name'])}",
        f"📞 <b>Телефон:</b> {e(lead['phone'])}",
        "",
        f"🏨 <b>Отель:</b> {e(lead['hotel_name'])} — {e(place)}",
        f"🛏 <b>Номер и питание:</b> {e(lead['room_name'])} · 🍽 {e(meal_plan_ru(lead['meal_plan']))}",
        f"📅 <b>Даты:</b> {e(_ru_date(lead['check_in']))} → {e(_ru_date(lead['check_out']))} ({e(lead['nights'])} ноч.)",
        f"👥 <b>Гости:</b> {guests}",
        f"✈️ <b>Перелёт:</b> {e(lead['airline'])} {e(lead['flight_number'])} "
        f"({e(lead['dep_iata'])} — {e(lead['arr_iata'])}), вылет {e(lead['dep_time'])}, обратно {e(lead['ret_time'])}",
        f"🛂 <b>Загранпаспорта:</b> {e(passport_status_ru(lead.get('has_valid_passports'), notes))}",
    ]
    if comment:
        lines.append(f"💬 <b>Комментарий:</b> {e(comment)}")
    lines += [
        f"💰 <b>Итого: {_money(lead['total_price_kzt'])} ₸</b> (~${_money(lead['total_price_usd'])})",
        "<i>Расчёт индикативный — требуется подтверждение тарифа менеджером</i>",
        "",
        "📋 <b>Готовый текст для отправки клиенту в WhatsApp</b> <i>(нажмите на текст ниже, чтобы скопировать)</i>:",
        f"<pre>{e(whatsapp_message(lead))}</pre>",
    ]
    return "\n".join(lines)


def format_lead_message(lead: Mapping[str, Any]) -> str:
    """Russian Telegram message (HTML parse mode). Every user-controlled value is escaped.

    Telegram rejects messages over 4096 characters, so free-text fields are trimmed progressively
    (never the markup) until the message fits.
    """
    for comment_limit, notes_limit in ((None, None), (200, 100), (0, 0)):
        text = _render(lead, comment_limit, notes_limit)
        if len(text) <= _SAFE_LIMIT:
            return text
    return text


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
