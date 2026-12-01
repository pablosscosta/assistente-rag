from types import SimpleNamespace
from typing import Any

import pytest
from openai import OpenAIError

from knowledge.embeddings import BATCH_SIZE, EmbeddingError, OpenAICompatibleEmbedder
from knowledge.models import EMBEDDING_DIMENSIONS


class FakeEmbeddingsAPI:
    def __init__(self, dimensions: int = EMBEDDING_DIMENSIONS, error: Exception | None = None):
        self.dimensions = dimensions
        self.error = error
        self.requests: list[dict[str, Any]] = []

    def create(self, model: str, input: list[str]) -> SimpleNamespace:
        self.requests.append({"model": model, "input": input})
        if self.error:
            raise self.error
        # Returned out of order on purpose: the embedder must sort by index.
        data = [
            SimpleNamespace(index=index, embedding=[float(index)] * self.dimensions)
            for index in reversed(range(len(input)))
        ]
        return SimpleNamespace(data=data)


def make_embedder(api: FakeEmbeddingsAPI) -> OpenAICompatibleEmbedder:
    client: Any = SimpleNamespace(embeddings=api)
    return OpenAICompatibleEmbedder(client=client, model_name="bge-m3")


def test_documents_are_sent_in_batches_and_returned_in_order() -> None:
    api = FakeEmbeddingsAPI()
    texts = [f"texto {number}" for number in range(BATCH_SIZE + 3)]

    vectors = make_embedder(api).embed_documents(texts)

    assert [len(request["input"]) for request in api.requests] == [BATCH_SIZE, 3]
    assert api.requests[0]["model"] == "bge-m3"
    assert len(vectors) == len(texts)
    assert vectors[1][0] == 1.0
    assert vectors[BATCH_SIZE][0] == 0.0


def test_query_returns_a_single_vector() -> None:
    vector = make_embedder(FakeEmbeddingsAPI()).embed_query("pergunta")

    assert len(vector) == EMBEDDING_DIMENSIONS


def test_vectors_with_unexpected_dimensions_are_rejected() -> None:
    with pytest.raises(EmbeddingError, match="768 dimensões"):
        make_embedder(FakeEmbeddingsAPI(dimensions=768)).embed_query("pergunta")


def test_provider_errors_are_reported_with_the_model_name() -> None:
    api = FakeEmbeddingsAPI(error=OpenAIError("conexão recusada"))

    with pytest.raises(EmbeddingError, match=r"bge-m3.*conexão recusada"):
        make_embedder(api).embed_query("pergunta")
