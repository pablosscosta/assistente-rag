import asyncio
from collections.abc import AsyncIterator
from io import StringIO
from types import SimpleNamespace
from typing import Any

import pytest
from django.core.management import CommandError, call_command
from django.test import override_settings
from openai import OpenAIError

from chat.llm import LLMError, Message, OpenAICompatibleLLM, get_llm


def chunk(content: str | None) -> SimpleNamespace:
    return SimpleNamespace(choices=[SimpleNamespace(delta=SimpleNamespace(content=content))])


async def _events(events: list[SimpleNamespace]) -> AsyncIterator[SimpleNamespace]:
    for event in events:
        yield event


class FakeCompletionsAPI:
    def __init__(self, events: list[SimpleNamespace], error: Exception | None = None) -> None:
        self.events = events
        self.error = error
        self.requests: list[dict[str, Any]] = []

    async def create(self, **request: Any) -> AsyncIterator[SimpleNamespace]:
        self.requests.append(request)
        if self.error:
            raise self.error
        return _events(self.events)


def make_llm(api: FakeCompletionsAPI) -> OpenAICompatibleLLM:
    client: Any = SimpleNamespace(chat=SimpleNamespace(completions=api))
    return OpenAICompatibleLLM(client=client, model_name="gemma3:4b")


def collect(llm: OpenAICompatibleLLM, messages: list[Message]) -> list[str]:
    async def run() -> list[str]:
        return [piece async for piece in llm.stream("Seja breve.", messages)]

    return asyncio.run(run())


def test_stream_yields_text_pieces_and_skips_empty_deltas() -> None:
    api = FakeCompletionsAPI([chunk("Olá"), chunk(None), chunk(", tudo bem?"), chunk("")])

    pieces = collect(make_llm(api), [Message("user", "Oi")])

    assert pieces == ["Olá", ", tudo bem?"]
    assert api.requests[0]["stream"] is True
    assert api.requests[0]["temperature"] == 0.2
    assert api.requests[0]["model"] == "gemma3:4b"
    assert api.requests[0]["messages"] == [
        {"role": "system", "content": "Seja breve."},
        {"role": "user", "content": "Oi"},
    ]


def test_provider_errors_are_reported_with_the_model_name() -> None:
    api = FakeCompletionsAPI([], error=OpenAIError("limite diário atingido"))

    with pytest.raises(LLMError, match=r"gemma3:4b.*limite diário atingido"):
        collect(make_llm(api), [Message("user", "Oi")])


def test_llm_check_prints_the_streamed_answer(monkeypatch: pytest.MonkeyPatch) -> None:
    llm = make_llm(FakeCompletionsAPI([chunk("RAG busca"), chunk(" antes de responder.")]))
    monkeypatch.setattr("chat.management.commands.llm_check.get_llm", lambda: llm)
    output = StringIO()

    call_command("llm_check", stdout=output)

    assert "Modelo: gemma3:4b" in output.getvalue()
    assert "RAG busca antes de responder." in output.getvalue()


def test_llm_check_fails_clearly_when_the_provider_is_down(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    llm = make_llm(FakeCompletionsAPI([], error=OpenAIError("Connection refused")))
    monkeypatch.setattr("chat.management.commands.llm_check.get_llm", lambda: llm)

    with pytest.raises(CommandError, match="Connection refused"):
        call_command("llm_check", stdout=StringIO())


def test_get_llm_uses_the_configured_model_and_temperature() -> None:
    get_llm.cache_clear()
    try:
        with override_settings(LLM_MODEL="modelo-x", LLM_TEMPERATURE=0.0):
            llm = get_llm()
    finally:
        get_llm.cache_clear()

    assert isinstance(llm, OpenAICompatibleLLM)
    assert (llm.model_name, llm.temperature) == ("modelo-x", 0.0)
