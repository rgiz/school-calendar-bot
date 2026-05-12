"""
get_chat_id.py — Find the Telegram chat ID for each channel's group.

Steps:
1. Add the bot to the Telegram group
2. Send any message in the group (e.g. "hello")
3. Run this script — it will print the chat ID for each bot

Usage:
    python scripts/get_chat_id.py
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


def get_updates(token: str) -> list[dict]:
    url = f"https://api.telegram.org/bot{token}/getUpdates"
    with httpx.Client() as client:
        response = client.get(url)
        response.raise_for_status()
    return response.json().get("result", [])


def main():
    with CHANNELS_CONFIG.open() as f:
        data = yaml.safe_load(f)

    for channel in data.get("channels", []):
        channel_id = channel["id"]
        env_var = f"TELEGRAM_BOT_TOKEN_{channel_id.upper()}"
        token = os.getenv(env_var)

        if not token:
            print(f"[{channel_id}] No token found in env ({env_var}) — skipping")
            continue

        updates = get_updates(token)
        if not updates:
            print(f"[{channel_id}] No updates — add the bot to the group and send a message first")
            continue

        seen: set = set()
        for update in updates:
            for key in ("message", "my_chat_member"):
                msg = update.get(key)
                if not msg:
                    continue
                chat = msg.get("chat", {})
                cid = chat.get("id")
                title = chat.get("title") or chat.get("username") or "DM"
                if cid and cid not in seen:
                    seen.add(cid)
                    print(f"[{channel_id}] Chat: '{title}'  →  ID: {cid}")


if __name__ == "__main__":
    main()
