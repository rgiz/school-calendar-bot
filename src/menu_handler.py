"""
menu_handler.py — Telegram inline button menu for calendar queries.

All interaction is button-only. No text commands except /start.
Options: Term Dates | Week Ahead | Month Ahead
Each result shows events with per-event Google Calendar and Apple/Outlook buttons.
"""

import urllib.parse
from datetime import datetime, timezone, timedelta

from src.calendar_service import fetch_upcoming_events
from src.telegram_service import (
    send_message,
    send_message_with_buttons,
    answer_callback_query,
)
from src.notification_manager import load_channels, _get_base_url


MENU_BUTTONS = [
    [{"text": "🏫 Term Dates", "callback_data": "term_dates"}],
    [{"text": "📆 Week Ahead", "callback_data": "week_ahead"}],
    [{"text": "🗓️ Month Ahead", "callback_data": "month_ahead"}],
]

BACK_BUTTON = [[{"text": "◀️ Back to menu", "callback_data": "menu"}]]


def send_main_menu(token: str, chat_id: int | str) -> None:
    send_message_with_buttons(token, chat_id, "What would you like to see?", MENU_BUTTONS)


def handle_inbound_message(token: str, chat_id: int | str, message: dict) -> None:
    """Only respond to /start — all other interaction is via buttons."""
    text = message.get("text", "")
    if text.startswith("/start"):
        send_main_menu(token, chat_id)


def handle_menu_reply(token: str, chat_id: int | str, reply_id: str, callback_query_id: str) -> None:
    answer_callback_query(token, callback_query_id)

    if reply_id == "menu":
        send_main_menu(token, chat_id)
        return

    channel = _get_channel_by_chat_id(chat_id)
    if not channel:
        send_message(token, chat_id, "⚠️ This chat is not configured.")
        return

    if reply_id == "term_dates":
        _send_term_dates(token, chat_id, channel)
    elif reply_id == "week_ahead":
        _send_week_ahead(token, chat_id, channel)
    elif reply_id == "month_ahead":
        _send_month_ahead(token, chat_id, channel)


# ── helpers ──────────────────────────────────────────────────────────────────

def _get_channel_by_chat_id(chat_id: int | str) -> dict | None:
    for channel in load_channels():
        if str(channel.get("telegram_chat_id")) == str(chat_id):
            return channel
    return None


def _get_calendar_ids(channel: dict) -> list[str]:
    if "calendar_ids" in channel:
        return channel["calendar_ids"]
    return [channel["calendar_id"]]


def _fetch_events(channel: dict, hours_ahead: int) -> list[dict]:
    """Fetch from all channel calendars, deduplicated and date-sorted."""
    seen: set[str] = set()
    events = []
    for cal_id in _get_calendar_ids(channel):
        for event in fetch_upcoming_events(cal_id, hours_ahead=hours_ahead):
            if event["id"] not in seen:
                seen.add(event["id"])
                event["_calendar_id"] = cal_id
                events.append(event)
    events.sort(
        key=lambda e: e.get("start", {}).get("dateTime", e.get("start", {}).get("date", ""))
    )
    return events


def _is_all_day(event: dict) -> bool:
    return "date" in event.get("start", {}) and "dateTime" not in event.get("start", {})


def _event_start_date(event: dict):
    start = event.get("start", {})
    raw = start.get("dateTime", start.get("date", ""))
    try:
        if "T" in raw:
            return datetime.fromisoformat(raw).date()
        return datetime.strptime(raw, "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


def _format_event_line(event: dict) -> str:
    """Format a single event as a compact plain-text line."""
    summary = event.get("summary", "Untitled event")
    start = event.get("start", {})
    end = event.get("end", {})
    is_all_day = "date" in start and "dateTime" not in start

    try:
        if is_all_day:
            start_dt = datetime.strptime(start["date"], "%Y-%m-%d")
            end_date_raw = end.get("date", "")
            if end_date_raw:
                end_dt = datetime.strptime(end_date_raw, "%Y-%m-%d") - timedelta(days=1)
            else:
                end_dt = start_dt
            if end_dt.date() > start_dt.date():
                date_str = f"{start_dt.strftime('%a %d %b')} – {end_dt.strftime('%a %d %b')}"
            else:
                date_str = start_dt.strftime("%a %d %b")
        else:
            dt = datetime.fromisoformat(start.get("dateTime", ""))
            date_str = dt.strftime("%a %d %b, %H:%M")
    except (ValueError, TypeError, KeyError):
        date_str = start.get("dateTime", start.get("date", ""))

    return f"• {summary} — {date_str}"


def _get_events_for_scope(channel: dict, scope: str) -> tuple[list[dict], str]:
    """Returns (events, title) for the given menu scope."""
    if scope == "term_dates":
        events = _fetch_events(channel, hours_ahead=4320)
        return [e for e in events if _is_all_day(e)], "Term Dates"
    elif scope == "week_ahead":
        now = datetime.now(timezone.utc)
        this_monday = now - timedelta(days=now.weekday())
        next_friday = this_monday + timedelta(days=11)
        hours_ahead = max(int((next_friday - now).total_seconds() / 3600) + 1, 1)
        events = _fetch_events(channel, hours_ahead=hours_ahead)
        end_date = next_friday.date()
        return [e for e in events if _event_start_date(e) and _event_start_date(e) <= end_date], "Week Ahead"
    elif scope == "month_ahead":
        return _fetch_events(channel, hours_ahead=720), "Month Ahead"
    return [], scope.replace("_", " ").title()


def _send_event_list(token: str, chat_id: int | str, events: list[dict], title: str, channel: dict, scope: str) -> None:
    if not events:
        send_message_with_buttons(token, chat_id, f"No events found for *{title}*.", BACK_BUTTON)
        return

    lines = [f"*{title}* — {len(events)} event(s)\n"]
    for event in events:
        event.pop("_calendar_id", None)
        lines.append(_format_event_line(event))

    base_url = _get_base_url()
    cal_ids = channel.get("calendar_ids", [channel.get("calendar_id", "")])
    gcal_sub_url = f"https://calendar.google.com/calendar/r?cid={urllib.parse.quote(cal_ids[0])}"
    ics_url = f"{base_url}/ics/batch/{channel['id']}/{scope}?ngrok-skip-browser-warning=true"

    buttons = [
        [{"text": "📅 Add all (Google Calendar)", "url": gcal_sub_url}],
        [{"text": "🍎 Add all (Apple / Outlook)", "url": ics_url}],
        [{"text": "◀️ Back to menu", "callback_data": "menu"}],
    ]
    send_message_with_buttons(token, chat_id, "\n".join(lines), buttons)


def _send_term_dates(token: str, chat_id: int | str, channel: dict) -> None:
    events, title = _get_events_for_scope(channel, "term_dates")
    _send_event_list(token, chat_id, events, title, channel, "term_dates")


def _send_week_ahead(token: str, chat_id: int | str, channel: dict) -> None:
    events, title = _get_events_for_scope(channel, "week_ahead")
    _send_event_list(token, chat_id, events, title, channel, "week_ahead")


def _send_month_ahead(token: str, chat_id: int | str, channel: dict) -> None:
    events, title = _get_events_for_scope(channel, "month_ahead")
    _send_event_list(token, chat_id, events, title, channel, "month_ahead")
