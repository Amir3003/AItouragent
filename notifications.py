"""Lead notifications (Telegram). Never raises: a failed notification must not fail a lead."""

from __future__ import annotations

import html
import logging
from typing import Any, Mapping

import httpx

logger = logging.getLogger("voyage_ai.notify")

PENDING = "pending_notification"
SENT = "sent"
FAILED = "failed"


def format_lead_message(lead: Mapping[str, Any]) -> str:
    e = lambda value: html.escape(str(value))  # noqa: E731  (Telegram HTML parse mode: escape user data)
    ages = ", ".join(str(a) for a in lead["children_ages"]) or "—"
    lines = [
        f"🆕 <b>New Voyage AI lead #{e(lead['id'])}</b>",
        "",
        f"👤 <b>{e(lead['client_name'])}</b>",
        f"📞 {e(lead['phone'])}",
        "",
        f"🏨 {e(lead['hotel_name'])} — {e(lead['destination'])}",
        f"🛏 {e(lead['room_name'])} · 🍽 {e(lead['meal_plan'])}",
        f"📅 {e(lead['check_in'])} → {e(lead['check_out'])} ({e(lead['nights'])} nights)",
        f"👥 Adults: {e(lead['adults'])}, children: {e(lead['children'])} (ages: {e(ages)})",
        f"✈️ {e(lead['flight_info'])}",
        "",
        f"💰 <b>{int(lead['total_price_kzt']):,} ₸</b> (~${int(lead['total_price_usd']):,}) — indicative, confirm the tariff".replace(",", " "),
        f"   hotel {int(lead['hotel_price_kzt']):,} + meals {int(lead['meal_price_kzt']):,} + flight {int(lead['flight_price_kzt']):,}".replace(",", " "),
    ]
    if lead.get("comment"):
        lines += ["", f"💬 {e(lead['comment'])}"]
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
