"""Tests for calendar_service.py"""

from unittest.mock import MagicMock, patch
from src.calendar_service import fetch_upcoming_events


def test_fetch_upcoming_events_returns_list():
    mock_events = [
        {"id": "1", "summary": "Test Event", "start": {"dateTime": "2026-05-08T10:00:00Z"}}
    ]
    mock_service = MagicMock()
    mock_service.events().list().execute.return_value = {"items": mock_events}

    with patch("src.calendar_service.get_calendar_service", return_value=mock_service):
        result = fetch_upcoming_events("test_calendar_id", hours_ahead=24)

    assert result == mock_events


def test_fetch_upcoming_events_empty():
    mock_service = MagicMock()
    mock_service.events().list().execute.return_value = {}

    with patch("src.calendar_service.get_calendar_service", return_value=mock_service):
        result = fetch_upcoming_events("test_calendar_id")

    assert result == []
