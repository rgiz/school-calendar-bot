"""
telegram_service.py — Telegram Bot API messaging.

Sends text messages and inline keyboard menus to Telegram groups/chats.
Each channel has its own bot token stored in .env as TELEGRAM_BOT_TOKEN_{CHANNEL_ID}.
"""

import httpx

HTTPX_TIMEOUT = 30.0  # seconds


def _base_url(token: str) -> str:
    return f"https://api.telegram.org/bot{token}"


def send_message(
    token: str,
    chat_id: str | int,
    text: str,
    reply_markup: dict | None = None,
) -> dict:
    """Send a text message to a Telegram chat (group or DM)."""
    payload: dict = {
        "chat_id": chat_id,
        "text": text,
        "parse_mode": "Markdown",
    }
    if reply_markup:
        payload["reply_markup"] = reply_markup
    with httpx.Client(timeout=HTTPX_TIMEOUT) as client:
        response = client.post(f"{_base_url(token)}/sendMessage", json=payload)
        response.raise_for_status()
    return response.json()


def send_message_with_buttons(
    token: str,
    chat_id: str | int,
    text: str,
    buttons: list[list[dict]],
) -> dict:
    """
    Send a message with an inline keyboard.

    buttons is a list of rows; each row is a list of button dicts.
    Callback buttons:  {"text": "Today", "callback_data": "today"}
    URL buttons:       {"text": "Add to Calendar", "url": "https://..."}
    """
    return send_message(token, chat_id, text, reply_markup={"inline_keyboard": buttons})


def answer_callback_query(token: str, callback_query_id: str, text: str | None = None) -> dict:
    """Acknowledge a callback query (clears the loading spinner on the button)."""
    payload: dict = {"callback_query_id": callback_query_id}
    if text:
        payload["text"] = text
    with httpx.Client(timeout=HTTPX_TIMEOUT) as client:
        response = client.post(f"{_base_url(token)}/answerCallbackQuery", json=payload)
        response.raise_for_status()
    return response.json()


def set_webhook(token: str, url: str) -> dict:
    """Register the webhook URL with Telegram for a bot."""
    with httpx.Client(timeout=HTTPX_TIMEOUT) as client:
        response = client.post(
            f"{_base_url(token)}/setWebhook",
            json={"url": url},
        )
        response.raise_for_status()
    return response.json()


def format_event_message(event: dict, prefix: str = "") -> str:
    """Build a human-readable event notification string."""
    from datetime import datetime, timedelta
    summary = event.get("summary", "Untitled event")
    start = event.get("start", {})
    end = event.get("end", {})
    is_all_day = "date" in start and "dateTime" not in start
    raw = start.get("dateTime", start.get("date", "TBD"))

    try:
        if is_all_day:
            start_dt = datetime.strptime(raw, "%Y-%m-%d")
            end_date_raw = end.get("date", "")
            if end_date_raw:
                end_dt = datetime.strptime(end_date_raw, "%Y-%m-%d") - timedelta(days=1)
            else:
                end_dt = start_dt
            if end_dt.date() > start_dt.date():
                start_str = f"{start_dt.strftime('%A %d %B')} – {end_dt.strftime('%A %d %B')}"
            else:
                start_str = start_dt.strftime("%A %d %B")
        else:
            dt = datetime.fromisoformat(raw)
            start_str = dt.strftime("%A %d %B at %I:%M %p").replace(" 0", " ")
    except (ValueError, TypeError):
        start_str = raw

    location = event.get("location", "")
    description = event.get("description", "")

    lines = [f"{prefix}*{summary}*", f"📅 {start_str}"]
    if location:
        lines.append(f"📍 {location}")
    if description:
        lines.append(f"\n{description}")

    return "\n".join(lines)
