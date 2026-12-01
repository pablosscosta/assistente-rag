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


def retrieval_query(request: ChatRequest) -> str:
    """A follow-up such as "e para gatos?" only makes sense with the previous question."""
    previous = next(
        (message.content for message in reversed(request.history) if message.role == "user"),
        None,
    )
    return f"{previous}\n{request.question}" if previous else request.question


async def answer_events(
    bot: Bot,
    request: ChatRequest,
    embedder: Embedder,
    llm: LLMClient,
    limits: ChatLimits,
) -> AsyncIterator[ChatEvent]:
    try:
        results = await sync_to_async(search)(
            bot, retrieval_query(request), embedder, limit=limits.search_results
        )
    except (SearchError, EmbeddingError):
        logger.exception("Search failed for bot %s", bot.slug)
        yield ChatEvent("error", {"message": messages.ANSWER_FAILED})
        return

    sources = [result for result in results if result.distance <= bot.max_distance]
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
