from django.db import models
from pgvector.django import HnswIndex, VectorField

from bots.models import Bot

# bge-m3 produces 1024-dimensional vectors (ADR 0004). Changing the model to one with another
# dimension requires a migration and reindexing every document.
EMBEDDING_DIMENSIONS = 1024


class Document(models.Model):
    """A file from a bot's package, e.g. docs/trocas.md, and how it was indexed."""

    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="documents")
    source_path = models.CharField("arquivo de origem", max_length=255)
    title = models.CharField("título", max_length=255)
    content_hash = models.CharField(max_length=64, help_text="SHA-256 do arquivo.")
    embedding_model = models.CharField(
        max_length=120, help_text="Modelo que gerou os vetores; outro modelo exige reindexar."
    )
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "documento"
        ordering = ["bot", "source_path"]
        constraints = [
            models.UniqueConstraint(fields=["bot", "source_path"], name="unique_document_per_bot"),
        ]

    def __str__(self) -> str:
        return f"{self.bot.slug}: {self.source_path}"


class Chunk(models.Model):
    """A piece of a document small enough to retrieve and quote on its own."""

    document = models.ForeignKey(Document, on_delete=models.CASCADE, related_name="chunks")
    # Repeated from the document so the vector search filters by bot without a join (ADR 0002).
    bot = models.ForeignKey(Bot, on_delete=models.CASCADE, related_name="chunks")
    position = models.PositiveIntegerField("posição")
    heading = models.CharField("seção", max_length=255, blank=True)
    text = models.TextField("texto")
    embedding = VectorField(dimensions=EMBEDDING_DIMENSIONS)

    class Meta:
        verbose_name = "trecho"
        ordering = ["document", "position"]
        constraints = [
            models.UniqueConstraint(
                fields=["document", "position"], name="unique_chunk_position_per_document"
            ),
        ]
        indexes = [
            HnswIndex(
                name="chunk_embedding_hnsw",
                fields=["embedding"],
                m=16,
                ef_construction=64,
                opclasses=["vector_cosine_ops"],
            ),
        ]

    def __str__(self) -> str:
        return f"{self.document} #{self.position}"
