"""
Fetch and print upcoming events from all configured calendars.
Run with:  python scripts/test_calendar_fetch.py
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
from src.calendar_service import fetch_upcoming_events

with open("config/channels.yaml") as f:
    config = yaml.safe_load(f)

for channel in config["channels"]:
    print(f"\nChannel: {channel['id']}")
    calendar_ids = channel.get("calendar_ids", [channel.get("calendar_id")])
    for calendar_id in calendar_ids:
        print(f"  Calendar: {calendar_id}")
        events = fetch_upcoming_events(calendar_id, hours_ahead=720)
        if not events:
            print("    No upcoming events found in the next 30 days.")
        for event in events:
            start = event.get("start", {}).get("dateTime", event.get("start", {}).get("date", "?"))
            print(f"    - {event.get('summary', 'Untitled')} @ {start}")
