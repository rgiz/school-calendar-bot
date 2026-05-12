"""
One-time Google OAuth flow. Run this to generate google_token.json.
Run with:  python scripts/auth_google.py
"""

import sys
import os
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from src.calendar_service import get_calendar_service

print("Authenticating with Google...")
service = get_calendar_service()

# List available calendars so you can find your calendar IDs
print("\nCalendars available to this account:\n")
calendars = service.calendarList().list().execute()
for cal in calendars.get("items", []):
    print(f"  Name:        {cal['summary']}")
    print(f"  Calendar ID: {cal['id']}")
    print()

print("Copy the Calendar ID above into config/channels.yaml")
