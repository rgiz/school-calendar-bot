"""
Test the new_event_alert template with a real event from the calendar.
Run AFTER Meta has approved the template.
Run with:  python scripts/test_template.py
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
from src.calendar_service import fetch_upcoming_events
from src.whatsapp_service import send_template
from datetime import datetime

with open("config/channels.yaml") as f:
    config = yaml.safe_load(f)

channel = config["channels"][0]
events = fetch_upcoming_events(channel["calendar_id"], hours_ahead=720)

if not events:
    print("No upcoming events found — add one to the calendar first.")
    sys.exit(1)

event = events[0]
start_raw = event.get("start", {}).get("dateTime", event.get("start", {}).get("date", "TBD"))
try:
    dt = datetime.fromisoformat(start_raw)
    start_str = dt.strftime("%A %d %B at %I:%M %p").replace(" 0", " ")
except (ValueError, TypeError):
    start_str = start_raw

params = [
    channel["id"],
    event.get("summary", "Untitled event"),
    start_str,
    event.get("location") or "Location TBC",
]

print(f"Sending template 'new_event_alert' to {channel['whatsapp_group_id']}...")
print(f"Parameters: {params}")
result = send_template(
    to=channel["whatsapp_group_id"],
    template_name="new_event_alert",
    body_parameters=params,
)
print("Response:", result)
