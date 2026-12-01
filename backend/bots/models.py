from urllib.parse import urlsplit

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.db import models


def validate_origin(value: str) -> None:
    """An origin as browsers send it: scheme, host and optional port, nothing else."""
    parts = urlsplit(value)
    has_only_origin = not (parts.path or parts.query or parts.fragment or parts.username)
    if parts.scheme not in ("http", "https") or not parts.hostname or not has_only_origin:
        raise ValidationError(
            "Use uma origem como https://exemplo.com ou http://localhost:8000, "
            "sem caminho nem barra no final.",
            code="invalid_origin",
            params={"value": value},
        )


class Bot(models.Model):
    """One assistant: its own documents, allowed sites and limits (ADR 0002)."""

    slug = models.SlugField("identificador", unique=True)
    name = models.CharField("nome", max_length=120)
    allowed_origins = ArrayField(
        models.CharField(max_length=200, validators=[validate_origin]),
        verbose_name="origens permitidas",
        default=list,
        blank=True,
        help_text="Sites que podem embutir o widget deste bot.",
    )
    is_active = models.BooleanField("ativo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "bot"
        ordering = ["name"]

    def __str__(self) -> str:
        return self.name
