import pytest
from django.core.exceptions import ValidationError

from bots.models import Bot, validate_origin


@pytest.mark.parametrize(
    "origin", ["https://exemplo.com", "http://localhost:8000", "https://loja.exemplo.com.br"]
)
def test_accepts_plain_origins(origin: str) -> None:
    validate_origin(origin)


@pytest.mark.parametrize(
    "origin",
    [
        "exemplo.com",
        "ftp://exemplo.com",
        "https://exemplo.com/",
        "https://exemplo.com/loja",
        "https://exemplo.com?x=1",
        "https://usuario@exemplo.com",
        "https://",
    ],
)
def test_rejects_anything_beyond_an_origin(origin: str) -> None:
    with pytest.raises(ValidationError):
        validate_origin(origin)


@pytest.mark.django_db
def test_bot_validation_reports_the_invalid_origin() -> None:
    bot = Bot(slug="livraria", name="Livraria", allowed_origins=["https://exemplo.com/loja"])

    with pytest.raises(ValidationError) as error:
        bot.full_clean()

    assert "allowed_origins" in error.value.message_dict
