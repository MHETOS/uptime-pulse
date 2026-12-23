"""Optional Telegram alerts.

Disabled unless BOTH environment variables are set:

    UPTIME_PULSE_TELEGRAM_TOKEN    bot token from @BotFather
    UPTIME_PULSE_TELEGRAM_CHAT_ID  chat/channel id the bot can post to

Tokens are read from the environment only. Never put one in code, in a
config file, or in git history.
"""

from __future__ import annotations

import json
import os
import urllib.request

TOKEN_ENV = "UPTIME_PULSE_TELEGRAM_TOKEN"
CHAT_ENV = "UPTIME_PULSE_TELEGRAM_CHAT_ID"


def configured(env: dict | None = None) -> bool:
    env = os.environ if env is None else env
    return bool(env.get(TOKEN_ENV)) and bool(env.get(CHAT_ENV))


def send_alert(text: str, env: dict | None = None, timeout: float = 10.0) -> bool:
    """Send *text* to Telegram. Returns False (no-op) when not configured."""
    env = os.environ if env is None else env
    if not configured(env):
        return False
    payload = json.dumps({"chat_id": env[CHAT_ENV], "text": text}).encode("utf-8")
    request = urllib.request.Request(
        f"https://api.telegram.org/bot{env[TOKEN_ENV]}/sendMessage",
        data=payload,
        headers={"Content-Type": "application/json"},
        method="POST",
    )
    with urllib.request.urlopen(request, timeout=timeout) as response:
        return 200 <= response.status < 300
