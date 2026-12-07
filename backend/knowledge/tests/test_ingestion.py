import pytest

from bots.models import DEFAULT_MAX_DISTANCE, Bot
from conftest import BotPackageFactory, HashingEmbedder, make_pdf
from knowledge.ingestion import BotPackageError, load_bot_package
from knowledge.models import Chunk, Document

pytestmark = pytest.mark.django_db

TROCAS = "# Trocas\n\n## Prazo\nTrinta dias com nota fiscal.\n\n## Presentes\nCom cupom de troca."


def test_creates_bot_documents_and_chunks(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    package = make_bot_package(
        manifest={
            "slug": "livraria",
            "name": "Livraria Página Viva",
            "allowed_origins": ["https://livraria.exemplo"],
        },
        docs={"trocas.md": TROCAS, "precos.pdf": make_pdf(["Frete: R$ 12."], title="Preços")},
    )

    report = load_bot_package(package, embedder)

    bot = Bot.objects.get(slug="livraria")
    assert bot.name == "Livraria Página Viva"
    assert bot.allowed_origins == ["https://livraria.exemplo"]
    assert sorted(report.created) == ["docs/precos.pdf", "docs/trocas.md"]
    trocas = Document.objects.get(source_path="docs/trocas.md")
    assert trocas.title == "Trocas"
    assert trocas.embedding_model == embedder.model_name
    assert list(trocas.chunks.values_list("position", "heading")) == [
        (0, "Prazo"),
        (1, "Presentes"),
    ]
    assert set(Chunk.objects.values_list("bot__slug", flat=True)) == {"livraria"}
    # Title and section go into the embedded text, not only the chunk body.
    assert "Trocas > Prazo" in embedder.calls[-1][0] or "Trocas > Prazo" in embedder.calls[0][0]


def test_reloading_an_unchanged_package_embeds_nothing(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    package = make_bot_package(docs={"trocas.md": TROCAS})
    load_bot_package(package, embedder)
    embedder.calls.clear()

    report = load_bot_package(package, embedder)

    assert report.unchanged == ["docs/trocas.md"]
    assert embedder.calls == []


def test_changed_file_replaces_its_chunks(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    load_bot_package(make_bot_package(docs={"trocas.md": TROCAS}), embedder)

    report = load_bot_package(
        make_bot_package(docs={"trocas.md": "# Trocas\n\n## Prazo\nSessenta dias."}), embedder
    )

    assert report.updated == ["docs/trocas.md"]
    assert list(Chunk.objects.values_list("text", flat=True)) == ["Sessenta dias."]


def test_documents_removed_from_the_package_are_deleted(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    package = make_bot_package(docs={"trocas.md": TROCAS, "frete.md": "# Frete\nGrátis."})
    load_bot_package(package, embedder)
    (package / "docs" / "frete.md").unlink()

    report = load_bot_package(package, embedder)

    assert report.removed == ["docs/frete.md"]
    assert not Document.objects.filter(source_path="docs/frete.md").exists()


def test_another_embedding_model_reindexes_everything(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    package = make_bot_package(docs={"trocas.md": TROCAS})
    load_bot_package(package, embedder)
    other_model = HashingEmbedder()
    other_model.model_name = "outro-modelo"

    report = load_bot_package(package, other_model)

    assert report.updated == ["docs/trocas.md"]
    assert Document.objects.get().embedding_model == "outro-modelo"


def test_packages_of_different_bots_do_not_touch_each_other(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    load_bot_package(make_bot_package("livraria", docs={"trocas.md": TROCAS}), embedder)
    load_bot_package(make_bot_package("clinica", docs={"vacinas.md": "# Vacinas\nV10."}), embedder)

    assert Document.objects.filter(bot__slug="livraria").count() == 1
    assert Document.objects.filter(bot__slug="clinica").count() == 1


def test_max_distance_comes_from_the_manifest_or_the_default(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    custom = {"slug": "livraria", "name": "Livraria", "max_distance": 0.42}
    load_bot_package(make_bot_package("livraria", manifest=custom), embedder)
    load_bot_package(make_bot_package("clinica"), embedder)

    assert Bot.objects.get(slug="livraria").max_distance == 0.42
    assert Bot.objects.get(slug="livraria").suggested_questions == []
    assert Bot.objects.get(slug="clinica").max_distance == DEFAULT_MAX_DISTANCE


@pytest.mark.parametrize(
    ("manifest", "message"),
    [
        ({"slug": "livraria", "name": "Livraria", "cor": "azul"}, "campos desconhecidos: cor"),
        ({"slug": "Livraria Nova", "name": "Livraria"}, "slug"),
        ({"slug": "livraria", "name": ""}, "name"),
        (
            {"slug": "livraria", "name": "Livraria", "allowed_origins": ["https://x.com/"]},
            "allowed_origins",
        ),
        ({"slug": "livraria", "name": "Livraria", "max_distance": 3}, "max_distance"),
        ({"slug": "livraria", "name": "Livraria", "max_distance": "longe"}, "max_distance"),
        (
            {
                "slug": "livraria",
                "name": "Livraria",
                "suggested_questions": ["a", "b", "c", "d", "e"],
            },
            "suggested_questions",
        ),
    ],
)
def test_invalid_manifest_is_rejected(
    make_bot_package: BotPackageFactory,
    embedder: HashingEmbedder,
    manifest: dict[str, object],
    message: str,
) -> None:
    package = make_bot_package(manifest=manifest, docs={"trocas.md": TROCAS})

    with pytest.raises(BotPackageError, match=message):
        load_bot_package(package, embedder)
    assert not Bot.objects.exists()


def test_missing_manifest_is_rejected(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    package = make_bot_package(docs={"trocas.md": TROCAS})
    (package / "bot.json").unlink()

    with pytest.raises(BotPackageError, match=r"falta o arquivo bot\.json"):
        load_bot_package(package, embedder)


def test_unsupported_files_are_rejected_before_anything_is_indexed(
    make_bot_package: BotPackageFactory, embedder: HashingEmbedder
) -> None:
    package = make_bot_package(docs={"trocas.md": TROCAS, "precos.xlsx": b""})

    with pytest.raises(BotPackageError, match=r"precos\.xlsx"):
        load_bot_package(package, embedder)
    assert not Document.objects.exists()
    assert embedder.calls == []
