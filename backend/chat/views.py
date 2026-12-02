from collections.abc import AsyncIterator

from django.http import HttpRequest, HttpResponse, JsonResponse, StreamingHttpResponse
from django.views.decorators.csrf import csrf_exempt

from bots.models import Bot
from chat import messages
from chat.answer_cache import cached_events, remembering
from chat.conversation import (
    ChatEvent,
    ChatLimits,
    InvalidChatRequest,
    answer_events,
    parse_chat_request,
)
from chat.limits import check_daily_limit, check_rate_limit, client_ip
from chat.llm import get_llm
from knowledge.embeddings import get_embedder

PREFLIGHT_MAX_AGE_SECONDS = 600


# No cookies or sessions are involved, so there is nothing for CSRF to protect; which sites
# may call the bot from a browser is decided by its allowed origins (CORS, ADR 0009).
@csrf_exempt
async def chat(request: HttpRequest, slug: str) -> HttpResponse:
    resolved = await _resolve_bot(request, slug)
    if isinstance(resolved, HttpResponse):
        return resolved
    bot, cors = resolved

    if request.method == "OPTIONS":
        return HttpResponse(status=204, headers=cors | _preflight_headers())
    if request.method != "POST":
        return HttpResponse(status=405, headers=cors | {"Allow": "POST, OPTIONS"})

    limits = ChatLimits.from_settings()
    try:
        chat_request = parse_chat_request(request.body, limits)
    except InvalidChatRequest as error:
        return _error(400, str(error), cors)

    exceeded = await check_rate_limit(client_ip(request))
    cached = None if exceeded else await cached_events(bot, chat_request)
    if not exceeded and cached is None:
        exceeded = await check_daily_limit(bot.slug)
    if exceeded:
        retry = {"Retry-After": str(exceeded.retry_after_seconds)}
        return _error(429, exceeded.message, cors | retry)

    events = (
        _replay(cached)
        if cached is not None
        else remembering(
            bot, chat_request, answer_events(bot, chat_request, get_embedder(), get_llm(), limits)
        )
    )
    return StreamingHttpResponse(
        _encode(events),
        content_type="text/event-stream; charset=utf-8",
        # Proxies must pass each event on as it is written, not buffer the whole answer.
        headers=cors | {"Cache-Control": "no-cache", "X-Accel-Buffering": "no"},
    )


async def bot_info(request: HttpRequest, slug: str) -> HttpResponse:
    """What the widget shows before the first question: the bot's name and suggestions."""
    resolved = await _resolve_bot(request, slug)
    if isinstance(resolved, HttpResponse):
        return resolved
    bot, cors = resolved
    if request.method != "GET":
        return HttpResponse(status=405, headers=cors | {"Allow": "GET"})
    return JsonResponse(
        {"name": bot.name, "suggested_questions": bot.suggested_questions}, headers=cors
    )


async def _resolve_bot(
    request: HttpRequest, slug: str
) -> tuple[Bot, dict[str, str]] | HttpResponse:
    """The active bot and the CORS headers for this request, or the error to return."""
    bot = await Bot.objects.filter(slug=slug, is_active=True).afirst()
    if bot is None:
        return _error(404, messages.BOT_NOT_FOUND)
    origin = request.headers.get("Origin")
    if origin is not None and origin not in bot.allowed_origins:
        return _error(403, messages.ORIGIN_NOT_ALLOWED)
    return bot, _cors_headers(origin)


async def _replay(events: list[ChatEvent]) -> AsyncIterator[ChatEvent]:
    for event in events:
        yield event


async def _encode(events: AsyncIterator[ChatEvent]) -> AsyncIterator[bytes]:
    async for event in events:
        yield event.encode()


def _cors_headers(origin: str | None) -> dict[str, str]:
    if origin is None:
        return {}
    return {"Access-Control-Allow-Origin": origin, "Vary": "Origin"}


def _preflight_headers() -> dict[str, str]:
    return {
        "Access-Control-Allow-Methods": "POST, OPTIONS",
        "Access-Control-Allow-Headers": "Content-Type",
        "Access-Control-Max-Age": str(PREFLIGHT_MAX_AGE_SECONDS),
    }


def _error(status: int, message: str, headers: dict[str, str] | None = None) -> JsonResponse:
    return JsonResponse({"error": message}, status=status, headers=headers)
