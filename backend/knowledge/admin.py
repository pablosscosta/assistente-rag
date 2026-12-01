from django.contrib import admin
from django.db.models import Count, QuerySet
from django.http import HttpRequest

from knowledge.models import Document


@admin.register(Document)
class DocumentAdmin(admin.ModelAdmin):
    """Read-only: documents change through load_bot, which also recomputes the embeddings."""

    list_display = ["source_path", "title", "bot", "chunk_count", "embedding_model", "updated_at"]
    list_filter = ["bot"]
    search_fields = ["title", "source_path"]

    def get_queryset(self, request: HttpRequest) -> QuerySet[Document]:
        return super().get_queryset(request).annotate(chunk_total=Count("chunks"))

    @admin.display(description="trechos", ordering="chunk_total")
    def chunk_count(self, document: Document) -> int:
        return document.chunk_total

    def has_add_permission(self, request: HttpRequest) -> bool:
        return False

    def has_change_permission(self, request: HttpRequest, obj: Document | None = None) -> bool:
        return False
