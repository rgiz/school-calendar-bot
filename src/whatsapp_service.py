"""
whatsapp_service.py — Meta Cloud API messaging.

Sends text messages and interactive list menus to WhatsApp groups/channels.
"""

import os
import httpx


def _base_url() -> str:
    version = os.getenv("META_API_VERSION", "v19.0")
    phone_id = os.getenv("META_PHONE_NUMBER_ID")
    return f"https://graph.facebook.com/{version}/{phone_id}/messages"


def _headers() -> dict:
    return {
        "Authorization": f"Bearer {os.getenv('META_ACCESS_TOKEN')}",
        "Content-Type": "application/json",
    }


def send_text(to: str, body: str) -> dict:
    """Send a plain text message to a WhatsApp ID (group or individual)."""
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "text",
        "text": {"body": body},
    }
    with httpx.Client() as client:
        response = client.post(_base_url(), headers=_headers(), json=payload)
        response.raise_for_status()
    return response.json()


def send_template(
    to: str,
    template_name: str,
    body_parameters: list[str],
    language_code: str = "en_GB",
    button_url_suffix: str | None = None,
) -> dict:
    """
    Send a pre-approved WhatsApp message template.
    Use this for all bot-initiated notifications (outside the 24h conversation window).

    body_parameters:    list of strings matching {{1}}, {{2}}, ... in the template body.
    button_url_suffix:  if the template has a URL button with a variable suffix, pass it here.
    """
    components = [
        {
            "type": "body",
            "parameters": [{"type": "text", "text": p} for p in body_parameters],
        }
    ]

    if button_url_suffix is not None:
        components.append({
            "type": "button",
            "sub_type": "url",
            "index": "0",
            "parameters": [{"type": "text", "text": button_url_suffix}],
        })

    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "template",
        "template": {
            "name": template_name,
            "language": {"code": language_code},
            "components": components,
        },
    }
    with httpx.Client() as client:
        response = client.post(_base_url(), headers=_headers(), json=payload)
        response.raise_for_status()
    return response.json()


def send_interactive_list(to: str, body: str, button_label: str, sections: list[dict]) -> dict:
    """
    Send an interactive list message (for the calendar query menu).

    sections format:
      [{"title": "Options", "rows": [{"id": "today", "title": "Today's events"}, ...]}]
    """
    payload = {
        "messaging_product": "whatsapp",
        "to": to,
        "type": "interactive",
        "interactive": {
            "type": "list",
            "body": {"text": body},
            "action": {
                "button": button_label,
                "sections": sections,
            },
        },
    }
    with httpx.Client() as client:
        response = client.post(_base_url(), headers=_headers(), json=payload)
        response.raise_for_status()
    return response.json()


def format_event_message(event: dict, prefix: str = "") -> str:
    """Build a human-readable event notification string."""
    summary = event.get("summary", "Untitled event")
    start = event.get("start", {})
    start_str = start.get("dateTime", start.get("date", "TBD"))

    # Parse to a friendly format if possible
    try:
        from datetime import datetime
        dt = datetime.fromisoformat(start_str)
        start_str = dt.strftime("%A %d %B at %I:%M %p").replace(" 0", " ")
    except (ValueError, TypeError):
        pass

    location = event.get("location", "")
    description = event.get("description", "")

    lines = [f"{prefix}*{summary}*", f"📅 {start_str}"]
    if location:
        lines.append(f"📍 {location}")
    if description:
        lines.append(f"\n{description}")

    return "\n".join(lines)
