# School Calendar Notification Bot

A self-hosted bot that monitors Google Calendar and sends notifications to parent groups when school events are added, updated, or cancelled. Each year group gets its own Telegram channel and bot.

## Features

- **New event notifications** — pushed within 5 minutes of being added to Google Calendar
- **Event update notifications** — detects changes to title, date/time, or description
- **Cancellation notifications** — detects deleted events and notifies the group
- **Day-before reminders** — sent at 5pm each evening for events the next day
- **Interactive menu** — `/start` in any group shows Term Dates, Week Ahead, Month Ahead
- **Calendar buttons** — every notification includes "Add to Google Calendar" and an Apple/Outlook `.ics` export
- **Multi-channel** — one config file, any number of year groups / channels

---

## Choosing a Messaging Platform

### Telegram (recommended)

Telegram is significantly simpler to set up. There is no business verification, no approval process, and no cost.

- Create a bot in minutes via [@BotFather](https://t.me/BotFather)
- Works in any Telegram group
- Webhook registration is instant

### WhatsApp (advanced)

WhatsApp requires a Meta Business account with formal verification. This is a multi-week process involving business documentation, website review, and phone number approval. It is **not recommended** for personal or small school projects but is documented below for completeness.

---

## Prerequisites

- Python 3.12+
- A Google account with Google Calendar API access
- ngrok (for local hosting) or a public HTTPS server
- A Telegram account (Telegram path) or verified Meta Business account (WhatsApp path)

---

## Setup: Telegram Path

### 1. Clone and install

```bash
git clone https://github.com/your-username/your-repo.git
cd your-repo
python -m venv .venv
.venv\Scripts\activate        # Windows
# source .venv/bin/activate   # macOS/Linux
pip install -r requirements.txt
```

### 2. Create a bot for each year group

1. Open Telegram and message [@BotFather](https://t.me/BotFather)
2. Send `/newbot` and follow the prompts
3. Copy the token (format: `1234567890:ABCdef...`)
4. Repeat for each year group you want to support

### 3. Create Telegram groups

1. Create a Telegram group for each year group (e.g. "Year 2 Dates & Events")
2. Add the corresponding bot to the group
3. Make the bot an **admin** — it needs permission to send messages and read messages to respond to `/start`

### 4. Get group chat IDs

Run:
```bash
python scripts/get_chat_id.py
```

This polls each bot's recent messages. Send a message in each group, then run the script to see the chat ID (a negative integer like `-1001234567890`).

### 5. Set up Google Calendar

#### Enable the API

1. Go to [Google Cloud Console](https://console.cloud.google.com/)
2. Create a new project (or use an existing one)
3. Enable the **Google Calendar API**
4. Go to **APIs & Services → Credentials → Create Credentials → OAuth client ID**
5. Choose **Desktop app**
6. Download the JSON file and save it as `credentials/google_credentials.json`

#### Authenticate

```bash
python scripts/auth_google.py
```

This opens a browser for OAuth consent. After approving, `credentials/google_token.json` is created. Both files are gitignored.

#### Get calendar IDs

1. Open [Google Calendar](https://calendar.google.com)
2. Click the three dots next to a calendar → **Settings and sharing**
3. Scroll to **Integrate calendar** → copy the **Calendar ID** (looks like `abc123@group.calendar.google.com`)

You can have a shared whole-school calendar and per-year-group calendars — events from all of them are merged and deduplicated per channel.

### 6. Configure channels

```bash
cp config/channels.example.yaml config/channels.yaml
```

Edit `config/channels.yaml`:

```yaml
channels:
  - id: "Y2"
    name: "Year 2"
    telegram_chat_id: "-1001234567890"
    calendar_ids:
      - "shared_school_calendar_id@group.calendar.google.com"
      - "year2_calendar_id@group.calendar.google.com"
    event_types:
      - name: "default"
        reminder_hours_before: 24
```

### 7. Configure environment variables

```bash
cp .env.example .env
```

Edit `.env`:

```dotenv
TELEGRAM_BOT_TOKEN_Y2=1234567890:ABCdef...
TELEGRAM_BOT_TOKEN_R=0987654321:XYZabc...

GOOGLE_CREDENTIALS_FILE=credentials/google_credentials.json
GOOGLE_TOKEN_FILE=credentials/google_token.json

WEBHOOK_HOST=0.0.0.0
WEBHOOK_PORT=8000
WEBHOOK_BASE_URL=https://your-ngrok-domain.ngrok-free.dev
POLL_INTERVAL_MINUTES=5
```

The env var name must match the channel `id` uppercased: `id: "Y2"` → `TELEGRAM_BOT_TOKEN_Y2`.

### 8. Set up ngrok (local hosting)

1. Sign up at [ngrok.com](https://ngrok.com) (free tier is sufficient)
2. Claim a **free static domain** in your ngrok dashboard
3. Download ngrok and run:

```bash
ngrok http --domain=your-static-domain.ngrok-free.dev 8000
```

Set `WEBHOOK_BASE_URL` in `.env` to `https://your-static-domain.ngrok-free.dev`.

For production, any public HTTPS server works — replace ngrok with your host's URL.

### 9. Register webhooks

```bash
python scripts/register_webhooks.py
```

This registers the webhook URL and `/start` command for every bot in `channels.yaml`. Re-run this any time you add a new channel or the URL changes.

### 10. Run the bot

```bash
python main.py
```

The bot starts polling Google Calendar every 5 minutes and listens for Telegram webhook events. Send `/start` in any configured group to open the menu.

---

## Setup: WhatsApp Path

> **Warning:** This path requires Meta Business verification, which is a multi-week process involving business documentation, a publicly accessible website, and phone number approval via Meta's review team. It is not suitable for personal or informal use.

### Requirements

- A **Meta Business account** at [business.facebook.com](https://business.facebook.com)
- A verified business with an approved display name
- A dedicated phone number (cannot be in active use on WhatsApp)
- A public HTTPS webhook URL before Meta will approve the app

### Steps (overview)

1. Create a Meta Developer account at [developers.facebook.com](https://developers.facebook.com)
2. Create a **Business app** and add the **WhatsApp** product
3. Complete **Business Verification** — submit legal documents, wait for approval (days to weeks)
4. Register and verify your phone number in the WhatsApp Manager
5. Apply for a permanent access token (the test token expires after 24 hours)
6. Set up your webhook URL and verify it with Meta using `META_WEBHOOK_VERIFY_TOKEN`
7. Add the Meta env vars to `.env` (see `.env.example`)

The `src/whatsapp_service.py` module is already present in the codebase for those who complete this path. You would need to update `src/notification_manager.py` and `src/webhook_handler.py` to route through WhatsApp instead of Telegram.

---

## Adding a new year group (Telegram)

1. Create a new bot via @BotFather, copy the token
2. Create a Telegram group, add the bot as admin
3. Run `python scripts/get_chat_id.py` to find the group's chat ID
4. Create a Google Calendar for that year group, copy the calendar ID
5. Add a new block to `config/channels.yaml`
6. Add `TELEGRAM_BOT_TOKEN_XX=...` to `.env`
7. Run `python scripts/register_webhooks.py`
8. Restart `python main.py`

---

## Project structure

```
├── main.py                     # Entry point — starts scheduler + webhook server
├── config/
│   ├── channels.yaml           # Your channel config (gitignored)
│   └── channels.example.yaml  # Template — copy and edit
├── credentials/                # Gitignored — put Google credentials here
│   └── README.txt
├── scripts/
│   ├── auth_google.py          # One-time Google OAuth flow
│   ├── get_chat_id.py          # Discover Telegram group chat IDs
│   ├── register_webhooks.py    # Register Telegram webhooks + /start command
│   └── send_test.py            # Send a test message to verify setup
├── src/
│   ├── calendar_service.py     # Google Calendar API wrapper
│   ├── ics_service.py          # ICS file generation for Apple/Outlook
│   ├── menu_handler.py         # Telegram inline menu (Term Dates, Week/Month Ahead)
│   ├── models.py               # SQLite schema and query helpers
│   ├── notification_manager.py # Core poll-and-notify logic
│   ├── scheduler.py            # APScheduler job definitions
│   ├── telegram_service.py     # Telegram Bot API wrapper
│   ├── webhook_handler.py      # FastAPI routes
│   └── whatsapp_service.py     # WhatsApp Cloud API wrapper (unused by default)
├── .env                        # Your secrets (gitignored)
├── .env.example                # Template — copy to .env
└── requirements.txt
```

---

## How notifications work

| Trigger | Notification |
|---|---|
| New event added to Google Calendar | `📢 New event — [Channel Name]` |
| Event title/date/description edited | `✏️ Event updated — [Channel Name]` |
| Event deleted from Google Calendar | `❌ Event cancelled — [Channel Name]` |
| 5pm the day before any event | `⏰ Reminder — tomorrow!` |

The bot uses a local SQLite database (`bot.db`) to track which events have been seen and which notifications have been sent, preventing duplicate messages. This file is gitignored.

---

## Running in production

For always-on hosting, consider:

- **A cheap VPS** (e.g. Hetzner CAX11, ~€4/month) with the bot running under `systemd`
- **Railway / Render** — free-tier PaaS, runs Python services with persistent storage
- Replace ngrok with your server's real domain — set `WEBHOOK_BASE_URL` accordingly and re-run `register_webhooks.py`

A `systemd` service example:

```ini
[Unit]
Description=School Calendar Bot
After=network.target

[Service]
WorkingDirectory=/home/user/school-calendar-bot
ExecStart=/home/user/school-calendar-bot/.venv/bin/python main.py
Restart=always
EnvironmentFile=/home/user/school-calendar-bot/.env

[Install]
WantedBy=multi-user.target
```
