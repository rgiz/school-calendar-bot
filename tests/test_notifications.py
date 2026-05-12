"""Tests for notification deduplication logic."""

import pytest
from src.models import init_db, has_been_sent, mark_sent
import os


@pytest.fixture(autouse=True)
def use_test_db(tmp_path, monkeypatch):
    """Point the DB at a temp file for each test."""
    import src.models as models
    test_db = tmp_path / "test_bot.db"
    monkeypatch.setattr(models, "DB_PATH", test_db)
    init_db()


def test_not_sent_initially():
    assert not has_been_sent("event_1", "channel_1", "new_event")


def test_mark_and_check_sent():
    mark_sent("event_1", "channel_1", "new_event")
    assert has_been_sent("event_1", "channel_1", "new_event")


def test_different_notification_type_not_deduped():
    mark_sent("event_1", "channel_1", "new_event")
    assert not has_been_sent("event_1", "channel_1", "reminder")


def test_different_channel_not_deduped():
    mark_sent("event_1", "channel_1", "new_event")
    assert not has_been_sent("event_1", "channel_2", "new_event")
