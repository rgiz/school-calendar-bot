"""
webhook_handler.py — FastAPI app for Telegram Bot webhooks (one per channel).

Responsibilities:
  1. POST /webhook/{channel_id} — receive Telegram updates for that channel's bot
  2. GET  /ics/{event_id}       — serve ICS calendar files for Add to Calendar buttons
"""

import os
import logging
from fastapi import FastAPI, Request, HTTPException
from fastapi.responses import StreamingResponse
import io

from src.menu_handler import handle_inbound_message, handle_menu_reply, _get_events_for_scope
from src.ics_service import generate_ics, generate_combined_ics
from src.notification_manager import load_channels

logger = logging.getLogger(__name__)
app = FastAPI()


def _get_token(channel_id: str) -> str:
    token = os.getenv(f"TELEGRAM_BOT_TOKEN_{channel_id.upper()}")
    if not token:
        raise HTTPException(status_code=404, detail=f"Unknown channel: {channel_id}")
    return token


@app.post("/webhook/{channel_id}")
async def receive_webhook(channel_id: str, request: Request) -> dict:
    """Handle Telegram updates for a specific channel's bot."""
    token = _get_token(channel_id)
    body = await request.json()

    try:
        if "callback_query" in body:
            cq = body["callback_query"]
            chat_id = cq["message"]["chat"]["id"]
            reply_id = cq.get("data", "")
            cq_id = cq["id"]
            handle_menu_reply(token, chat_id, reply_id, cq_id)

        elif "message" in body:
            message = body["message"]
            chat_id = message["chat"]["id"]
            handle_inbound_message(token, chat_id, message)

    except Exception as exc:
        logger.exception("Error processing webhook payload: %s", exc)

    return {"ok": True}


@app.get("/ics/batch/{channel_id}/{scope}")
async def serve_batch_ics(channel_id: str, scope: str) -> StreamingResponse:
    """Serve a combined ICS file for all events in a channel scope (for Apple/Outlook users)."""
    if scope not in ("term_dates", "week_ahead", "month_ahead"):
        raise HTTPException(status_code=400, detail="Invalid scope")

    channels = load_channels()
    channel = next((c for c in channels if c["id"].upper() == channel_id.upper()), None)
    if not channel:
        raise HTTPException(status_code=404, detail="Channel not found")

    events, _ = _get_events_for_scope(channel, scope)
    for event in events:
        event.pop("_calendar_id", None)

    ics_bytes = generate_combined_ics(events)
    filename = f"{channel_id}_{scope}.ics"
    return StreamingResponse(
        io.BytesIO(ics_bytes),
        media_type="text/calendar",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )


@app.get("/ics/{event_id}")
async def serve_ics(event_id: str) -> StreamingResponse:
    """Serve an ICS file for a given event ID so users can add it to their calendar."""
    from src.models import get_connection

    with get_connection() as conn:
        row = conn.execute(
            "SELECT * FROM known_events WHERE event_id = ?", (event_id,)
        ).fetchone()

    if not row:
        raise HTTPException(status_code=404, detail="Event not found")

    ics_bytes = generate_ics(dict(row))
    filename = f"event_{event_id[:8]}.ics"
    return StreamingResponse(
        io.BytesIO(ics_bytes),
        media_type="text/calendar",
        headers={"Content-Disposition": f"attachment; filename={filename}"},
    )
