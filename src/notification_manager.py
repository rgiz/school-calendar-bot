"""
notification_manager.py — Core logic for deciding what to send, where, and when.

Reads channel config and applies rules for:
  - New event alerts (immediate, on detection)
  - Day-before reminders (scheduled, per event type rules)
"""

import yaml
from pathlib import Path
import time

import os
from datetime import datetime, timedelta

from src.models import (
    has_been_sent,
    mark_sent,
    upsert_known_event,
    get_known_future_events_for_calendar,
    delete_known_event,
)
from src.telegram_service import send_message, send_message_with_buttons, format_event_message
from src.calendar_service import fetch_upcoming_events


def _get_token(channel: dict) -> str:
    """Look up bot token for a channel from env (TELEGRAM_BOT_TOKEN_{CHANNEL_ID})."""
    channel_id = channel["id"].upper()
    token = os.getenv(f"TELEGRAM_BOT_TOKEN_{channel_id}")
    if not token:
        raise ValueError(f"No TELEGRAM_BOT_TOKEN_{channel_id} found in environment")
    return token


def _get_base_url() -> str:
    return os.getenv("WEBHOOK_BASE_URL", "").rstrip("/")


def _make_gcal_url(event: dict) -> str:
    """Generate a Google Calendar 'add event' URL from a Google Calendar event dict."""
    from urllib.parse import urlencode

    summary = event.get("summary", "Event")
    location = event.get("location", "")
    description = event.get("description", "")

    start = event.get("start", {})
    end = event.get("end", {})

    if "dateTime" in start:
        # Timed event — format as YYYYMMDDTHHMMSSz (UTC)
        start_dt = datetime.fromisoformat(start["dateTime"])
        end_dt = datetime.fromisoformat(end.get("dateTime", start["dateTime"]))
        # Convert to UTC
        if start_dt.tzinfo is not None:
            from datetime import timezone
            start_dt = start_dt.astimezone(timezone.utc)
            end_dt = end_dt.astimezone(timezone.utc)
        dates = f"{start_dt.strftime('%Y%m%dT%H%M%S')}Z/{end_dt.strftime('%Y%m%dT%H%M%S')}Z"
    else:
        # All-day event — format as YYYYMMDD/YYYYMMDD
        dates = f"{start['date'].replace('-', '')}/{end.get('date', start['date']).replace('-', '')}"

    params = {"action": "TEMPLATE", "text": summary, "dates": dates}
    if location:
        params["location"] = location
    if description:
        params["details"] = description

    return "https://calendar.google.com/calendar/render?" + urlencode(params)


def _format_start(event: dict) -> str:
    """Return a human-readable start time string."""
    start = event.get("start", {})
    raw = start.get("dateTime", start.get("date", "TBD"))
    try:
        dt = datetime.fromisoformat(raw)
        return dt.strftime("%A %d %B at %I:%M %p").replace(" 0", " ")
    except (ValueError, TypeError):
        return raw


CHANNELS_CONFIG_PATH = Path("config/channels.yaml")
_channels_cache: list[dict] | None = None


def load_channels() -> list[dict]:
    global _channels_cache
    if _channels_cache is None:
        with CHANNELS_CONFIG_PATH.open() as f:
            data = yaml.safe_load(f)
        _channels_cache = data.get("channels", [])
    return _channels_cache


def get_event_type(event: dict) -> str:
    """Extract event type from extended properties, falling back to empty string."""
    return (
        event.get("extendedProperties", {})
        .get("private", {})
        .get("event_type", "")
        .lower()
    )


def get_reminder_hours(channel: dict, event_type: str) -> int | None:
    """Return hours_before for a given event type in a channel config, or None."""
    for rule in channel.get("event_types", []):
        if rule.get("name", "").lower() == event_type:
            return rule.get("reminder_hours_before")
    # Fall back to default rule if defined
    for rule in channel.get("event_types", []):
        if rule.get("name", "").lower() == "default":
            return rule.get("reminder_hours_before")
    return None


def _get_calendar_ids(channel: dict) -> list[str]:
    """Support both single calendar_id and list of calendar_ids per channel."""
    if "calendar_ids" in channel:
        return channel["calendar_ids"]
    return [channel["calendar_id"]]


def _get_recipients(channel: dict) -> list[str]:
    """
    Return recipient Telegram chat IDs for a channel.
    Supports a single telegram_chat_id or a list telegram_chat_ids.
    """
    if "telegram_chat_id" in channel:
        return [str(channel["telegram_chat_id"])]
    return [str(cid) for cid in channel.get("telegram_chat_ids", [])]


def _is_recently_added(event_id: str, within_minutes: int = 15) -> bool:
    """Return True if this event was first seen within the last N minutes."""
    from src.models import get_connection
    cutoff = (datetime.utcnow() - timedelta(minutes=within_minutes)).isoformat()
    with get_connection() as conn:
        row = conn.execute(
            "SELECT first_seen_at FROM known_events WHERE event_id = ?", (event_id,)
        ).fetchone()
    return bool(row and row["first_seen_at"] >= cutoff)


def _format_new_event_message(event: dict, display_name: str) -> str:
    """Format a new event notification message."""
    summary = event.get("summary", "Untitled event")
    start_str = _format_start(event)
    location = event.get("location", "")
    description = event.get("description", "")

    lines = [
        f"📢 *New event — {display_name}*",
        "",
        f"*{summary}*",
        f"📅 {start_str}",
    ]
    if location:
        lines.append(f"📍 {location}")
    if description:
        lines.append(f"\n{description}")
    return "\n".join(lines)


def _format_update_message(event: dict, changed_fields: list[str], display_name: str) -> str:
    """Format an event-updated notification."""
    summary = event.get("summary", "Untitled event")
    start_str = _format_start(event)
    location = event.get("location", "")
    description = event.get("description", "")
    changes_str = ", ".join(changed_fields).lower()

    lines = [
        f"✏️ *Event updated — {display_name}*",
        f"_({changes_str} changed)_",
        "",
        f"*{summary}*",
        f"📅 {start_str}",
    ]
    if location:
        lines.append(f"📍 {location}")
    if description:
        lines.append(f"\n{description}")
    return "\n".join(lines)


def _format_cancellation_message(event_row: dict, display_name: str) -> str:
    """Format an event-cancelled notification from a known_events DB row."""
    summary = event_row.get("summary") or "Untitled event"
    raw = event_row.get("start_time", "")
    try:
        if "T" in raw:
            dt = datetime.fromisoformat(raw)
            date_str = dt.strftime("%A %d %B at %I:%M %p").replace(" 0", " ")
        else:
            dt = datetime.strptime(raw, "%Y-%m-%d")
            date_str = dt.strftime("%A %d %B")
    except (ValueError, TypeError):
        date_str = raw

    return "\n".join([
        f"❌ *Event cancelled — {display_name}*",
        "",
        f"*{summary}*",
        f"📅 {date_str}",
    ])


def _detect_changes(old: dict, event: dict) -> list[str]:
    """Compare DB row against incoming API event. Returns list of human-readable changed fields."""
    changed = []
    new_summary = event.get("summary", "") or ""
    new_description = event.get("description", "") or ""
    new_start = event.get("start", {}).get("dateTime", event.get("start", {}).get("date", "")) or ""
    new_end = event.get("end", {}).get("dateTime", event.get("end", {}).get("date", "")) or ""

    if (old.get("summary") or "") != new_summary:
        changed.append("Title")
    if (old.get("start_time") or "") != new_start or (old.get("end_time") or "") != new_end:
        changed.append("Date/time")
    if (old.get("description") or "") != new_description:
        changed.append("Description")
    return changed


def _send_to_subscribers(
    token: str,
    subscribers: list[str],
    event: dict,
    text: str,
    base_url: str,
) -> None:
    gcal_url = _make_gcal_url(event)
    buttons = [[
        {"text": "📅 Google Calendar", "url": gcal_url},
        {"text": "🍎 Apple / Outlook", "url": f"{base_url}/ics/{event['id']}?ngrok-skip-browser-warning=true"},
    ]] if base_url else None
    for subscriber in subscribers:
        if buttons:
            send_message_with_buttons(token, subscriber, text, buttons)
        else:
            send_message(token, subscriber, text)
        time.sleep(0.3)


def _format_reminder_message(event_dict: dict) -> str:
    """Format a day-before reminder message."""
    summary = event_dict.get("summary") or "Untitled event"
    raw = event_dict.get("start_time", "")
    is_all_day = "T" not in raw
    try:
        if is_all_day:
            dt = datetime.strptime(raw, "%Y-%m-%d")
            date_str = dt.strftime("%A %d %B")
        else:
            dt = datetime.fromisoformat(raw)
            date_str = dt.strftime("%A %d %B at %I:%M %p").replace(" 0", " ")
    except (ValueError, TypeError):
        date_str = raw

    location = event_dict.get("location", "") or ""
    lines = [
        "⏰ *Reminder — tomorrow!*",
        "",
        f"*{summary}*",
        f"📅 {date_str}",
    ]
    if location:
        lines.append(f"📍 {location}")
    return "\n".join(lines)


def poll_and_notify() -> None:
    """
    Called by the scheduler on every poll interval.
    Detects new events, updated events, and cancellations.
    """
    channels = load_channels()
    for channel in channels:
        token = _get_token(channel)
        subscribers = _get_recipients(channel)
        channel_id = channel["id"]
        display_name = channel.get("name", channel_id)
        base_url = _get_base_url()

        for calendar_id in _get_calendar_ids(channel):
            # Snapshot of known future events before this poll
            known_future = {
                e["event_id"]: e
                for e in get_known_future_events_for_calendar(calendar_id)
            }

            events = fetch_upcoming_events(calendar_id, hours_ahead=8760)
            seen_ids: set[str] = set()

            for event in events:
                event_id = event["id"]
                seen_ids.add(event_id)
                old = upsert_known_event(event, calendar_id)

                if old is None:
                    # Brand-new event
                    if _is_recently_added(event_id) and not has_been_sent(event_id, channel_id, "new_event"):
                        text = _format_new_event_message(event, display_name)
                        _send_to_subscribers(token, subscribers, event, text, base_url)
                        mark_sent(event_id, channel_id, "new_event")
                else:
                    # Existing event — check for changes
                    changed = _detect_changes(old, event)
                    if changed:
                        text = _format_update_message(event, changed, display_name)
                        _send_to_subscribers(token, subscribers, event, text, base_url)

            # Detect cancellations: known future events not returned by the API
            for event_id, event_row in known_future.items():
                if event_id not in seen_ids:
                    if not has_been_sent(event_id, channel_id, "cancelled"):
                        text = _format_cancellation_message(event_row, display_name)
                        for subscriber in subscribers:
                            send_message(token, subscriber, text)
                            time.sleep(0.3)
                        mark_sent(event_id, channel_id, "cancelled")
                    delete_known_event(event_id)


def send_reminders_for_channel(channel: dict) -> None:
    """Send reminders for all events starting tomorrow (London time)."""
    from src.models import get_events_starting_tomorrow

    calendar_ids = _get_calendar_ids(channel)
    subscribers = _get_recipients(channel)
    token = _get_token(channel)
    channel_id = channel["id"]
    base_url = _get_base_url()

    for event in get_events_starting_tomorrow():
        if event["calendar_id"] not in calendar_ids:
            continue
        event_dict = dict(event)
        if has_been_sent(event_dict["event_id"], channel_id, "reminder"):
            continue

        text = _format_reminder_message(event_dict)
        is_all_day = "T" not in (event_dict.get("start_time") or "")
        if is_all_day:
            fake_event = {
                "id": event_dict["event_id"],
                "summary": event_dict.get("summary", ""),
                "start": {"date": event_dict["start_time"]},
                "end": {"date": event_dict.get("end_time") or event_dict["start_time"]},
                "location": event_dict.get("location", "") or "",
                "description": event_dict.get("description", "") or "",
            }
        else:
            fake_event = {
                "id": event_dict["event_id"],
                "summary": event_dict.get("summary", ""),
                "start": {"dateTime": event_dict["start_time"]},
                "end": {"dateTime": event_dict.get("end_time") or event_dict["start_time"]},
                "location": event_dict.get("location", "") or "",
                "description": event_dict.get("description", "") or "",
            }
        gcal_url = _make_gcal_url(fake_event)
        buttons = [[
            {"text": "📅 Google Calendar", "url": gcal_url},
            {"text": "🍎 Apple / Outlook", "url": f"{base_url}/ics/{event_dict['event_id']}?ngrok-skip-browser-warning=true"},
        ]] if base_url else None
        for subscriber in subscribers:
            if buttons:
                send_message_with_buttons(token, subscriber, text, buttons)
            else:
                send_message(token, subscriber, text)
            time.sleep(0.3)
        mark_sent(event_dict["event_id"], channel_id, "reminder")


def run_all_reminders() -> None:
    for channel in load_channels():
        send_reminders_for_channel(channel)
