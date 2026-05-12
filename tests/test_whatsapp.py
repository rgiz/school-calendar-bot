"""Tests for whatsapp_service.py"""

from unittest.mock import patch, MagicMock
from src.whatsapp_service import format_event_message, send_text


def test_format_event_message_basic():
    event = {
        "summary": "Team Meeting",
        "start": {"dateTime": "2026-05-08T10:00:00+00:00"},
    }
    msg = format_event_message(event, prefix="🆕 New event:\n\n")
    assert "Team Meeting" in msg
    assert "🆕 New event" in msg


def test_format_event_message_all_day():
    event = {
        "summary": "All Day Event",
        "start": {"date": "2026-05-09"},
    }
    msg = format_event_message(event)
    assert "All Day Event" in msg


def test_send_text_calls_api():
    mock_response = MagicMock()
    mock_response.json.return_value = {"messages": [{"id": "abc123"}]}

    with patch("src.whatsapp_service.httpx.Client") as mock_client_cls:
        mock_client = MagicMock()
        mock_client.__enter__ = MagicMock(return_value=mock_client)
        mock_client.__exit__ = MagicMock(return_value=False)
        mock_client.post.return_value = mock_response
        mock_client_cls.return_value = mock_client

        result = send_text("1234567890", "Hello!")

    assert mock_client.post.called
