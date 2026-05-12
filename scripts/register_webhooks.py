"""
register_webhooks.py — Register the Telegram webhook URL for each channel's bot.

Run this once after setting up ngrok, and again any time the URL changes.

Usage:
    python scripts/register_webhooks.py
"""

import os
import sys
import httpx
from pathlib import Path
from dotenv import load_dotenv

load_dotenv()
sys.path.insert(0, str(Path(__file__).parent.parent))

import yaml

CHANNELS_CONFIG = Path("config/channels.yaml")


def set_webhook(token: str, url: str) -> dict:
    with httpx.Client() as client:
        response = client.post(
            f"https://api.telegram.org/bot{token}/setWebhook",
            json={"url": url},
        )
        response.raise_for_status()
    return response.json()


def set_commands(token: str, chat_id: str) -> dict:
    with httpx.Client() as client:
        response = client.post(
            f"https://api.telegram.org/bot{token}/setMyCommands",
            json={
                "commands": [{"command": "start", "description": "Show the menu"}],
                "scope": {"type": "chat", "chat_id": int(chat_id)},
            },
        )
        response.raise_for_status()
    return response.json()


def main():
    base_url = os.getenv("WEBHOOK_BASE_URL", "").rstrip("/")
    if not base_url:
        print("ERROR: WEBHOOK_BASE_URL not set in .env")
        sys.exit(1)

    with CHANNELS_CONFIG.open() as f:
        data = yaml.safe_load(f)

    for channel in data.get("channels", []):
        channel_id = channel["id"]
        env_var = f"TELEGRAM_BOT_TOKEN_{channel_id.upper()}"
        token = os.getenv(env_var)

        if not token:
            print(f"[{channel_id}] No token found ({env_var}) — skipping")
            continue

        webhook_url = f"{base_url}/webhook/{channel_id}"
        result = set_webhook(token, webhook_url)
        if result.get("ok"):
            print(f"[{channel_id}] Webhook set → {webhook_url}")
        else:
            print(f"[{channel_id}] Webhook FAILED: {result}")

        chat_id = str(channel.get("telegram_chat_id", ""))
        if chat_id:
            result = set_commands(token, chat_id)
            if result.get("ok"):
                print(f"[{channel_id}] /start command registered for chat {chat_id}")
            else:
                print(f"[{channel_id}] Commands FAILED: {result}")


if __name__ == "__main__":
    main()
