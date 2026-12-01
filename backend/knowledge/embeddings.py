"""Embedding providers behind one interface, so tests never call a real model (ADR 0004)."""

from collections.abc import Sequence
from functools import cache
from typing import Protocol

from django.conf import settings
from openai import OpenAI, OpenAIError

from knowledge.models import EMBEDDING_DIMENSIONS

BATCH_SIZE = 32
# The OpenAI client requires a key; local providers such as Ollama ignore it.
UNUSED_API_KEY = "not-needed"


class EmbeddingError(Exception):
    """The provider failed or returned vectors that cannot be stored."""


class Embedder(Protocol):
    model_name: str

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]: ...

    def embed_query(self, text: str) -> list[float]: ...


class OpenAICompatibleEmbedder:
    """Any provider exposing /embeddings in the OpenAI format: Ollama, Cloudflare Workers AI…"""

    def __init__(self, client: OpenAI, model_name: str) -> None:
        self.client = client
        self.model_name = model_name

    def embed_documents(self, texts: Sequence[str]) -> list[list[float]]:
        vectors: list[list[float]] = []
        for start in range(0, len(texts), BATCH_SIZE):
            vectors.extend(self._embed(list(texts[start : start + BATCH_SIZE])))
        return vectors

    def embed_query(self, text: str) -> list[float]:
        return self._embed([text])[0]

    def _embed(self, texts: list[str]) -> list[list[float]]:
        try:
            response = self.client.embeddings.create(model=self.model_name, input=texts)
        except OpenAIError as error:
            raise EmbeddingError(
                f"Falha ao gerar embeddings com {self.model_name}: {error}"
            ) from error

        vectors = [item.embedding for item in sorted(response.data, key=lambda item: item.index)]
        if len(vectors) != len(texts):
            raise EmbeddingError(
                f"{self.model_name} devolveu {len(vectors)} vetores para {len(texts)} textos."
            )
        for vector in vectors:
            if len(vector) != EMBEDDING_DIMENSIONS:
                raise EmbeddingError(
                    f"{self.model_name} gera vetores de {len(vector)} dimensões; "
                    f"o banco espera {EMBEDDING_DIMENSIONS}."
                )
        return vectors


@cache
def get_embedder() -> Embedder:
    client = OpenAI(
        base_url=settings.EMBEDDING_BASE_URL,
        api_key=settings.EMBEDDING_API_KEY or UNUSED_API_KEY,
    )
    return OpenAICompatibleEmbedder(client=client, model_name=settings.EMBEDDING_MODEL)
