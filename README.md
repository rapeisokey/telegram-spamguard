# Telegram Channel SpamGuard Bot

Bot for protecting Telegram channels from spam. Monitors comments in the linked discussion group, rate-limits users, detects links, and automatically demotes and bans violators.

## Features

- Rate limiting: configurable message limit per time window
- Link detection: auto-ban on URLs, t.me links, invites
- Escalating mutes before ban
- Auto-demote admin rights on violation
- Whitelist for trusted users
- Flood alert for channel posts

## Requirements

- Python 3.11+
- Telegram bot token from [@BotFather](https://t.me/BotFather)

## Setup

```bash
pip install -r requirements.txt
cp .env.example .env
```

Fill in `.env`:

```
BOT_TOKEN=your_token
CHANNEL_ID=-1001234567890
GROUP_ID=-1009876543210
TRUSTED_IDS=your_telegram_user_id
```

```bash
python bot.py
```

## Bot permissions

Add the bot as admin in both the channel and the linked discussion group.

**Channel:**
- Delete messages
- Ban users
- Add admins (required for /promote and auto-demote)

**Discussion group:**
- Delete messages
- Ban users

## Commands

All commands are used in the discussion group by replying to a user's message.

| Command | Description |
|---|---|
| `/promote` | Grant post-only rights in the channel (no edit/delete of others) |
| `/demote` | Remove channel rights without ban |
| `/whitelist` | Add user to trusted list |
| `/unban` | Unban user from channel and group |
| `/stats` | Show current bot settings |

## How violations work

| Event | Action |
|---|---|
| Link or invite in message | Delete + instant ban + demote |
| Exceeds rate limit, 1st violation | Delete + mute |
| Exceeds rate limit, 2nd violation | Delete + longer mute |
| Exceeds rate limit, 3rd violation | Delete + ban + demote |

## Configuration

| Variable | Default | Description |
|---|---|---|
| `MAX_MESSAGES` | `3` | Max messages per window |
| `WINDOW_SECONDS` | `60` | Time window in seconds |
| `MUTE_SECONDS` | `600` | Base mute duration (multiplied by violation count) |
| `BAN_AFTER_VIOLATIONS` | `3` | Violations before ban |
| `CHANNEL_FLOOD_THRESHOLD` | `3` | Max channel posts/min before owner alert |
| `TRUSTED_IDS` | — | Comma-separated user IDs, bot ignores them |

## Note on demoting admins

The bot can only demote admins it promoted itself via `/promote`. If an admin was added manually by the channel owner, the bot will ban them but cannot remove their admin rights — that must be done manually.
