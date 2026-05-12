"""
models.py — SQLite schema and query helpers.

Tables:
  sent_notifications  — deduplication log so we never double-send
  channels            — loaded from channels.yaml, cached here
"""

import sqlite3
from datetime import datetime
from pathlib import Path

DB_PATH = Path("bot.db")


def get_connection() -> sqlite3.Connection:
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    return conn


def init_db() -> None:
    """Create tables if they don't exist."""
    with get_connection() as conn:
        conn.executescript("""
            CREATE TABLE IF NOT EXISTS sent_notifications (
                id              INTEGER PRIMARY KEY AUTOINCREMENT,
                event_id        TEXT NOT NULL,
                channel_id      TEXT NOT NULL,
                notification_type TEXT NOT NULL,
                sent_at         TEXT NOT NULL
            );

            CREATE UNIQUE INDEX IF NOT EXISTS uq_notification
                ON sent_notifications (event_id, channel_id, notification_type);

            CREATE TABLE IF NOT EXISTS known_events (
                event_id        TEXT PRIMARY KEY,
                calendar_id     TEXT NOT NULL,
                summary         TEXT,
                description     TEXT,
                start_time      TEXT,
                end_time        TEXT,
                event_type      TEXT,
                first_seen_at   TEXT NOT NULL
            );
        """)
        # Migrate existing DBs that lack the description column
        try:
            conn.execute("ALTER TABLE known_events ADD COLUMN description TEXT")
        except Exception:
            pass


def has_been_sent(event_id: str, channel_id: str, notification_type: str) -> bool:
    with get_connection() as conn:
        row = conn.execute(
            """SELECT 1 FROM sent_notifications
               WHERE event_id = ? AND channel_id = ? AND notification_type = ?""",
            (event_id, channel_id, notification_type),
        ).fetchone()
    return row is not None


def mark_sent(event_id: str, channel_id: str, notification_type: str) -> None:
    with get_connection() as conn:
        conn.execute(
            """INSERT OR IGNORE INTO sent_notifications
               (event_id, channel_id, notification_type, sent_at)
               VALUES (?, ?, ?, ?)""",
            (event_id, channel_id, notification_type, datetime.utcnow().isoformat()),
        )


def get_known_event(event_id: str) -> dict | None:
    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM known_events WHERE event_id = ?", (event_id,)
        ).fetchone()
    return dict(row) if row else None


def delete_known_event(event_id: str) -> None:
    """Remove an event and its notification history (used on cancellation)."""
    with get_connection() as conn:
        conn.execute("DELETE FROM known_events WHERE event_id = ?", (event_id,))
        conn.execute("DELETE FROM sent_notifications WHERE event_id = ?", (event_id,))


def get_known_future_events_for_calendar(calendar_id: str) -> list[dict]:
    """Return all known events with start_time >= today for a given calendar."""
    today = datetime.utcnow().date().isoformat()
    with get_connection() as conn:
        rows = conn.execute(
            "SELECT * FROM known_events WHERE calendar_id = ? AND start_time >= ?",
            (calendar_id, today),
        ).fetchall()
    return [dict(r) for r in rows]


def upsert_known_event(event: dict, calendar_id: str) -> dict | None:
    """
    Insert or update event details.
    Returns the previous row (before update) if the event already existed, else None.
    """
    old = get_known_event(event["id"])
    description = event.get("description", "") or ""
    start_time = event.get("start", {}).get("dateTime", event.get("start", {}).get("date"))
    end_time = event.get("end", {}).get("dateTime", event.get("end", {}).get("date"))
    event_type = event.get("extendedProperties", {}).get("private", {}).get("event_type", "")

    with get_connection() as conn:
        if old is None:
            conn.execute(
                """INSERT OR IGNORE INTO known_events
                   (event_id, calendar_id, summary, description, start_time, end_time, event_type, first_seen_at)
                   VALUES (?, ?, ?, ?, ?, ?, ?, ?)""",
                (
                    event["id"],
                    calendar_id,
                    event.get("summary", ""),
                    description,
                    start_time,
                    end_time,
                    event_type,
                    datetime.utcnow().isoformat(),
                ),
            )
        else:
            conn.execute(
                """UPDATE known_events SET
                   summary = ?, description = ?, start_time = ?, end_time = ?, event_type = ?
                   WHERE event_id = ?""",
                (event.get("summary", ""), description, start_time, end_time, event_type, event["id"]),
            )
    return old


def get_events_starting_tomorrow() -> list[sqlite3.Row]:
    """Return known events whose start date is tomorrow (London time)."""
    import zoneinfo
    from datetime import timedelta
    london = zoneinfo.ZoneInfo("Europe/London")
    tomorrow = (datetime.now(london) + timedelta(days=1)).strftime("%Y-%m-%d")
    with get_connection() as conn:
        return conn.execute(
            "SELECT * FROM known_events WHERE start_time LIKE ?",
            (f"{tomorrow}%",),
        ).fetchall()
