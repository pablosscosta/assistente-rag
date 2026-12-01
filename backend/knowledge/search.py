"""Semantic search over one bot's chunks. Every query is scoped to a bot (ADR 0002)."""

from dataclasses import dataclass

from pgvector.django import CosineDistance

from bots.models import Bot
from knowledge.embeddings import Embedder
from knowledge.models import Chunk

MAX_RESULTS = 20


class SearchError(Exception):
    """The search cannot run as asked."""


@dataclass(frozen=True)
class SearchResult:
    document_title: str
    source_path: str
    heading: str
    text: str
    distance: float


def search(bot: Bot, query: str, embedder: Embedder, limit: int = 5) -> list[SearchResult]:
    query = query.strip()
    if not query:
        raise SearchError("A pergunta está vazia.")
    if not 1 <= limit <= MAX_RESULTS:
        raise SearchError(f"O número de resultados deve ficar entre 1 e {MAX_RESULTS}.")

    chunks = Chunk.objects.filter(bot=bot)
    # Vectors from different models are not comparable: searching them would return noise.
    if chunks.exclude(document__embedding_model=embedder.model_name).exists():
        raise SearchError(
            f"Os documentos de {bot.slug} foram indexados com outro modelo de embeddings; "
            f"rode load_bot de novo para reindexar com {embedder.model_name}."
        )

    vector = embedder.embed_query(query)
    nearest = (
        chunks.select_related("document")
        .annotate(distance=CosineDistance("embedding", vector))
        .order_by("distance")[:limit]
    )
    return [
        SearchResult(
            document_title=chunk.document.title,
            source_path=chunk.document.source_path,
            heading=chunk.heading,
            text=chunk.text,
            distance=chunk.distance,
        )
        for chunk in nearest
    ]
