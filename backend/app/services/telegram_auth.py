"""Sign-in from the Telegram Mini App: checking that `initData` really comes from Telegram.

The algorithm is described at https://core.telegram.org/bots/webapps#validating-data-received-via-the-mini-app
(checked 2026-12-22). The bot token serves only as the key of this check; the Bot API is never called.
"""

from __future__ import annotations

import hashlib
import hmac
import json
import logging
from datetime import UTC, datetime, timedelta
from urllib.parse import parse_qsl

logger = logging.getLogger(__name__)

# The time is that of Telegram's server. Data from the future means that the clock of this one is slow.
CLOCK_SKEW = timedelta(minutes=5)


class InitDataError(Exception):
    """The data is damaged, forged or too old. `code` says which."""

    def __init__(self, code: str) -> None:
        super().__init__(code)
        self.code = code


def telegram_user_id(init_data: str, bot_token: str, *, now: datetime, max_age: timedelta) -> int:
    """Id of the Telegram user who opened the Mini App, or InitDataError.

    `telegram_data_invalid` — not signed by our bot's token; `telegram_data_expired` — an old copy.
    """
    try:
        fields = dict(parse_qsl(init_data, keep_blank_values=True, strict_parsing=True))
    except ValueError:
        raise InitDataError("telegram_data_invalid") from None
    received = fields.pop("hash", "")
    if not hmac.compare_digest(sign(fields, bot_token).encode(), received.encode()):
        raise InitDataError("telegram_data_invalid")
    try:
        issued_at = datetime.fromtimestamp(int(fields["auth_date"]), UTC)
        user_id = json.loads(fields["user"])["id"]
    except (KeyError, TypeError, ValueError, OverflowError, OSError):
        raise InitDataError("telegram_data_invalid") from None
    if not isinstance(user_id, int) or isinstance(user_id, bool):
        raise InitDataError("telegram_data_invalid")
    if issued_at > now + CLOCK_SKEW:
        logger.warning("Telegram data from the future: this server's clock is %s behind", issued_at - now)
    if not now - max_age <= issued_at <= now + CLOCK_SKEW:
        raise InitDataError("telegram_data_expired")
    return user_id


def sign(fields: dict[str, str], bot_token: str) -> str:
    """The `hash` Telegram computes over all other fields, sorted by name, one `name=value` per line."""
    lines = "\n".join(f"{name}={value}" for name, value in sorted(fields.items()))
    secret = hmac.new(b"WebAppData", bot_token.encode(), hashlib.sha256).digest()
    return hmac.new(secret, lines.encode(), hashlib.sha256).hexdigest()
