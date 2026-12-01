from io import StringIO

import pytest
from django.core.management import CommandError, call_command

from conftest import BotPackageFactory, HashingEmbedder

pytestmark = pytest.mark.django_db


@pytest.fixture(autouse=True)
def _fake_embedder(monkeypatch: pytest.MonkeyPatch, embedder: HashingEmbedder) -> None:
    for module in ("load_bot", "search"):
        monkeypatch.setattr(
            f"knowledge.management.commands.{module}.get_embedder", lambda: embedder
        )


def test_load_bot_reports_what_changed(make_bot_package: BotPackageFactory) -> None:
    package = make_bot_package(docs={"frete.md": "# Entregas\n## Frete\nGrátis acima de 150."})
    output = StringIO()

    call_command("load_bot", str(package), stdout=output)

    assert "Bot livraria" in output.getvalue()
    assert "novos: 1" in output.getvalue()
    assert "docs/frete.md" in output.getvalue()


def test_load_bot_turns_package_errors_into_command_errors(
    make_bot_package: BotPackageFactory,
) -> None:
    package = make_bot_package(docs={"planilha.xlsx": b""})

    with pytest.raises(CommandError, match=r"planilha\.xlsx"):
        call_command("load_bot", str(package), stdout=StringIO())


def test_search_prints_ranked_chunks_with_their_source(
    make_bot_package: BotPackageFactory,
) -> None:
    package = make_bot_package(docs={"frete.md": "# Entregas\n## Frete\nGrátis acima de 150."})
    call_command("load_bot", str(package), stdout=StringIO())
    output = StringIO()

    call_command("search", "livraria", "frete grátis", stdout=output)

    assert "1. Entregas > Frete" in output.getvalue()
    assert "docs/frete.md" in output.getvalue()


def test_search_for_unknown_bot_fails() -> None:
    with pytest.raises(CommandError, match="não encontrado"):
        call_command("search", "inexistente", "frete", stdout=StringIO())
