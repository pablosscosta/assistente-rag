from urllib.parse import urlsplit

from django.contrib.postgres.fields import ArrayField
from django.core.exceptions import ValidationError
from django.core.validators import MaxValueValidator, MinValueValidator
from django.db import models

# Cosine distance, calibrated by the evaluation (ADR 0007): with bge-m3 on the demo documents,
# the farthest expected source scored 0.524 and the closest out-of-scope question 0.586.
DEFAULT_MAX_DISTANCE = 0.55
MAX_SUGGESTED_QUESTIONS = 4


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
    max_distance = models.FloatField(
        "distância máxima",
        default=DEFAULT_MAX_DISTANCE,
        validators=[MinValueValidator(0.0), MaxValueValidator(2.0)],
        help_text=(
            "Trechos mais distantes que isso não contam como resposta; se nenhum passar, "
            "o assistente diz que não encontrou, sem chamar o modelo (0 = idêntico, 2 = oposto)."
        ),
    )
    suggested_questions = ArrayField(
        models.CharField(max_length=120),
        size=MAX_SUGGESTED_QUESTIONS,
        verbose_name="perguntas sugeridas",
        default=list,
        blank=True,
        help_text="Aparecem como botões quando o visitante abre o widget.",
    )
    is_active = models.BooleanField("ativo", default=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        verbose_name = "bot"
        ordering = ["name"]
        constraints = [
            models.CheckConstraint(
                condition=models.Q(max_distance__gte=0) & models.Q(max_distance__lte=2),
                name="bot_max_distance_between_0_and_2",
            ),
        ]

    def __str__(self) -> str:
        return self.name
