"""Usage limits for a public demo: per visitor per minute and per bot per day (ADR 0009).

Counters live in Django's cache. In production it is a database table, shared by every worker
and surviving restarts within the day.
"""

from dataclasses import dataclass
from datetime import UTC, datetime

from django.conf import settings
from django.core.cache import cache
from django.http import HttpRequest

from chat import messages

MINUTE = 60
DAY = 24 * 60 * 60


@dataclass(frozen=True)
class LimitExceeded:
    message: str
    retry_after_seconds: int


async def check_rate_limit(client_ip: str) -> LimitExceeded | None:
    """Every question counts, cached or not: it protects the server from floods."""
    now = datetime.now(UTC)
    minute_key = f"chat:ip:{client_ip}:{now:%Y%m%d%H%M}"
    if await _hit(minute_key, MINUTE) > settings.CHAT_RATE_LIMIT_PER_MINUTE:
        return LimitExceeded(messages.RATE_LIMITED, retry_after_seconds=MINUTE - now.second)
    return None


async def check_daily_limit(bot_slug: str) -> LimitExceeded | None:
    """Only answers that reach the search and the model count: it protects the free quotas."""
    now = datetime.now(UTC)
    day_key = f"chat:bot:{bot_slug}:{now:%Y%m%d}"
    if await _hit(day_key, DAY) > settings.CHAT_DAILY_LIMIT_PER_BOT:
        seconds_today = now.hour * 3600 + now.minute * 60 + now.second
        return LimitExceeded(messages.DAILY_LIMIT, retry_after_seconds=DAY - seconds_today)
    return None


async def _hit(key: str, timeout: int) -> int:
    await cache.aadd(key, 0, timeout)
    return await cache.aincr(key)


def client_ip(request: HttpRequest) -> str:
    """The visitor's address, trusting X-Forwarded-For only as far as our own proxies.

    Each proxy appends the address it received the request from, so the entry added by the
    outermost trusted proxy is the visitor; anything to its left can be forged by the client.
    """
    proxies = settings.CHAT_TRUSTED_PROXIES
    forwarded = [
        address.strip()
        for address in request.headers.get("X-Forwarded-For", "").split(",")
        if address.strip()
    ]
    if proxies and len(forwarded) >= proxies:
        return forwarded[-proxies]
    return request.META.get("REMOTE_ADDR", "")
