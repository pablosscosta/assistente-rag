"""LLM providers behind one interface, so tests never call a real model (ADR 0004)."""

from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Literal, Protocol

from django.conf import settings
from openai import OpenAI, OpenAIError

# The OpenAI client requires a key; local providers such as Ollama ignore it.
UNUSED_API_KEY = "not-needed"


class LLMError(Exception):
    """The provider failed to answer."""


@dataclass(frozen=True)
class Message:
    role: Literal["user", "assistant"]
    content: str


class LLMClient(Protocol):
    model_name: str

    def stream(self, system: str, messages: Sequence[Message]) -> Iterator[str]:
        """Yield the answer in pieces as the model writes it."""
        ...


class OpenAICompatibleLLM:
    """Any provider exposing /chat/completions in the OpenAI format: Ollama, Groq…"""

    def __init__(self, client: OpenAI, model_name: str) -> None:
        self.client = client
        self.model_name = model_name

    def stream(self, system: str, messages: Sequence[Message]) -> Iterator[str]:
        payload = [{"role": "system", "content": system}] + [
            {"role": message.role, "content": message.content} for message in messages
        ]
        try:
            response = self.client.chat.completions.create(
                model=self.model_name, messages=payload, stream=True
            )
            for event in response:
                if event.choices and event.choices[0].delta.content:
                    yield event.choices[0].delta.content
        except OpenAIError as error:
            raise LLMError(f"Falha ao gerar a resposta com {self.model_name}: {error}") from error


@cache
def get_llm() -> LLMClient:
    client = OpenAI(base_url=settings.LLM_BASE_URL, api_key=settings.LLM_API_KEY or UNUSED_API_KEY)
    return OpenAICompatibleLLM(client=client, model_name=settings.LLM_MODEL)
