"""Answers to repeated questions, served without calling the model (ADR 0009).

Only first questions are cached: with a history, the same words can mean something else.
The key includes the version of the bot's content, so new or changed documents (or another
max distance) start a fresh cache; restarting the server does not.
"""

import hashlib
from collections.abc import AsyncIterator
from typing import Any

from django.core.cache import cache
from django.db.models import Count, Max

from bots.models import Bot
from chat.conversation import ChatEvent, ChatRequest
from knowledge.models import Document

CACHE_SECONDS = 24 * 60 * 60
KEY_VERSION = "v1"


async def cached_events(bot: Bot, request: ChatRequest) -> list[ChatEvent] | None:
    if request.history:
        return None
    stored: dict[str, Any] | None = await cache.aget(await _key(bot, request.question))
    if stored is None:
        return None
    return [
        ChatEvent("sources", {"sources": stored["sources"]}),
        ChatEvent("token", {"text": stored["text"]}),
        ChatEvent("done", {"answered": stored["answered"]}),
    ]


async def remembering(
    bot: Bot, request: ChatRequest, events: AsyncIterator[ChatEvent]
) -> AsyncIterator[ChatEvent]:
    """Passes the events through and, if the answer completed, caches it."""
    sources: list[Any] = []
    text = ""
    async for event in events:
        if event.name == "sources":
            sources = event.data["sources"]
        elif event.name == "token":
            text += str(event.data["text"])
        elif event.name == "done" and not request.history:
            stored = {"sources": sources, "text": text, "answered": event.data["answered"]}
            await cache.aset(await _key(bot, request.question), stored, CACHE_SECONDS)
        yield event


async def _key(bot: Bot, question: str) -> str:
    content = await Document.objects.filter(bot=bot).aaggregate(
        latest=Max("updated_at"), total=Count("id")
    )
    latest = content["latest"].timestamp() if content["latest"] else 0
    version = f"{content['total']}:{latest}:{bot.max_distance}"
    normalized = " ".join(question.lower().split()).rstrip("?!. ")
    digest = hashlib.sha256(f"{version}|{normalized}".encode()).hexdigest()
    return f"chat:answer:{KEY_VERSION}:{bot.pk}:{digest}"
