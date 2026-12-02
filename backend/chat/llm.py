"""LLM providers behind one interface, so tests never call a real model (ADR 0004).

The interface is async: under ASGI, Django only streams a response whose iterator is
asynchronous; a synchronous one is read to the end before anything is sent (ADR 0009).
"""

from collections.abc import AsyncIterator, Sequence
from dataclasses import dataclass
from functools import cache
from typing import Literal, Protocol

from django.conf import settings
from openai import AsyncOpenAI, OpenAIError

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

    def stream(self, system: str, messages: Sequence[Message]) -> AsyncIterator[str]:
        """Yield the answer in pieces as the model writes it."""
        ...


class OpenAICompatibleLLM:
    """Any provider exposing /chat/completions in the OpenAI format: Ollama, Groq…"""

    def __init__(self, client: AsyncOpenAI, model_name: str, temperature: float = 0.2) -> None:
        self.client = client
        self.model_name = model_name
        # Low temperature: the model should repeat the sources, not be creative, and the
        # evaluation needs similar answers from one run to the next (ADR 0007).
        self.temperature = temperature

    async def stream(self, system: str, messages: Sequence[Message]) -> AsyncIterator[str]:
        payload = [{"role": "system", "content": system}] + [
            {"role": message.role, "content": message.content} for message in messages
        ]
        try:
            response = await self.client.chat.completions.create(
                model=self.model_name,
                messages=payload,
                stream=True,
                temperature=self.temperature,
            )
            async for event in response:
                if event.choices and event.choices[0].delta.content:
                    yield event.choices[0].delta.content
        except OpenAIError as error:
            raise LLMError(f"Falha ao gerar a resposta com {self.model_name}: {error}") from error


@cache
def get_llm() -> LLMClient:
    client = AsyncOpenAI(
        base_url=settings.LLM_BASE_URL, api_key=settings.LLM_API_KEY or UNUSED_API_KEY
    )
    return OpenAICompatibleLLM(
        client=client, model_name=settings.LLM_MODEL, temperature=settings.LLM_TEMPERATURE
    )
