"""
ics_service.py — Generate ICS calendar files from event data.

Used by the /ics/{event_id} endpoint to serve Add-to-Calendar files.
"""

from datetime import datetime, timezone
from icalendar import Calendar, Event
import uuid


def generate_ics(event_row: dict) -> bytes:
    """
    Generate an ICS file from a known_events DB row.

    event_row keys: event_id, summary, start_time, end_time, calendar_id
    """
    cal = Calendar()
    cal.add("prodid", "-//WhatsApp Calendar Bot//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")

    evt = Event()
    evt.add("uid", event_row.get("event_id", str(uuid.uuid4())))
    evt.add("summary", event_row.get("summary", "Event"))

    start_raw = event_row.get("start_time", "")
    end_raw = event_row.get("end_time", "")

    try:
        start_dt = datetime.fromisoformat(start_raw)
        if start_dt.tzinfo is None:
            start_dt = start_dt.replace(tzinfo=timezone.utc)
        evt.add("dtstart", start_dt)
    except (ValueError, TypeError):
        evt.add("dtstart", datetime.now(timezone.utc))

    try:
        end_dt = datetime.fromisoformat(end_raw)
        if end_dt.tzinfo is None:
            end_dt = end_dt.replace(tzinfo=timezone.utc)
        evt.add("dtend", end_dt)
    except (ValueError, TypeError):
        pass

    evt.add("dtstamp", datetime.now(timezone.utc))

    cal.add_component(evt)
    return cal.to_ical()


def generate_combined_ics(events: list[dict]) -> bytes:
    """
    Generate a single ICS file containing multiple Google Calendar API events.

    events is a list of Google Calendar API event dicts with 'start', 'end', etc.
    """
    from datetime import date as date_type

    cal = Calendar()
    cal.add("prodid", "-//School Calendar Bot//EN")
    cal.add("version", "2.0")
    cal.add("calscale", "GREGORIAN")
    cal.add("method", "PUBLISH")

    for event in events:
        evt = Event()
        evt.add("uid", event.get("id", str(uuid.uuid4())))
        evt.add("summary", event.get("summary", "Event"))

        start = event.get("start", {})
        end = event.get("end", {})
        is_all_day = "date" in start and "dateTime" not in start

        try:
            if is_all_day:
                start_d = datetime.strptime(start["date"], "%Y-%m-%d").date()
                end_raw = end.get("date", "")
                end_d = datetime.strptime(end_raw, "%Y-%m-%d").date() if end_raw else start_d
                evt.add("dtstart", start_d)
                evt.add("dtend", end_d)
            else:
                start_dt = datetime.fromisoformat(start["dateTime"])
                if start_dt.tzinfo is None:
                    start_dt = start_dt.replace(tzinfo=timezone.utc)
                evt.add("dtstart", start_dt)
                end_raw = end.get("dateTime", "")
                if end_raw:
                    end_dt = datetime.fromisoformat(end_raw)
                    if end_dt.tzinfo is None:
                        end_dt = end_dt.replace(tzinfo=timezone.utc)
                    evt.add("dtend", end_dt)
        except (ValueError, TypeError, KeyError):
            evt.add("dtstart", datetime.now(timezone.utc))

        if event.get("location"):
            evt.add("location", event["location"])
        if event.get("description"):
            evt.add("description", event["description"])

        evt.add("dtstamp", datetime.now(timezone.utc))
        cal.add_component(evt)

    return cal.to_ical()
