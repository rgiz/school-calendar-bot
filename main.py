"""
main.py — Entry point.

Starts the APScheduler background jobs and the FastAPI/Uvicorn webhook server.
Run with:  python main.py
"""

import logging
import os

import uvicorn
from dotenv import load_dotenv

load_dotenv()

from src.models import init_db
from src.scheduler import build_scheduler
from src.webhook_handler import app  # FastAPI app

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s — %(message)s",
)
logger = logging.getLogger(__name__)


def main() -> None:
    logger.info("Initialising database...")
    init_db()

    logger.info("Starting scheduler...")
    scheduler = build_scheduler()
    scheduler.start()

    host = os.getenv("WEBHOOK_HOST", "0.0.0.0")
    port = int(os.getenv("WEBHOOK_PORT", "8000"))
    logger.info("Starting webhook server on %s:%s", host, port)

    # Uvicorn runs the FastAPI app; scheduler runs in background thread
    uvicorn.run(app, host=host, port=port, log_level="info")


if __name__ == "__main__":
    main()
