"""
End-to-end test: fetches events from all configured calendars and sends
a WhatsApp notification for each one to the configured whatsapp_group_id.
Run with:  python scripts/test_end_to_end.py
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import yaml
from src.calendar_service import fetch_upcoming_events
from src.whatsapp_service import send_text, format_event_message

with open("config/channels.yaml") as f:
    config = yaml.safe_load(f)

for channel in config["channels"]:
    print(f"\nChannel: {channel['id']}")
    events = fetch_upcoming_events(channel["calendar_id"], hours_ahead=720)
    if not events:
        print("  No upcoming events.")
        continue
    for event in events:
        message = format_event_message(event, prefix="🆕 New event added:\n\n")
        print(f"  Sending: {event.get('summary')}...")
        result = send_text(channel["whatsapp_group_id"], message)
        print(f"  Response: {result}")
