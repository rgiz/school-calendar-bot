"""
calendar_service.py — Google Calendar API interaction.

Handles OAuth2 auth and fetching events from one or more calendar IDs.
"""

import os
from datetime import datetime, timezone, timedelta
from pathlib import Path

from google.auth.transport.requests import Request
from google.oauth2.credentials import Credentials
from google_auth_oauthlib.flow import InstalledAppFlow
from googleapiclient.discovery import build

SCOPES = ["https://www.googleapis.com/auth/calendar.readonly"]


def _get_credentials() -> Credentials:
    credentials_file = os.getenv("GOOGLE_CREDENTIALS_FILE", "credentials/google_credentials.json")
    token_file = os.getenv("GOOGLE_TOKEN_FILE", "credentials/google_token.json")

    creds = None
    if Path(token_file).exists():
        creds = Credentials.from_authorized_user_file(token_file, SCOPES)

    if not creds or not creds.valid:
        if creds and creds.expired and creds.refresh_token:
            creds.refresh(Request())
        else:
            flow = InstalledAppFlow.from_client_secrets_file(credentials_file, SCOPES)
            creds = flow.run_local_server(port=0)
        Path(token_file).write_text(creds.to_json())

    return creds


def get_calendar_service():
    return build("calendar", "v3", credentials=_get_credentials())


def fetch_upcoming_events(calendar_id: str, hours_ahead: int = 48) -> list[dict]:
    """Return events starting within the next `hours_ahead` hours."""
    service = get_calendar_service()
    now = datetime.now(timezone.utc)
    time_min = now.isoformat()
    time_max = (now + timedelta(hours=hours_ahead)).isoformat()

    result = (
        service.events()
        .list(
            calendarId=calendar_id,
            timeMin=time_min,
            timeMax=time_max,
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    return result.get("items", [])


def fetch_events_for_date(calendar_id: str, date: datetime) -> list[dict]:
    """Return all events on a specific calendar date."""
    service = get_calendar_service()
    day_start = date.replace(hour=0, minute=0, second=0, microsecond=0, tzinfo=timezone.utc)
    day_end = day_start + timedelta(days=1)

    result = (
        service.events()
        .list(
            calendarId=calendar_id,
            timeMin=day_start.isoformat(),
            timeMax=day_end.isoformat(),
            singleEvents=True,
            orderBy="startTime",
        )
        .execute()
    )
    return result.get("items", [])
