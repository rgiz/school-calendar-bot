"""
scheduler.py — APScheduler jobs.

Jobs:
  - poll_job:     runs every POLL_INTERVAL_MINUTES, checks for new calendar events
  - reminder_job: runs every 30 minutes, sends reminders whose window is due
"""

import os
import logging
from apscheduler.schedulers.background import BackgroundScheduler
from apscheduler.triggers.interval import IntervalTrigger
from apscheduler.triggers.cron import CronTrigger

from src.notification_manager import poll_and_notify, run_all_reminders

logger = logging.getLogger(__name__)


def build_scheduler() -> BackgroundScheduler:
    scheduler = BackgroundScheduler(timezone="UTC")

    poll_minutes = int(os.getenv("POLL_INTERVAL_MINUTES", "5"))

    scheduler.add_job(
        poll_and_notify,
        trigger=IntervalTrigger(minutes=poll_minutes),
        id="poll_job",
        name="Poll Google Calendar for new events",
        replace_existing=True,
    )

    scheduler.add_job(
        run_all_reminders,
        trigger=CronTrigger(hour=17, minute=0, timezone="Europe/London"),
        id="reminder_job",
        name="Send due event reminders",
        replace_existing=True,
    )

    return scheduler
