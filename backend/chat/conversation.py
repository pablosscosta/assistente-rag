"""From a visitor's question to a stream of answer events (ADR 0009).

The flow: validate the request, search the bot's documents, keep only chunks close enough to
the question and, if none is left, answer "not found" without calling the model.
"""

import json
import logging
from collections.abc import AsyncIterator
from dataclasses import dataclass
from typing import Any

from asgiref.sync import sync_to_async
from django.conf import settings

from bots.models import Bot
from chat import messages
from chat.llm import LLMClient, LLMError, Message
from chat.prompt import build_system_prompt, source_label
from knowledge.embeddings import Embedder, EmbeddingError
from knowledge.search import SearchError, SearchResult, search

logger = logging.getLogger(__name__)


class InvalidChatRequest(Exception):
    """The request body is not a valid question; the message is shown to the visitor."""


@dataclass(frozen=True)
class ChatLimits:
    max_question_chars: int
    max_history_messages: int
    max_history_chars: int
    search_results: int

    @classmethod
    def from_settings(cls) -> "ChatLimits":
        return cls(
            max_question_chars=settings.CHAT_MAX_QUESTION_CHARS,
            max_history_messages=settings.CHAT_MAX_HISTORY_MESSAGES,
            max_history_chars=settings.CHAT_MAX_HISTORY_CHARS,
            search_results=settings.CHAT_SEARCH_RESULTS,
        )


@dataclass(frozen=True)
class ChatRequest:
    question: str
    history: list[Message]


@dataclass(frozen=True)
class ChatEvent:
    name: str
    data: dict[str, Any]

    def encode(self) -> bytes:
        """Server-Sent Events format: a named event with a JSON payload."""
        payload = json.dumps(self.data, ensure_ascii=False)
        return f"event: {self.name}\ndata: {payload}\n\n".encode()


def parse_chat_request(body: bytes, limits: ChatLimits) -> ChatRequest:
    try:
        data = json.loads(body)
    except (json.JSONDecodeError, UnicodeDecodeError) as error:
        raise InvalidChatRequest(messages.INVALID_REQUEST.format(detail="JSON inválido")) from error
    if not isinstance(data, dict):
        raise InvalidChatRequest(messages.INVALID_REQUEST.format(detail="esperado um objeto"))

    question = data.get("question")
    if not isinstance(question, str) or not question.strip():
        raise InvalidChatRequest(messages.EMPTY_QUESTION)
    question = question.strip()
    if len(question) > limits.max_question_chars:
        raise InvalidChatRequest(
            messages.QUESTION_TOO_LONG.format(max_chars=limits.max_question_chars)
        )
    return ChatRequest(question=question, history=_parse_history(data.get("history"), limits))


def _parse_history(raw: object, limits: ChatLimits) -> list[Message]:
    """Keep the most recent messages that fit the limits; the oldest are dropped first."""
    if raw is None:
        return []
    if not isinstance(raw, list):
        raise InvalidChatRequest(messages.INVALID_REQUEST.format(detail="histórico inválido"))
    history: list[Message] = []
    for item in raw:
        role = item.get("role") if isinstance(item, dict) else None
        content = item.get("content") if isinstance(item, dict) else None
        if role not in ("user", "assistant") or not isinstance(content, str):
            raise InvalidChatRequest(messages.INVALID_REQUEST.format(detail="histórico inválido"))
        history.append(Message(role=role, content=content))

    history = history[-limits.max_history_messages :] if limits.max_history_messages else []
    while history and sum(len(message.content) for message in history) > limits.max_history_chars:
        history.pop(0)
    # An answer whose question was cut off would reach the model without context.
    while history and history[0].role == "assistant":
        history.pop(0)
    return history


def find_sources(
    bot: Bot, request: ChatRequest, embedder: Embedder, limit: int
) -> list[SearchResult]:
    """Chunks close enough to the question, read together with the previous one when it helps.

    A follow-up such as "e para gatos?" only makes sense with the previous question, so the
    pair is searched together. But an unrelated question would borrow the previous question's
    closeness and slip past the bot's maximum distance; when the pair sits clearly further from
    the documents than the previous question alone, the subject changed and the new question
    is searched on its own.
    """
    previous = _previous_question(request)
    if previous is not None:
        with_previous = search(bot, f"{previous}\n{request.question}", embedder, limit=limit)
        previous_alone = search(bot, previous, embedder, limit=1)
        if _keeps_the_subject(with_previous, previous_alone):
            return _close_enough(bot, with_previous)
    return _close_enough(bot, search(bot, request.question, embedder, limit=limit))


# Measured with bge-m3 on the demo bots (docs/adr/0009): adding a follow-up to the previous
# question moved the best distance by -0.04 to +0.02; adding an unrelated one, by +0.10 to +0.16.
FOLLOW_UP_MAX_DRIFT = 0.05


def _keeps_the_subject(
    with_previous: list[SearchResult], previous_alone: list[SearchResult]
) -> bool:
    if not with_previous or not previous_alone:
        return False
    return with_previous[0].distance <= previous_alone[0].distance + FOLLOW_UP_MAX_DRIFT


def _previous_question(request: ChatRequest) -> str | None:
    return next(
        (
            message.content
            for message in reversed(request.history)
            if message.role == "user" and message.content.strip()
        ),
        None,
    )


def _close_enough(bot: Bot, results: list[SearchResult]) -> list[SearchResult]:
    return [result for result in results if result.distance <= bot.max_distance]


async def answer_events(
    bot: Bot,
    request: ChatRequest,
    embedder: Embedder,
    llm: LLMClient,
    limits: ChatLimits,
) -> AsyncIterator[ChatEvent]:
    try:
        sources = await sync_to_async(find_sources)(
            bot, request, embedder, limit=limits.search_results
        )
    except (SearchError, EmbeddingError):
        logger.exception("Search failed for bot %s", bot.slug)
        yield ChatEvent("error", {"message": messages.ANSWER_FAILED})
        return

    payload = [_source_payload(number, source) for number, source in enumerate(sources, start=1)]
    yield ChatEvent("sources", {"sources": payload})
    if not sources:
        yield ChatEvent("token", {"text": messages.NOT_FOUND.format(bot_name=bot.name)})
        yield ChatEvent("done", {"answered": False})
        return

    try:
        async for piece in llm.stream(
            build_system_prompt(bot.name, sources),
            [*request.history, Message("user", request.question)],
        ):
            yield ChatEvent("token", {"text": piece})
    except LLMError:
        logger.exception("LLM failed for bot %s", bot.slug)
        yield ChatEvent("error", {"message": messages.ANSWER_FAILED})
        return
    yield ChatEvent("done", {"answered": True})


def _source_payload(number: int, source: SearchResult) -> dict[str, Any]:
    return {
        "number": number,
        "label": source_label(source),
        "source_path": source.source_path,
    }
