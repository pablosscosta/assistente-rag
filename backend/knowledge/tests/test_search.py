import pytest

from bots.models import Bot
from conftest import BotPackageFactory, HashingEmbedder
from knowledge.ingestion import load_bot_package
from knowledge.search import MAX_RESULTS, SearchError, search

pytestmark = pytest.mark.django_db

LIVRARIA_DOCS = {
    "trocas.md": "# Trocas\n\n## Prazo\nTrocas de livros em até trinta dias com nota fiscal.",
    "frete.md": "# Entregas\n\n## Frete\nFrete grátis para pedidos acima de 150 reais.",
}
CLINICA_DOCS = {
    "vacinas.md": "# Vacinação\n\n## Horário\nVacinas para cães e gatos sem agendamento.",
}


@pytest.fixture
def bots(make_bot_package: BotPackageFactory, embedder: HashingEmbedder) -> tuple[Bot, Bot]:
    livraria = load_bot_package(make_bot_package("livraria", docs=LIVRARIA_DOCS), embedder).bot
    clinica = load_bot_package(make_bot_package("clinica", docs=CLINICA_DOCS), embedder).bot
    return livraria, clinica


def test_most_similar_chunk_comes_first(bots: tuple[Bot, Bot], embedder: HashingEmbedder) -> None:
    livraria, _ = bots

    results = search(livraria, "Qual o valor do frete do pedido?", embedder, limit=2)

    assert results[0].source_path == "docs/frete.md"
    assert results[0].document_title == "Entregas"
    assert results[0].heading == "Frete"
    assert results[0].distance <= results[1].distance


def test_search_never_returns_another_bots_chunks(
    bots: tuple[Bot, Bot], embedder: HashingEmbedder
) -> None:
    livraria, clinica = bots

    livraria_results = search(livraria, "vacinas para cães e gatos", embedder, limit=MAX_RESULTS)
    clinica_results = search(clinica, "trocas de livros e frete", embedder, limit=MAX_RESULTS)

    assert {result.source_path for result in livraria_results} == set(
        f"docs/{name}" for name in LIVRARIA_DOCS
    )
    assert {result.source_path for result in clinica_results} == {"docs/vacinas.md"}


@pytest.mark.parametrize("query", ["", "   "])
def test_empty_query_is_rejected(
    bots: tuple[Bot, Bot], embedder: HashingEmbedder, query: str
) -> None:
    with pytest.raises(SearchError, match="vazia"):
        search(bots[0], query, embedder)


@pytest.mark.parametrize("limit", [0, MAX_RESULTS + 1])
def test_limit_out_of_range_is_rejected(
    bots: tuple[Bot, Bot], embedder: HashingEmbedder, limit: int
) -> None:
    with pytest.raises(SearchError, match="entre 1 e"):
        search(bots[0], "frete", embedder, limit=limit)


def test_search_refuses_vectors_from_another_model(bots: tuple[Bot, Bot]) -> None:
    other_model = HashingEmbedder()
    other_model.model_name = "outro-modelo"

    with pytest.raises(SearchError, match="rode load_bot de novo"):
        search(bots[0], "frete", other_model)
